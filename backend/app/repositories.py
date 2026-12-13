"""Truy vấn và xử lý dữ liệu theo story_id từ SQLite."""

from __future__ import annotations

import sqlite3
import uuid
from collections import defaultdict, deque

from app.schemas import (
    ChapterDetailResponse,
    ChapterImportResponse,
    ChapterSummaryItem,
    ParagraphItem,
    SearchHit,
    SearchResponse,
    StoryOverview,
    StorySummary,
    SuspectChapterItem,
)
from app.text_processing import (
    ParsedChapter,
    detect_suspect_chapters,
    hash_text,
    normalize_for_match,
    split_paragraphs,
)


def story_exists(conn: sqlite3.Connection, story_id: str) -> bool:
    row = conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone()
    return row is not None


def list_stories(conn: sqlite3.Connection) -> list[StorySummary]:
    rows = conn.execute(
        "SELECT id, title, author FROM stories ORDER BY created_at ASC, id ASC"
    ).fetchall()
    return [StorySummary(id=row["id"], title=row["title"], author=row["author"]) for row in rows]


def get_story_overview(conn: sqlite3.Connection, story_id: str) -> StoryOverview | None:
    story = conn.execute(
        "SELECT id, title FROM stories WHERE id = ?",
        (story_id,),
    ).fetchone()
    if story is None:
        return None

    chapter_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()["cnt"]

    character_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM entities WHERE story_id = ? AND kind = 'character'",
        (story_id,),
    ).fetchone()["cnt"]

    pending_clue_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM clues WHERE story_id = ? AND status = 'pending'",
        (story_id,),
    ).fetchone()["cnt"]

    return StoryOverview(
        story_id=story["id"],
        title=story["title"],
        chapter_count=int(chapter_count),
        character_count=int(character_count),
        pending_clue_count=int(pending_clue_count),
    )


def list_chapters(conn: sqlite3.Connection, story_id: str) -> list[ChapterSummaryItem]:
    rows = conn.execute(
        """
        SELECT
            c.id,
            c.number,
            c.title,
            c.status,
            c.process_count,
            c.error_message,
            (SELECT COUNT(*) FROM paragraphs p WHERE p.chapter_id = c.id) AS paragraph_count,
            (SELECT COUNT(*) FROM evidences e WHERE e.chapter_id = c.id AND e.status = 'needs_review') AS needs_review_count
        FROM chapters c
        WHERE c.story_id = ?
        ORDER BY c.number ASC, c.id ASC
        """,
        (story_id,),
    ).fetchall()
    return [
        ChapterSummaryItem(
            id=row["id"],
            number=int(row["number"]),
            title=row["title"],
            status=row["status"],
            paragraph_count=int(row["paragraph_count"]),
            process_count=int(row["process_count"]),
            error_message=row["error_message"],
            needs_review_count=int(row["needs_review_count"]),
        )
        for row in rows
    ]


def _reanchor_evidences_for_chapter(
    conn: sqlite3.Connection,
    chapter_id: str,
    new_paragraphs: list[tuple[str, str]],
) -> int:
    """Tái neo bằng chứng khi chương được sửa; trả về số bằng chứng cần kiểm tra lại."""
    evidences = conn.execute(
        "SELECT id, paragraph_id, quote_text FROM evidences WHERE chapter_id = ?",
        (chapter_id,),
    ).fetchall()
    if not evidences:
        return 0

    para_by_id = {pid: normalize_for_match(content) for pid, content in new_paragraphs}
    needs_review_count = 0

    for ev in evidences:
        norm_quote = normalize_for_match(ev["quote_text"])
        current_pid = ev["paragraph_id"]

        if current_pid in para_by_id and norm_quote in para_by_id[current_pid]:
            conn.execute(
                "UPDATE evidences SET status = 'valid', updated_at = datetime('now') WHERE id = ?",
                (ev["id"],),
            )
            continue

        matched_pid = None
        for pid, norm_content in new_paragraphs:
            if norm_quote in normalize_for_match(norm_content):
                matched_pid = pid
                break

        if matched_pid is not None:
            conn.execute(
                "UPDATE evidences SET paragraph_id = ?, status = 'valid', updated_at = datetime('now') WHERE id = ?",
                (matched_pid, ev["id"]),
            )
        else:
            needs_review_count += 1
            conn.execute(
                "UPDATE evidences SET status = 'needs_review', updated_at = datetime('now') WHERE id = ?",
                (ev["id"],),
            )

    return needs_review_count


def _process_single_chapter(
    conn: sqlite3.Connection,
    chapter_id: str,
    paragraphs_input: list[str] | None = None,
) -> tuple[ChapterSummaryItem, int]:
    """Tách đoạn, bảo toàn UUID theo content_hash, cập nhật FTS5 và tái neo bằng chứng."""
    chap = conn.execute(
        "SELECT id, story_id, number, title, raw_text, process_count FROM chapters WHERE id = ?",
        (chapter_id,),
    ).fetchone()
    if chap is None:
        raise ValueError("Không tìm thấy chương.")

    story_id = chap["story_id"]
    if paragraphs_input is None:
        body = chap["raw_text"]
        # Bỏ dòng tiêu đề đầu tiên nếu khớp tiêu đề chương
        lines = body.splitlines()
        if lines and normalize_for_match(lines[0]) == normalize_for_match(chap["title"]):
            body = "\n".join(lines[1:]).strip()
        paragraphs = split_paragraphs(body)
    else:
        paragraphs = paragraphs_input

    old_rows = conn.execute(
        "SELECT id, content_hash FROM paragraphs WHERE chapter_id = ? ORDER BY position ASC",
        (chapter_id,),
    ).fetchall()
    old_ids_by_hash: dict[str, deque[str]] = defaultdict(deque)
    for row in old_rows:
        old_ids_by_hash[row["content_hash"]].append(row["id"])

    conn.execute(
        "DELETE FROM paragraphs_fts WHERE paragraph_id IN (SELECT id FROM paragraphs WHERE chapter_id = ?)",
        (chapter_id,),
    )
    conn.execute("DELETE FROM paragraphs WHERE chapter_id = ?", (chapter_id,))

    new_paragraphs: list[tuple[str, str]] = []
    for pos, content in enumerate(paragraphs, start=1):
        p_hash = hash_text(content)
        pid = old_ids_by_hash[p_hash].popleft() if old_ids_by_hash[p_hash] else str(uuid.uuid4())
        conn.execute(
            "INSERT INTO paragraphs (id, story_id, chapter_id, position, content, content_hash) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (pid, story_id, chapter_id, pos, content, p_hash),
        )
        conn.execute(
            "INSERT INTO paragraphs_fts (paragraph_id, story_id, content) VALUES (?, ?, ?)",
            (pid, story_id, content),
        )
        new_paragraphs.append((pid, content))

    needs_review = _reanchor_evidences_for_chapter(conn, chapter_id, new_paragraphs)
    new_count = int(chap["process_count"]) + 1
    conn.execute(
        "UPDATE chapters SET status = 'done', process_count = ?, error_message = '' WHERE id = ?",
        (new_count, chapter_id),
    )

    summary = ChapterSummaryItem(
        id=chapter_id,
        number=int(chap["number"]),
        title=chap["title"],
        status="done",
        paragraph_count=len(new_paragraphs),
        process_count=new_count,
        error_message="",
        needs_review_count=needs_review,
    )
    return summary, needs_review


def import_chapters(
    conn: sqlite3.Connection,
    story_id: str,
    parsed_chapters: list[ParsedChapter],
) -> ChapterImportResponse:
    """Nhập danh sách chương vào hàng chờ và xử lý lần lượt từng chương."""
    suspects = [
        SuspectChapterItem(number=s.number, title=s.title, reason=s.reason)
        for s in detect_suspect_chapters(parsed_chapters)
    ]

    queued_items: list[tuple[str, list[str]]] = []
    imported_count = 0
    skipped_count = 0

    with conn:
        for chap in parsed_chapters:
            c_hash = hash_text(chap.raw_text)
            existing = conn.execute(
                "SELECT id, content_hash, status FROM chapters WHERE story_id = ? AND number = ?",
                (story_id, chap.number),
            ).fetchone()

            if existing is not None:
                if existing["content_hash"] == c_hash and existing["status"] == "done":
                    skipped_count += 1
                    continue
                chap_id = existing["id"]
                conn.execute(
                    "UPDATE chapters SET title = ?, raw_text = ?, content_hash = ?, status = 'queued', error_message = '' "
                    "WHERE id = ?",
                    (chap.title, chap.raw_text, c_hash, chap_id),
                )
            else:
                chap_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO chapters (id, story_id, number, title, raw_text, content_hash, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'queued')",
                    (chap_id, story_id, chap.number, chap.title, chap.raw_text, c_hash),
                )
                imported_count += 1

            queued_items.append((chap_id, chap.paragraphs))

    processed_count = 0
    total_needs_review = 0
    for chap_id, paras in queued_items:
        with conn:
            try:
                _, needs_review = _process_single_chapter(conn, chap_id, paras)
                processed_count += 1
                total_needs_review += needs_review
            except Exception as exc:
                conn.execute(
                    "UPDATE chapters SET status = 'error', error_message = ? WHERE id = ?",
                    (str(exc), chap_id),
                )

    return ChapterImportResponse(
        story_id=story_id,
        total_chapters=len(parsed_chapters),
        imported_chapters=imported_count,
        skipped_chapters=skipped_count,
        processed_chapters=processed_count,
        needs_review_count=total_needs_review,
        suspects=suspects,
    )


def retry_chapter(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_id: str,
) -> ChapterSummaryItem | None:
    row = conn.execute(
        "SELECT id FROM chapters WHERE id = ? AND story_id = ?",
        (chapter_id, story_id),
    ).fetchone()
    if row is None:
        return None

    with conn:
        summary, _ = _process_single_chapter(conn, chapter_id, None)
    return summary


def get_chapter_detail(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_id: str,
) -> ChapterDetailResponse | None:
    chap = conn.execute(
        "SELECT id, story_id, number, title, status FROM chapters WHERE id = ? AND story_id = ?",
        (chapter_id, story_id),
    ).fetchone()
    if chap is None:
        return None

    para_rows = conn.execute(
        "SELECT id, position, content FROM paragraphs WHERE chapter_id = ? AND story_id = ? ORDER BY position ASC",
        (chapter_id, story_id),
    ).fetchall()
    return ChapterDetailResponse(
        id=chap["id"],
        story_id=chap["story_id"],
        number=int(chap["number"]),
        title=chap["title"],
        status=chap["status"],
        paragraphs=[
            ParagraphItem(id=r["id"], position=int(r["position"]), content=r["content"])
            for r in para_rows
        ],
    )


def search_story_paragraphs(
    conn: sqlite3.Connection,
    story_id: str,
    query: str,
) -> SearchResponse:
    cleaned = query.strip()
    if not cleaned:
        return SearchResponse(story_id=story_id, query=query, total_matches=0, results=[])

    escaped = cleaned.replace('"', '""')
    fts_query = f'"{escaped}"'
    rows = conn.execute(
        """
        SELECT
            c.id AS chapter_id,
            c.number AS chapter_number,
            c.title AS chapter_title,
            p.id AS paragraph_id,
            p.position AS paragraph_position,
            p.content AS content
        FROM paragraphs_fts
        JOIN paragraphs p ON p.id = paragraphs_fts.paragraph_id
        JOIN chapters c ON c.id = p.chapter_id
        WHERE paragraphs_fts MATCH ? AND p.story_id = ? AND c.story_id = ?
        ORDER BY c.number ASC, p.position ASC
        """,
        (fts_query, story_id, story_id),
    ).fetchall()

    hits = [
        SearchHit(
            chapter_id=r["chapter_id"],
            chapter_number=int(r["chapter_number"]),
            chapter_title=r["chapter_title"],
            paragraph_id=r["paragraph_id"],
            paragraph_position=int(r["paragraph_position"]),
            content=r["content"],
        )
        for r in rows
    ]
    return SearchResponse(
        story_id=story_id,
        query=cleaned,
        total_matches=len(hits),
        results=hits,
    )


def seed_demo_stories(conn: sqlite3.Connection) -> list[StorySummary]:
    """Tạo 2 truyện mẫu giả lập với số liệu khác nhau nếu chưa có."""
    demo_data = [
        (
            "mau-giang-ho",
            "Truyện mẫu 1 — Giang hồ ký",
            "Dữ liệu mẫu",
            [("m1-c1", 1, "Chương 1: Đêm mưa"), ("m1-c2", 2, "Chương 2: Quán trọ"), ("m1-c3", 3, "Chương 3: Mảnh ngọc")],
            [("m1-e1", "character", "Lâm Phong"), ("m1-e2", "character", "Tô Mộc")],
            [("m1-cl1", "Mảnh ngọc vỡ ở quán trọ", "pending"), ("m1-cl2", "Mật thư đã giải", "resolved")],
        ),
        (
            "mau-pho-co",
            "Truyện mẫu 2 — Phố cổ",
            "Dữ liệu mẫu",
            [("m2-c1", 1, "Chương 1: Tiếng chuông đêm")],
            [
                ("m2-e1", "character", "Minh Anh"),
                ("m2-e2", "character", "Ông Tư"),
                ("m2-e3", "character", "Bác sĩ Hải"),
                ("m2-e4", "character", "Cô Lan"),
            ],
            [
                ("m2-cl1", "Chiếc chìa khóa đồng không rõ chủ", "pending"),
                ("m2-cl2", "Bức ảnh cũ thiếu góc phải", "pending"),
                ("m2-cl3", "Con số viết sau đồng hồ", "pending"),
            ],
        ),
    ]

    with conn:
        for story_id, title, author, chapters, entities, clues in demo_data:
            conn.execute(
                "INSERT OR IGNORE INTO stories (id, title, author) VALUES (?, ?, ?)",
                (story_id, title, author),
            )
            for chap_id, num, chap_title in chapters:
                conn.execute(
                    "INSERT OR IGNORE INTO chapters (id, story_id, number, title, status) VALUES (?, ?, ?, ?, 'done')",
                    (chap_id, story_id, num, chap_title),
                )
                existing_para = conn.execute(
                    "SELECT 1 FROM paragraphs WHERE chapter_id = ? LIMIT 1",
                    (chap_id,),
                ).fetchone()
                if existing_para is None:
                    sample_para = (
                        f"Đoạn mở đầu của {chap_title}. "
                        "Nhân vật nhắc tới mảnh ngọc vỡ trong đêm mưa."
                    )
                    pid = f"{chap_id}-p1"
                    conn.execute(
                        "INSERT INTO paragraphs (id, story_id, chapter_id, position, content, content_hash) "
                        "VALUES (?, ?, ?, 1, ?, ?)",
                        (pid, story_id, chap_id, sample_para, hash_text(sample_para)),
                    )
                    conn.execute(
                        "INSERT INTO paragraphs_fts (paragraph_id, story_id, content) VALUES (?, ?, ?)",
                        (pid, story_id, sample_para),
                    )
            for ent_id, kind, name in entities:
                conn.execute(
                    "INSERT OR IGNORE INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, ?, ?)",
                    (ent_id, story_id, kind, name),
                )
            for clue_id, content, status in clues:
                conn.execute(
                    "INSERT OR IGNORE INTO clues (id, story_id, content, status) VALUES (?, ?, ?, ?)",
                    (clue_id, story_id, content, status),
                )

    return list_stories(conn)
