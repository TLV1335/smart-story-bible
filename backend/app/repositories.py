"""Truy vấn và xử lý dữ liệu theo story_id từ SQLite."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import unicodedata
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from app.db import DEFAULT_DB_PATH
from app.fact_jsonl import (
    adapt_jsonl_to_fact_import,
    derive_short_title,
    fact_generates_clue,
    tokenize_text,
    validate_fact_import_item_fields,
)
from app.schemas import (
    CharacterBacklinkItem,
    CharacterChapterHit,
    CharacterDetailResponse,
    CharacterSecretStateItem,
    CharacterSummary,
    ChapterDetailResponse,
    ChapterEntityMatchItem,
    ChapterEntityProfileResponse,
    ChapterImportResponse,
    ChapterQueueStatusResponse,
    ChapterSummaryItem,
    ClueBatchActionResponse,
    ClueItem,
    ClueResolutionSuggestion,
    CoMentionItem,
    EntityProfileFactItem,
    FactImportItem,
    FactImportResponse,
    FactItem,
    ForgottenClueItem,
    ForgottenCluesResponse,
    ImportBatchItem,
    JsonlFactImportResponse,
    JsonlIssueItem,
    ImportBatchRollbackResponse,
    KnowledgeItem,
    ParagraphItem,
    RejectedFactItem,
    SearchHit,
    SearchResponse,
    StoryDeleteResponse,
    StoryOverview,
    StorySummary,
    SuspectChapterItem,
)
from app.text_processing import (
    ParsedChapter,
    detect_suspect_chapters,
    hash_text,
    normalize_chapter_title,
    normalize_for_match,
    split_paragraphs,
)


def story_exists(conn: sqlite3.Connection, story_id: str) -> bool:
    row = conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone()
    return row is not None


def list_stories(conn: sqlite3.Connection) -> list[StorySummary]:
    rows = conn.execute(
        """
        SELECT
            s.id,
            s.title,
            s.author,
            (SELECT COUNT(*) FROM chapters c WHERE c.story_id = s.id) AS chapter_count
        FROM stories s
        ORDER BY s.created_at ASC, s.id ASC
        """
    ).fetchall()
    return [
        StorySummary(
            id=row["id"],
            title=row["title"],
            author=row["author"],
            chapter_count=int(row["chapter_count"]),
        )
        for row in rows
    ]


_SAFE_STORY_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def delete_story(
    conn: sqlite3.Connection,
    story_id: str,
    db_path: Path | str | None = None,
) -> StoryDeleteResponse:
    """Xóa hoàn toàn một truyện cùng toàn bộ chương, dữ kiện, manh mối và FTS5 của truyện đó."""
    row = conn.execute("SELECT id, title FROM stories WHERE id = ?", (story_id,)).fetchone()
    if row is None:
        raise LookupError("Không tìm thấy truyện được chọn.")

    chapter_count = int(
        conn.execute(
            "SELECT COUNT(*) AS cnt FROM chapters WHERE story_id = ?",
            (story_id,),
        ).fetchone()["cnt"]
    )
    with conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(
            "DELETE FROM paragraphs_fts WHERE story_id = ? OR paragraph_id IN (SELECT id FROM paragraphs WHERE story_id = ?)",
            (story_id, story_id),
        )
        conn.execute("DELETE FROM stories WHERE id = ?", (story_id,))

    if _SAFE_STORY_ID_RE.match(story_id):
        base_dir = Path(db_path).resolve().parent if db_path else DEFAULT_DB_PATH.parent
        avatar_root = (base_dir / "avatars").resolve()
        target_dir = (avatar_root / story_id).resolve()
        if target_dir.parent == avatar_root and target_dir.is_dir():
            shutil.rmtree(target_dir, ignore_errors=True)

    return StoryDeleteResponse(
        deleted=True,
        story_id=story_id,
        title=str(row["title"]),
        deleted_chapter_count=chapter_count,
    )


def _slugify_story_id(title: str) -> str:
    replaced = title.strip().replace("đ", "d").replace("Đ", "D")
    ascii_text = unicodedata.normalize("NFKD", replaced).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug[:48] or "truyen"


def create_story(conn: sqlite3.Connection, title: str, author: str = "") -> StorySummary:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Tên truyện không được để trống.")
    clean_author = author.strip()
    base_id = _slugify_story_id(clean_title)
    story_id = base_id
    if conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone() is not None:
        story_id = f"{base_id}-{uuid.uuid4().hex[:6]}"
    with conn:
        conn.execute(
            "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
            (story_id, clean_title, clean_author),
        )
    return StorySummary(id=story_id, title=clean_title, author=clean_author)


def get_story_overview(conn: sqlite3.Connection, story_id: str) -> StoryOverview | None:
    story = conn.execute(
        "SELECT id, title FROM stories WHERE id = ?",
        (story_id,),
    ).fetchone()
    if story is None:
        return None

    chapter_count = int(
        conn.execute(
            "SELECT COUNT(*) AS cnt FROM chapters WHERE story_id = ?",
            (story_id,),
        ).fetchone()["cnt"]
    )
    paragraph_count = int(
        conn.execute(
            "SELECT COUNT(*) AS cnt FROM paragraphs WHERE story_id = ?",
            (story_id,),
        ).fetchone()["cnt"]
    )
    chars = list_characters(conn, story_id)
    if paragraph_count > 0:
        character_count = sum(1 for c in chars if not c.is_suspect)
    else:
        character_count = sum(1 for c in chars if not is_compound_character_name(c.primary_name))

    _sync_explicit_clues_from_facts(conn, story_id)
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
            title=normalize_chapter_title(int(row["number"]), str(row["title"])),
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
    old_paragraphs = conn.execute(
        "SELECT id, content FROM paragraphs WHERE chapter_id = ? AND story_id = ?",
        (chapter_id, story_id),
    ).fetchall()
    old_contents = {str(row["id"]): normalize_for_match(str(row["content"])) for row in old_paragraphs}
    manual_clues = conn.execute(
        "SELECT id, paragraph_id, quote_text, evidence_status FROM clues "
        "WHERE chapter_id = ? AND story_id = ? AND origin = 'manual'",
        (chapter_id, story_id),
    ).fetchall()
    # Chỉ bảo vệ manh mối có bằng chứng hợp lệ trước lần nhập hoặc đã chờ kiểm tra.
    trusted_clues = []
    for clue in manual_clues:
        quote = normalize_for_match(str(clue["quote_text"] or ""))
        old_content = old_contents.get(str(clue["paragraph_id"] or ""), "")
        if quote and (clue["evidence_status"] == "needs_review" or quote in old_content):
            trusted_clues.append(clue)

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

    for clue in trusted_clues:
        quote = normalize_for_match(str(clue["quote_text"]))
        matches = [
            (position, pid) for position, (pid, content) in enumerate(new_paragraphs, 1)
            if quote in normalize_for_match(content)
        ]
        same = next((match for match in matches if match[1] == clue["paragraph_id"]), None)
        chosen = same or (matches[0] if len(matches) == 1 else None)
        if chosen:
            conn.execute(
                "UPDATE clues SET paragraph_position = ?, paragraph_id = ?, evidence_status = 'valid' "
                "WHERE id = ? AND story_id = ?",
                (chosen[0], chosen[1], clue["id"], story_id),
            )
        else:
            conn.execute(
                "UPDATE clues SET paragraph_position = NULL, paragraph_id = NULL, evidence_status = 'needs_review' "
                "WHERE id = ? AND story_id = ?",
                (clue["id"], story_id),
            )

    needs_review = _reanchor_evidences_for_chapter(conn, chapter_id, new_paragraphs)
    from .vectors import refresh_chapter_vectors

    refresh_chapter_vectors(conn, story_id, chapter_id)
    new_count = int(chap["process_count"]) + 1
    conn.execute(
        "UPDATE chapters SET status = 'done', process_count = ?, error_message = '' WHERE id = ?",
        (new_count, chapter_id),
    )

    summary = ChapterSummaryItem(
        id=chapter_id,
        number=int(chap["number"]),
        title=normalize_chapter_title(int(chap["number"]), str(chap["title"])),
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
    actor: str = "tacgia",
    only_first_5: bool = False,
) -> ChapterImportResponse:
    """Nhập danh sách chương vào hàng chờ và xử lý lần lượt từng chương."""
    suspects = [
        SuspectChapterItem(
            number=s.number,
            title=normalize_chapter_title(s.number, s.title),
            reason=s.reason,
        )
        for s in detect_suspect_chapters(parsed_chapters)
    ]

    queued_items: list[tuple[str, list[str]]] = []
    imported_count = 0
    skipped_count = 0
    created_chapter_ids: list[str] = []
    previous_chapters: list[dict[str, Any]] = []
    touched_numbers: list[int] = []

    with conn:
        for chap in parsed_chapters:
            chap_title = normalize_chapter_title(chap.number, chap.title)
            c_hash = hash_text(chap.raw_text)
            existing = conn.execute(
                "SELECT id, title, raw_text, content_hash, status FROM chapters WHERE story_id = ? AND number = ?",
                (story_id, chap.number),
            ).fetchone()

            if existing is not None:
                if existing["content_hash"] == c_hash and existing["status"] == "done":
                    skipped_count += 1
                    continue
                chap_id = existing["id"]
                previous_chapters.append(
                    {
                        "id": str(existing["id"]),
                        "title": str(existing["title"]),
                        "raw_text": str(existing["raw_text"]),
                        "content_hash": str(existing["content_hash"]),
                        "status": str(existing["status"]),
                    }
                )
                conn.execute(
                    "UPDATE chapters SET title = ?, raw_text = ?, content_hash = ?, status = 'queued', error_message = '' "
                    "WHERE id = ?",
                    (chap_title, chap.raw_text, c_hash, chap_id),
                )
            else:
                chap_id = str(uuid.uuid4())
                created_chapter_ids.append(chap_id)
                conn.execute(
                    "INSERT INTO chapters (id, story_id, number, title, raw_text, content_hash, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'queued')",
                    (chap_id, story_id, chap.number, chap_title, chap.raw_text, c_hash),
                )
                imported_count += 1

            touched_numbers.append(chap.number)
            queued_items.append((chap_id, chap.paragraphs))

        if queued_items:
            min_num = min(touched_numbers)
            max_num = max(touched_numbers)
            chap_range = f"Chương {min_num}" if min_num == max_num else f"Chương {min_num}–{max_num}"
            conn.execute(
                """
                INSERT INTO import_batches (id, story_id, batch_kind, actor, source_chapter_range, item_count, status, snapshot_json)
                VALUES (?, ?, 'chapters', ?, ?, ?, 'committed', ?)
                """,
                (
                    str(uuid.uuid4()),
                    story_id,
                    actor,
                    chap_range,
                    len(queued_items),
                    json.dumps(
                        {
                            "created_chapter_ids": created_chapter_ids,
                            "previous_chapters": previous_chapters,
                        },
                        ensure_ascii=False,
                    ),
                ),
            )

    processed_count = 0
    total_needs_review = 0
    items_to_process = queued_items[:5] if only_first_5 else queued_items
    for chap_id, paras in items_to_process:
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


def get_chapter_queue_status(conn: sqlite3.Connection, story_id: str) -> ChapterQueueStatusResponse:
    rows = conn.execute(
        "SELECT status, COUNT(*) AS cnt FROM chapters WHERE story_id = ? GROUP BY status",
        (story_id,),
    ).fetchall()
    counts = {str(dict(r)["status"]): int(dict(r)["cnt"]) for r in rows}
    done = counts.get("done", 0)
    queued = counts.get("queued", 0)
    pending = counts.get("pending", 0)
    error = counts.get("error", 0)
    return ChapterQueueStatusResponse(
        story_id=story_id,
        total=done + queued + pending + error,
        done=done,
        queued=queued,
        pending=pending,
        error=error,
    )


def resume_chapter_queue(
    conn: sqlite3.Connection,
    story_id: str,
    limit: int = 50,
) -> ChapterImportResponse:
    rows = conn.execute(
        """
        SELECT id, raw_text
        FROM chapters
        WHERE story_id = ? AND status IN ('queued', 'pending')
        ORDER BY number ASC
        LIMIT ?
        """,
        (story_id, max(1, min(300, limit))),
    ).fetchall()
    processed_count = 0
    total_needs_review = 0
    for row in rows:
        cdata = dict(row)
        chap_id = str(cdata["id"])
        paras = split_paragraphs(str(cdata["raw_text"]))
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
        total_chapters=len(rows),
        imported_chapters=0,
        skipped_chapters=0,
        processed_chapters=processed_count,
        needs_review_count=total_needs_review,
        suspects=[],
    )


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
    clue_para_ids = {
        str(dict(r)["paragraph_id"])
        for r in conn.execute(
            "SELECT paragraph_id FROM clues WHERE story_id = ? AND chapter_id = ? AND paragraph_id IS NOT NULL",
            (story_id, chapter_id),
        ).fetchall()
    }
    fact_para_ids = {
        str(dict(r)["paragraph_id"])
        for r in conn.execute(
            "SELECT e.paragraph_id FROM facts f JOIN evidences e ON e.id = f.evidence_id "
            "WHERE f.story_id = ? AND e.chapter_id = ? AND e.paragraph_id IS NOT NULL",
            (story_id, chapter_id),
        ).fetchall()
    }
    chap_num = int(chap["number"])
    prev_row = conn.execute(
        "SELECT id FROM chapters WHERE story_id = ? AND number < ? ORDER BY number DESC LIMIT 1",
        (story_id, chap_num),
    ).fetchone()
    next_row = conn.execute(
        "SELECT id FROM chapters WHERE story_id = ? AND number > ? ORDER BY number ASC LIMIT 1",
        (story_id, chap_num),
    ).fetchone()
    entity_links = _list_story_entity_links(
        conn,
        story_id,
        chapter_paragraphs=[str(r["content"]) for r in para_rows],
        chapter_number=chap_num,
    )
    chapter_fact_rows = conn.execute(
        """
        SELECT
            f.id, f.subject_name, f.predicate, f.object_name,
            f.start_chapter, f.end_chapter, f.scene_context, f.certainty,
            f.review_status, f.fact_tier, f.is_tier_pinned,
            COALESCE(f.importance_level, 'important') AS importance_level,
            COALESCE(f.is_clue, 0) AS is_clue,
            COALESCE(f.clue_content, '') AS clue_content,
            COALESCE(f.clue_thread_id, '') AS clue_thread_id,
            COALESCE(f.watch_status, 'none') AS watch_status,
            COALESCE(f.location_name, '') AS location_name,
            (
                SELECT GROUP_CONCAT(linked_id)
                FROM (
                    SELECT CASE WHEN fl.fact_id = f.id THEN fl.linked_fact_id ELSE fl.fact_id END AS linked_id
                    FROM fact_links fl
                    WHERE fl.story_id = f.story_id AND (fl.fact_id = f.id OR fl.linked_fact_id = f.id)
                )
            ) AS linked_fact_ids_csv,
            COALESCE(f.tang, '') AS tang, COALESCE(f.thao_tac, '') AS thao_tac,
            COALESCE(f.xac_thuc, '') AS xac_thuc, COALESCE(f.do_tin, '') AS do_tin,
            COALESCE(f.ly_do, '') AS ly_do, f.truoc, f.sau,
            COALESCE(f.lien_quan, '[]') AS lien_quan,
            COALESCE(f.client_key, '') AS client_key, COALESCE(f.nguon, '') AS nguon,
            f.nguoi_cung_cap, COALESCE(f.chu_the, '[]') AS chu_the,
            f.evidence_type,
            f.review_note, f.reviewed_at, f.world_truth, f.character_knowledge_note,
            f.reader_seen_note, f.reader_seen_chapter,
            e.chapter_id, c.number AS chapter_number, e.paragraph_id,
            p.position AS paragraph_position, e.quote_text, e.status AS evidence_status
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND e.chapter_id = ? AND f.review_status = 'approved'
        ORDER BY COALESCE(p.position, 0) ASC, f.created_at ASC
        """,
        (story_id, chapter_id),
    ).fetchall()
    chapter_facts = [_row_to_fact(r) for r in chapter_fact_rows]
    # Tìm dữ kiện ở các chương khác có liên kết với dữ kiện của chương này
    linked_ids: set[str] = set()
    clue_threads: set[str] = set()
    for fact_item in chapter_facts:
        for lid in fact_item.linked_fact_ids or []:
            if lid and lid != fact_item.id:
                linked_ids.add(lid)
        if fact_item.clue_thread_id:
            clue_threads.add(fact_item.clue_thread_id)
    chapter_fact_ids = {f.id for f in chapter_facts}
    linked_ids -= chapter_fact_ids

    other_fact_clauses = [
        "(f.start_chapter <= ? AND f.end_chapter IS NOT NULL AND f.end_chapter >= ? AND f.end_chapter != f.start_chapter)"
    ]
    other_params: list[Any] = [story_id, chapter_id, chap_num, chap_num]
    if linked_ids:
        placeholders = ",".join("?" for _ in linked_ids)
        other_fact_clauses.append(f"f.id IN ({placeholders})")
        other_params.extend(sorted(linked_ids))
    if clue_threads:
        placeholders = ",".join("?" for _ in clue_threads)
        other_fact_clauses.append(f"COALESCE(f.clue_thread_id, '') IN ({placeholders})")
        other_params.extend(sorted(clue_threads))

    linked_fact_rows = conn.execute(
        f"""
        SELECT
            f.id, f.subject_name, f.predicate, f.object_name,
            f.start_chapter, f.end_chapter, f.scene_context, f.certainty,
            f.review_status, f.fact_tier, f.is_tier_pinned,
            COALESCE(f.importance_level, 'important') AS importance_level,
            COALESCE(f.is_clue, 0) AS is_clue,
            COALESCE(f.clue_content, '') AS clue_content,
            COALESCE(f.clue_thread_id, '') AS clue_thread_id,
            COALESCE(f.watch_status, 'none') AS watch_status,
            COALESCE(f.location_name, '') AS location_name,
            (
                SELECT GROUP_CONCAT(linked_id)
                FROM (
                    SELECT CASE WHEN fl.fact_id = f.id THEN fl.linked_fact_id ELSE fl.fact_id END AS linked_id
                    FROM fact_links fl
                    WHERE fl.story_id = f.story_id AND (fl.fact_id = f.id OR fl.linked_fact_id = f.id)
                )
            ) AS linked_fact_ids_csv,
            COALESCE(f.tang, '') AS tang, COALESCE(f.thao_tac, '') AS thao_tac,
            COALESCE(f.xac_thuc, '') AS xac_thuc, COALESCE(f.do_tin, '') AS do_tin,
            COALESCE(f.ly_do, '') AS ly_do, f.truoc, f.sau,
            COALESCE(f.lien_quan, '[]') AS lien_quan,
            COALESCE(f.client_key, '') AS client_key, COALESCE(f.nguon, '') AS nguon,
            f.nguoi_cung_cap, COALESCE(f.chu_the, '[]') AS chu_the,
            f.evidence_type,
            f.review_note, f.reviewed_at, f.world_truth, f.character_knowledge_note,
            f.reader_seen_note, f.reader_seen_chapter,
            e.chapter_id, c.number AS chapter_number, e.paragraph_id,
            p.position AS paragraph_position, e.quote_text, e.status AS evidence_status
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND e.chapter_id != ? AND f.review_status = 'approved'
          AND ({' OR '.join(other_fact_clauses)})
        ORDER BY c.number ASC, COALESCE(p.position, 0) ASC, f.created_at ASC
        """,
        tuple(other_params),
    ).fetchall()
    linked_facts = [_row_to_fact(r) for r in linked_fact_rows]

    return ChapterDetailResponse(
        id=chap["id"],
        story_id=chap["story_id"],
        number=chap_num,
        title=normalize_chapter_title(chap_num, str(chap["title"])),
        status=chap["status"],
        prev_chapter_id=str(dict(prev_row)["id"]) if prev_row else None,
        next_chapter_id=str(dict(next_row)["id"]) if next_row else None,
        paragraphs=[
            ParagraphItem(
                id=r["id"],
                position=int(r["position"]),
                content=r["content"],
                has_clue=str(r["id"]) in clue_para_ids,
                has_fact=str(r["id"]) in fact_para_ids,
            )
            for r in para_rows
        ],
        entity_links=entity_links,
        facts=chapter_facts,
        linked_facts=linked_facts,
    )


def _list_story_entity_links(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_paragraphs: list[str] | None = None,
    chapter_number: int | None = None,
) -> list[ChapterEntityMatchItem]:
    entity_rows = conn.execute(
        "SELECT id, primary_name, kind FROM entities WHERE story_id = ? ORDER BY primary_name ASC",
        (story_id,),
    ).fetchall()
    alias_rows = conn.execute(
        "SELECT entity_id, alias_name FROM entity_aliases WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    aliases_by_id: dict[str, list[str]] = defaultdict(list)
    for row in alias_rows:
        adata = dict(row)
        aliases_by_id[str(adata["entity_id"])].append(str(adata["alias_name"]))

    norm_paras = [normalize_for_match(p) for p in chapter_paragraphs] if chapter_paragraphs is not None else None
    chapter_fact_names: set[str] = set()
    if chapter_number is not None:
        f_rows = conn.execute(
            """
            SELECT subject_name, object_name
            FROM facts
            WHERE story_id = ? AND review_status = 'approved' AND start_chapter = ?
            """,
            (story_id, chapter_number),
        ).fetchall()
        for fr in f_rows:
            chapter_fact_names.add(str(fr["subject_name"]).strip().lower())
            chapter_fact_names.add(str(fr["object_name"]).strip().lower())

    links: list[ChapterEntityMatchItem] = []
    seen_names: set[str] = set()
    for row in entity_rows:
        edata = dict(row)
        eid = str(edata["id"])
        pname = str(edata["primary_name"])
        kind = str(edata["kind"])
        if kind == "character" and is_compound_character_name(pname):
            continue
        aliases = aliases_by_id.get(eid, [])
        mention_count = 0
        is_present = False
        if norm_paras is not None:
            pat = _build_name_regex([pname, *aliases])
            if pat is not None:
                mention_count = sum(len(pat.findall(t)) for t in norm_paras)
            names_lower = {pname.strip().lower(), *(a.strip().lower() for a in aliases if a.strip())}
            is_present = mention_count >= 2 or bool(names_lower & chapter_fact_names)
        seen_names.add(pname.strip().lower())
        links.append(
            ChapterEntityMatchItem(
                entity_id=eid,
                primary_name=pname,
                kind=kind,
                aliases=aliases,
                mention_count=mention_count,
                is_present=is_present,
            )
        )

    loc_rows = conn.execute(
        "SELECT id, name FROM locations WHERE story_id = ? ORDER BY name ASC",
        (story_id,),
    ).fetchall()
    for row in loc_rows:
        ldata = dict(row)
        lname = str(ldata["name"]).strip()
        if lname and lname.lower() not in seen_names:
            seen_names.add(lname.lower())
            links.append(
                ChapterEntityMatchItem(
                    entity_id=f"loc:{ldata['id']}",
                    primary_name=lname,
                    kind="location",
                    aliases=[],
                )
            )
    return links


def get_entity_profile_at_chapter(
    conn: sqlite3.Connection,
    story_id: str,
    entity_id: str,
    at_chapter: int | None = None,
) -> ChapterEntityProfileResponse | None:
    if not story_exists(conn, story_id):
        return None

    max_chap_row = conn.execute(
        "SELECT COALESCE(MAX(number), 999999) AS max_num FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()
    effective_chap = at_chapter if at_chapter is not None else int(dict(max_chap_row)["max_num"])

    primary_name = ""
    kind = "character"
    faction = ""
    life_status = ""
    aliases: list[str] = []

    if entity_id.startswith("loc:"):
        loc_id = entity_id[4:]
        loc_row = conn.execute(
            "SELECT id, name FROM locations WHERE id = ? AND story_id = ?",
            (loc_id, story_id),
        ).fetchone()
        if loc_row is None:
            return None
        primary_name = str(dict(loc_row)["name"])
        kind = "location"
    else:
        ent_row = conn.execute(
            "SELECT id, primary_name, kind, faction, life_status FROM entities WHERE id = ? AND story_id = ?",
            (entity_id, story_id),
        ).fetchone()
        if ent_row is None:
            return None
        ent = dict(ent_row)
        primary_name = str(ent["primary_name"])
        kind = str(ent["kind"])
        faction = str(ent.get("faction") or "")
        life_status = str(ent.get("life_status") or "")
        aliases = [
            str(dict(r)["alias_name"])
            for r in conn.execute(
                "SELECT alias_name FROM entity_aliases WHERE entity_id = ? AND story_id = ?",
                (entity_id, story_id),
            ).fetchall()
        ]

    names_lower = {primary_name.strip().lower(), *(a.strip().lower() for a in aliases if a.strip())}

    current_location: str | None = None
    if kind == "character" and not entity_id.startswith("loc:"):
        cl_row = conn.execute(
            """
            SELECT l.name AS loc_name
            FROM character_locations cl
            JOIN locations l ON l.id = cl.location_id
            WHERE cl.story_id = ? AND cl.character_id = ? AND cl.review_status = 'approved' AND cl.from_chapter <= ?
            ORDER BY cl.from_chapter DESC, cl.created_at DESC
            LIMIT 1
            """,
            (story_id, entity_id, effective_chap),
        ).fetchone()
        if cl_row is not None:
            current_location = str(dict(cl_row)["loc_name"])

    fact_rows = conn.execute(
        """
        SELECT f.subject_name, f.predicate, f.object_name, f.start_chapter, e.quote_text
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        WHERE f.story_id = ? AND f.review_status = 'approved' AND f.start_chapter <= ?
          AND COALESCE(f.fact_tier, 'core') != 'detail'
        ORDER BY f.start_chapter DESC, f.created_at DESC
        """,
        (story_id, effective_chap),
    ).fetchall()

    recent_facts: list[EntityProfileFactItem] = []
    for r in fact_rows:
        fdata = dict(r)
        subj_low = str(fdata["subject_name"]).strip().lower()
        obj_low = str(fdata["object_name"]).strip().lower()
        if subj_low in names_lower or obj_low in names_lower:
            recent_facts.append(
                EntityProfileFactItem(
                    subject_name=str(fdata["subject_name"]),
                    predicate=str(fdata["predicate"]),
                    object_name=str(fdata["object_name"]),
                    start_chapter=int(fdata["start_chapter"]),
                    quote_text=str(fdata["quote_text"]),
                )
            )
            if len(recent_facts) >= 6:
                break

    latest_quote: str | None = recent_facts[0].quote_text if recent_facts else None
    latest_quote_chapter: int | None = recent_facts[0].start_chapter if recent_facts else None

    if latest_quote is None:
        para_rows = conn.execute(
            """
            SELECT c.number AS chapter_number, p.content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ? AND c.number <= ?
            ORDER BY c.number DESC, p.position DESC
            LIMIT 120
            """,
            (story_id, story_id, effective_chap),
        ).fetchall()
        for r in para_rows:
            pdata = dict(r)
            content_low = str(pdata["content"]).lower()
            if any(name in content_low for name in names_lower):
                latest_quote = str(pdata["content"])
                latest_quote_chapter = int(pdata["chapter_number"])
                break

    return ChapterEntityProfileResponse(
        story_id=story_id,
        entity_id=entity_id,
        primary_name=primary_name,
        kind=kind,
        aliases=aliases,
        faction=faction,
        life_status=life_status,
        current_location=current_location,
        at_chapter=effective_chap,
        latest_quote=latest_quote,
        latest_quote_chapter=latest_quote_chapter,
        recent_facts=recent_facts,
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


def _clean_aliases(primary_name: str, aliases: list[str]) -> list[str]:
    seen = {normalize_for_match(primary_name).lower()}
    cleaned: list[str] = []
    for raw in aliases:
        item = raw.strip()
        if not item:
            continue
        key = normalize_for_match(item).lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(item)
    return cleaned


COMMON_ALIAS_STOPWORDS = frozenset({
    "anh", "em", "cô", "chú", "bác", "ông", "bà", "cậu", "chị", "con",
    "nó", "hắn", "ta", "tôi", "mình", "người", "bạn", "thầy", "trò",
    "vua", "tên", "gã", "ả", "y", "nàng", "chàng", "mai", "nay",
    "qua", "sau", "trước", "khi", "lúc", "đứa", "kẻ",
})

BACKGROUND_ROLE_KEYWORDS: tuple[str, ...] = (
    "nhân viên nam",
    "nhân viên nữ",
    "nhân viên",
    "bảo vệ",
    "tài xế",
    "lễ tân",
    "phục vụ",
    "bồi bàn",
    "người qua đường",
    "khách hàng",
    "quần chúng",
    "vệ sĩ",
    "y tá",
)

DETAIL_PREDICATE_PREFIXES: tuple[str, ...] = (
    "mặc",
    "đeo",
    "cầm",
    "nhìn",
    "ngồi",
    "đứng",
    "bước",
    "cười",
    "gật",
    "lắc đầu",
    "báo cáo số liệu",
    "uống",
    "ăn",
    "đặt ly",
)

CORE_SIGNAL_KEYWORDS: tuple[str, ...] = (
    "bí mật",
    "lời hứa",
    "thỏa thuận",
    "hợp đồng",
    "giá rẻ",
    "nô lệ",
    "bạn gái",
    "bạn trai",
    "người yêu",
    "vợ",
    "chồng",
    "kẻ thù",
    "đối thủ",
    "đồng minh",
    "phản bội",
    "nợ",
    "giết",
    "chết",
    "tại ",
    "ở ",
    "chuyển về",
    "quán massage",
    "căn hộ",
)

VALID_EVIDENCE_TYPES = frozenset({"narrator", "dialogue", "action", "ai_inferred"})


def is_compound_character_name(name: str) -> bool:
    clean = name.strip()
    if not clean:
        return False
    if re.search(r"(?:\b(?:và|cùng)\b|[,&/])", clean, flags=re.IGNORECASE):
        return True
    return len(clean.split()) > 5


def is_background_character_name(name: str) -> bool:
    clean = name.strip().lower()
    if not clean:
        return False
    return any(clean == kw or clean.startswith(f"{kw} ") for kw in BACKGROUND_ROLE_KEYWORDS)


TIER_ALIASES: dict[str, str] = {
    "core": "core",
    "cốt lõi": "core",
    "cot loi": "core",
    "important": "core",
    "quan trọng": "core",
    "quan trong": "core",
    "milestone": "milestone",
    "mốc": "milestone",
    "moc": "milestone",
    "detail": "detail",
    "normal": "detail",
    "thường": "detail",
    "thuong": "detail",
    "chi tiết": "detail",
    "chi tiet": "detail",
    "chi tiết chương": "detail",
    "chi tiet chuong": "detail",
}

IMPORTANCE_ALIASES: dict[str, str] = {
    "normal": "normal",
    "thường": "normal",
    "thuong": "normal",
    "detail": "normal",
    "chi tiết": "normal",
    "important": "important",
    "quan trọng": "important",
    "quan trong": "important",
    "core": "important",
    "cốt lõi": "important",
    "milestone": "important",
    "mốc": "important",
}

WATCH_STATUS_ALIASES: dict[str, str] = {
    "": "none",
    "none": "none",
    "không": "none",
    "khong": "none",
    "watching": "watching",
    "watch": "watching",
    "đáng chú ý": "watching",
    "dang chu y": "watching",
    "chờ hint": "watching",
    "cho hint": "watching",
    "promoted": "promoted",
    "linked": "promoted",
    "đã nối": "promoted",
    "da noi": "promoted",
    "đã nâng cấp": "promoted",
    "da nang cap": "promoted",
}


def _normalize_importance(raw: str | None, fact_tier: str = "core") -> str:
    req = (raw or "").strip().lower()
    if req in IMPORTANCE_ALIASES:
        return IMPORTANCE_ALIASES[req]
    return "normal" if fact_tier == "detail" else "important"


def _normalize_watch_status(raw: str | None) -> str:
    req = (raw or "").strip().lower()
    if req not in WATCH_STATUS_ALIASES:
        raise ValueError("Trạng thái đáng chú ý phải là none, watching hoặc promoted.")
    return WATCH_STATUS_ALIASES[req]


def _resolve_fact_classification(
    requested_tier: str = "auto",
    requested_importance: str = "auto",
    *,
    is_clue: bool = False,
    has_links: bool = False,
) -> tuple[str, str]:
    """Map rõ hai hệ phân cấp, không tự phán đoán từ nội dung/tần suất.

    normal (thường) <-> detail; important (quan trọng) <-> core;
    milestone là mốc quan trọng nên luôn thuộc important.
    """
    tier_req = (requested_tier or "auto").strip().lower()
    tier = TIER_ALIASES.get(tier_req)
    importance_req = (requested_importance or "auto").strip().lower()
    importance = IMPORTANCE_ALIASES.get(importance_req)

    if tier == "milestone":
        importance = "important"
    elif importance == "normal":
        tier = "detail"
    elif importance == "important" and tier is None:
        tier = "core"
    elif tier is None:
        tier = "core"
    if importance is None:
        importance = "normal" if tier == "detail" else "important"
    if is_clue or has_links:
        importance = "important"
        if tier == "detail":
            tier = "core"
    return tier, importance


def _classify_fact_tier(
    predicate: str,
    object_val: str,
    world_truth: str,
    requested_tier: str = "auto",
    requested_importance: str = "auto",
) -> str:
    """Giữ tương thích cũ; mức do Muse/tác giả ghi, code không suy từ nội dung."""
    del predicate, object_val, world_truth
    return _resolve_fact_classification(requested_tier, requested_importance)[0]


def _normalize_evidence_type(raw: str) -> str:
    clean = raw.strip().lower()
    return clean if clean in VALID_EVIDENCE_TYPES else "narrator"


def _parse_json_str_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(value) for value in raw if str(value).strip()]
    if not raw:
        return []
    try:
        parsed = json.loads(str(raw))
    except (TypeError, ValueError):
        return []
    if isinstance(parsed, list):
        return [str(value) for value in parsed if str(value).strip()]
    return []


def _effective_fact_clue_state(item: FactImportItem) -> tuple[bool, str]:
    """Chuẩn hóa is_clue/watch_status theo tầng A/B/C/D.

    A/B không bao giờ là manh mối; C và D độ tin cao chỉ là manh mối khi có
    clue_content dạng câu hỏi; D độ tin thấp luôn ở watching. Dữ kiện cũ
    chưa có tầng giữ cờ is_clue rõ ràng nhưng vẫn cần câu hỏi riêng.
    """
    tang = (item.tang or "").strip().upper()
    generates = fact_generates_clue(
        tang, item.do_tin, item.clue_content, is_clue=item.is_clue
    )
    if tang == "D" and (item.do_tin or "").strip().lower() == "thap":
        return False, "watching"
    if tang in {"C", "D"} and not generates:
        return False, "watching"
    watch = _normalize_watch_status(item.watch_status)
    return generates, watch


def _effective_review_status(item: FactImportItem) -> str:
    """review_status tách khỏi xac_thuc/certainty.

    Adapter JSONL ghi approved-as-recorded; đường nạp cũ không khai
    review_status thì giữ luật cũ theo certainty.
    """
    if item.review_status in {"approved", "pending"}:
        return item.review_status
    certainty = (item.xac_thuc or item.certainty or "").strip().lower()
    return "approved" if certainty == "confirmed" else "pending"


def _build_name_regex(names: list[str]) -> re.Pattern[str] | None:
    filtered: list[str] = []
    for idx, raw in enumerate(names):
        cleaned = normalize_for_match(raw)
        if not cleaned:
            continue
        if idx > 0 and (len(cleaned) < 2 or cleaned.lower() in COMMON_ALIAS_STOPWORDS):
            continue
        filtered.append(cleaned)

    terms = sorted(set(filtered), key=len, reverse=True)
    if not terms:
        return None

    parts: list[str] = []
    for term in terms:
        escaped = re.escape(term)
        # Tên đơn viết hoa đầu (vd: "Mai", "Thanh", "An") luôn so khớp phân biệt hoa/thường để không đếm từ thường ("ngày mai", "âm thanh").
        if " " not in term and term[0].isupper():
            parts.append(escaped)
        else:
            parts.append(f"(?i:{escaped})")

    joined = "|".join(parts)
    return re.compile(rf"(?<!\w)(?:{joined})(?!\w)")


def _load_story_characters(conn: sqlite3.Connection, story_id: str) -> list[tuple[str, str, list[str]]]:
    ent_rows = conn.execute(
        "SELECT id, primary_name FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC",
        (story_id,),
    ).fetchall()
    alias_rows = conn.execute(
        "SELECT entity_id, alias_name FROM entity_aliases WHERE story_id = ? ORDER BY alias_name ASC",
        (story_id,),
    ).fetchall()
    aliases_map: dict[str, list[str]] = defaultdict(list)
    for row in alias_rows:
        aliases_map[row["entity_id"]].append(row["alias_name"])

    return [(row["id"], row["primary_name"], aliases_map[row["id"]]) for row in ent_rows]


def create_character(
    conn: sqlite3.Connection,
    story_id: str,
    primary_name: str,
    aliases: list[str],
) -> CharacterSummary:
    clean_primary = primary_name.strip()
    if not clean_primary:
        raise ValueError("Tên chính của nhân vật không được để trống.")
    if is_compound_character_name(clean_primary):
        raise ValueError("Không dùng tên ghép nhiều nhân vật (chứa 'và', ',', '&'). Hãy tạo từng nhân vật riêng.")
    clean_alias_list = _clean_aliases(clean_primary, aliases)
    char_id = str(uuid.uuid4())
    is_bg = 1 if is_background_character_name(clean_primary) else 0

    with conn:
        conn.execute(
            "INSERT INTO entities (id, story_id, kind, primary_name, is_background) VALUES (?, ?, 'character', ?, ?)",
            (char_id, story_id, clean_primary, is_bg),
        )
        for alias in clean_alias_list:
            conn.execute(
                "INSERT INTO entity_aliases (id, story_id, entity_id, alias_name) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), story_id, char_id, alias),
            )

    detail = get_character_detail(conn, story_id, char_id)
    assert detail is not None
    return CharacterSummary(
        id=detail.id,
        primary_name=detail.primary_name,
        aliases=detail.aliases,
        total_mentions=detail.total_mentions,
        first_chapter=detail.first_chapter,
        last_chapter=detail.last_chapter,
        is_background=bool(is_bg),
    )


def update_character_aliases(
    conn: sqlite3.Connection,
    story_id: str,
    character_id: str,
    aliases: list[str],
) -> CharacterSummary | None:
    row = conn.execute(
        "SELECT id, primary_name FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (character_id, story_id),
    ).fetchone()
    if row is None:
        return None

    clean_alias_list = _clean_aliases(row["primary_name"], aliases)
    with conn:
        conn.execute("DELETE FROM entity_aliases WHERE entity_id = ?", (character_id,))
        for alias in clean_alias_list:
            conn.execute(
                "INSERT INTO entity_aliases (id, story_id, entity_id, alias_name) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), story_id, character_id, alias),
            )

    detail = get_character_detail(conn, story_id, character_id)
    assert detail is not None
    return CharacterSummary(
        id=detail.id,
        primary_name=detail.primary_name,
        aliases=detail.aliases,
        total_mentions=detail.total_mentions,
        first_chapter=detail.first_chapter,
        last_chapter=detail.last_chapter,
    )



_IDENTITY_KEYWORDS = (
    "học", "làm thêm", "nghề", "thân phận", "cam kết", "thỏa thuận", "chủ nhân",
    "bạn", "sống", "ở lại", "mục tiêu", "điều kiện", "giới hạn", "không được",
    "phải", "kỹ năng", "năng lực", "gia đình", "quê", "tiền", "nghỉ", "nhận",
)
_GENERIC_RELATIONS = {
    "biến động", "dữ kiện nền", "câu hỏi mở", "manh mối gieo trước",
    "ổn định", "thay đổi", "dấu hiệu theo dõi",
}


def _meaningful_fact_text(world_truth: str, sau: str | None, subject: str, relation: str, obj: str) -> str:
    for candidate in (world_truth, sau or ""):
        text = " ".join((candidate or "").split()).strip()
        if len(text) >= 12:
            return text
    if relation.strip().lower() in _GENERIC_RELATIONS:
        return ""
    text = " ".join(part.strip() for part in (subject, relation, obj) if part.strip())
    return text if len(text) >= 12 else ""


def _character_identity_summaries(
    conn: sqlite3.Connection, story_id: str, chars: list[tuple[str, str, list[str]]]
) -> dict[str, str]:
    """Tóm tắt nhận diện từ mệnh đề thật tầng A/B, khử trùng; không dump nhãn tầng."""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    if not {"world_truth", "tang", "sau"}.issubset(columns):
        return {}
    rows = conn.execute(
        """
        SELECT subject_name, predicate, object_name, world_truth, sau, tang,
               fact_tier, start_chapter, created_at
        FROM facts
        WHERE story_id = ? AND review_status != 'rejected'
          AND (tang IN ('A', 'B') OR (COALESCE(tang, '') = '' AND fact_tier IN ('core', 'milestone')))
        ORDER BY start_chapter ASC, created_at ASC
        """,
        (story_id,),
    ).fetchall()
    summaries: dict[str, str] = {}
    for char_id, primary_name, aliases in chars:
        own = {normalize_for_match(name).lower() for name in [primary_name, *aliases] if name.strip()}
        scored: list[tuple[int, int, str]] = []
        seen: set[str] = set()
        for index, row in enumerate(rows):
            if normalize_for_match(row["subject_name"]).lower() not in own and normalize_for_match(row["object_name"]).lower() not in own:
                continue
            text = _meaningful_fact_text(
                row["world_truth"] or "", row["sau"], row["subject_name"], row["predicate"], row["object_name"]
            )
            key = normalize_for_match(text).lower().strip(" .")
            if not text or key in seen:
                continue
            seen.add(key)
            lowered = text.lower()
            score = sum(3 for word in _IDENTITY_KEYWORDS if word in lowered)
            score += 4 if row["tang"] == "A" else 2
            score += 2 if normalize_for_match(row["subject_name"]).lower() in own else 0
            # Ưu tiên ý ngắn, rõ; vẫn giữ thứ tự chương làm tiêu chí phụ.
            score += 2 if len(text) <= 130 else 0
            scored.append((-score, index, text.rstrip(".")))
        scored.sort()
        picked = [text for _, _, text in scored[:2]]
        if picked:
            summary = "; ".join(picked)
            summaries[char_id] = summary[:220].rstrip() + ("…" if len(summary) > 220 else "")
    return summaries


def list_unregistered_character_mentions(conn: sqlite3.Connection, story_id: str) -> list[dict[str, Any]]:
    """Liệt kê tên riêng xuất hiện trong dữ kiện nhưng chưa có hồ sơ nhân vật."""
    existing_rows = conn.execute(
        """
        SELECT primary_name AS name FROM entities WHERE story_id = ? AND kind = 'character'
        UNION
        SELECT alias_name AS name FROM entity_aliases WHERE story_id = ?
        """,
        (story_id, story_id),
    ).fetchall()
    known_norm = {normalize_for_match(str(r["name"] or "")).lower() for r in existing_rows if str(r["name"] or "").strip()}

    fact_rows = conn.execute(
        """
        SELECT subject_name, object_name, start_chapter
        FROM facts
        WHERE story_id = ? AND review_status != 'rejected'
        ORDER BY start_chapter ASC
        """,
        (story_id,),
    ).fetchall()

    counts: dict[str, dict[str, Any]] = {}
    for row in fact_rows:
        chap = int(row["start_chapter"] or 1)
        for raw in (row["subject_name"], row["object_name"]):
            name = " ".join(str(raw or "").strip().split())
            if not name or len(name) > 40 or is_compound_character_name(name):
                continue
            words = name.split()
            if len(words) > 4 or not all(w[:1].isupper() for w in words if w):
                continue
            norm = normalize_for_match(name).lower()
            if not norm or norm in known_norm:
                continue
            entry = counts.get(norm)
            if entry is None:
                counts[norm] = {
                    "name": name,
                    "mention_count": 1,
                    "first_chapter": chap,
                    "last_chapter": chap,
                }
            else:
                entry["mention_count"] += 1
                entry["first_chapter"] = min(entry["first_chapter"], chap)
                entry["last_chapter"] = max(entry["last_chapter"], chap)

    return sorted(
        counts.values(),
        key=lambda item: (-int(item["mention_count"]), int(item["first_chapter"]), str(item["name"])),
    )


def list_characters(conn: sqlite3.Connection, story_id: str) -> list[CharacterSummary]:
    chars = _load_story_characters(conn, story_id)
    if not chars:
        return []

    para_rows = conn.execute(
        """
        SELECT c.number AS chapter_number, p.content AS content
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.story_id = ? AND c.story_id = ?
        ORDER BY c.number ASC, p.position ASC
        """,
        (story_id, story_id),
    ).fetchall()
    norm_paras = [(int(r["chapter_number"]), normalize_for_match(r["content"])) for r in para_rows]

    bg_map = {
        str(r["id"]): bool(r["is_background"])
        for r in conn.execute(
            "SELECT id, is_background FROM entities WHERE story_id = ? AND kind = 'character'",
            (story_id,),
        ).fetchall()
    }
    identity_summaries = _character_identity_summaries(conn, story_id, chars)
    summaries: list[CharacterSummary] = []
    for char_id, primary_name, aliases in chars:
        pattern = _build_name_regex([primary_name, *aliases])
        total = 0
        first_ch: int | None = None
        last_ch: int | None = None
        if pattern is not None:
            for ch_num, norm_text in norm_paras:
                cnt = len(pattern.findall(norm_text))
                if cnt > 0:
                    total += cnt
                    if first_ch is None or ch_num < first_ch:
                        first_ch = ch_num
                    if last_ch is None or ch_num > last_ch:
                        last_ch = ch_num
        is_compound = is_compound_character_name(primary_name)
        is_bg = bg_map.get(char_id, False) or is_background_character_name(primary_name)
        is_suspect = is_compound or total == 0
        suspect_reason: str | None = None
        if is_compound:
            suspect_reason = "Tên cụm nhiều nhân vật"
        elif total == 0:
            suspect_reason = "0 lần xuất hiện trong văn bản"
        summaries.append(
            CharacterSummary(
                id=char_id,
                primary_name=primary_name,
                aliases=aliases,
                total_mentions=total,
                first_chapter=first_ch,
                last_chapter=last_ch,
                is_background=is_bg,
                identity_summary=identity_summaries.get(char_id, ""),
                is_suspect=is_suspect,
                suspect_reason=suspect_reason,
            )
        )
    return summaries


def get_character_detail(
    conn: sqlite3.Connection,
    story_id: str,
    character_id: str,
    at_chapter: int | None = None,
    include_detail: bool = False,
) -> CharacterDetailResponse | None:
    chars = _load_story_characters(conn, story_id)
    target = next((c for c in chars if c[0] == character_id), None)
    if target is None:
        return None

    _, primary_name, aliases = target
    patterns = {
        cid: _build_name_regex([pname, *calias])
        for cid, pname, calias in chars
    }
    name_by_id = {cid: pname for cid, pname, _ in chars}

    if at_chapter is not None:
        para_rows = conn.execute(
            """
            SELECT
                c.id AS chapter_id,
                c.number AS chapter_number,
                c.title AS chapter_title,
                p.id AS paragraph_id,
                p.position AS paragraph_position,
                p.content AS content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ? AND c.number <= ?
            ORDER BY c.number ASC, p.position ASC
            """,
            (story_id, story_id, at_chapter),
        ).fetchall()
    else:
        para_rows = conn.execute(
            """
            SELECT
                c.id AS chapter_id,
                c.number AS chapter_number,
                c.title AS chapter_title,
                p.id AS paragraph_id,
                p.position AS paragraph_position,
                p.content AS content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ?
            ORDER BY c.number ASC, p.position ASC
            """,
            (story_id, story_id),
        ).fetchall()

    loc_rows = conn.execute(
        """
        SELECT cl.from_chapter, cl.to_chapter, l.name AS location_name
        FROM character_locations cl
        JOIN locations l ON l.id = cl.location_id
        WHERE cl.story_id = ? AND cl.character_id = ? AND cl.review_status = 'approved'
        ORDER BY cl.from_chapter DESC, cl.created_at DESC
        """,
        (story_id, character_id),
    ).fetchall()
    loc_spans = [
        (int(dict(r)["from_chapter"]), dict(r)["to_chapter"], str(dict(r)["location_name"]))
        for r in loc_rows
    ]

    character_facts_all = list_facts_for_character(conn, story_id, [primary_name, *aliases], include_detail=True)
    main_fact_para_ids = {f.paragraph_id for f in character_facts_all if f.paragraph_id and f.scene_context == "main"}
    non_main_para_ids = {f.paragraph_id for f in character_facts_all if f.paragraph_id and f.scene_context != "main"}
    important_fact_para_ids = {
        f.paragraph_id for f in character_facts_all if f.paragraph_id and f.fact_tier != "detail"
    }
    clue_para_ids = {
        str(r["paragraph_id"])
        for r in conn.execute(
            "SELECT paragraph_id FROM clues WHERE story_id = ? AND paragraph_id IS NOT NULL",
            (story_id,),
        ).fetchall()
    }

    def _verified_location_for_chapter(chap_num: int) -> str | None:
        for f_ch, t_ch, loc_name in loc_spans:
            if chap_num >= f_ch and (t_ch is None or chap_num <= int(t_ch)):
                return loc_name
        return None

    chapter_counts: dict[str, int] = defaultdict(int)
    chapter_meta: dict[str, tuple[int, str]] = {}
    co_para_counts: dict[str, int] = defaultdict(int)
    co_chapters: dict[str, set[str]] = defaultdict(set)
    chapter_present: dict[str, set[str]] = defaultdict(set)
    backlinks: list[CharacterBacklinkItem] = []

    target_pattern = patterns[character_id]
    for row in para_rows:
        if target_pattern is None:
            continue
        norm_text = normalize_for_match(row["content"])
        target_hits = len(target_pattern.findall(norm_text))
        if target_hits == 0:
            continue

        chap_id = row["chapter_id"]
        chap_num = int(row["chapter_number"])
        para_id = str(row["paragraph_id"])
        verified_loc = _verified_location_for_chapter(chap_num)
        is_present = para_id in main_fact_para_ids or (
            verified_loc is not None and para_id not in non_main_para_ids
        )
        raw_content = str(row["content"]).strip()
        excerpt = raw_content if len(raw_content) <= 180 else f"{raw_content[:177]}..."
        is_important = is_present or (para_id in important_fact_para_ids) or (para_id in clue_para_ids)
        backlinks.append(
            CharacterBacklinkItem(
                chapter_id=str(chap_id),
                chapter_number=chap_num,
                chapter_title=str(row["chapter_title"]),
                paragraph_id=para_id,
                paragraph_position=int(row["paragraph_position"]),
                excerpt=excerpt,
                presence_type="present" if is_present else "mentioned_only",
                location_name=verified_loc if is_present else None,
                is_important=is_important,
            )
        )

        chapter_counts[chap_id] += target_hits
        chapter_meta[chap_id] = (chap_num, row["chapter_title"])
        chapter_present[chap_id].add(character_id)

        for other_id, other_pat in patterns.items():
            if other_id == character_id or other_pat is None:
                continue
            if other_pat.search(norm_text):
                co_para_counts[other_id] += 1
                co_chapters[other_id].add(chap_id)

    # Cũng tính các cặp cùng xuất hiện trong cùng một chương (dù khác đoạn)
    for row in para_rows:
        chap_id = row["chapter_id"]
        if chap_id not in chapter_counts:
            continue
        norm_text = normalize_for_match(row["content"])
        for other_id, other_pat in patterns.items():
            if other_id == character_id or other_pat is None:
                continue
            if other_pat.search(norm_text):
                co_chapters[other_id].add(chap_id)

    chapter_hits = [
        CharacterChapterHit(
            chapter_id=cid,
            number=chapter_meta[cid][0],
            title=chapter_meta[cid][1],
            mention_count=cnt,
        )
        for cid, cnt in sorted(chapter_counts.items(), key=lambda kv: chapter_meta[kv[0]][0])
    ]
    total_mentions = sum(h.mention_count for h in chapter_hits)
    first_chapter = chapter_hits[0].number if chapter_hits else None
    last_chapter = chapter_hits[-1].number if chapter_hits else None

    co_mentions = [
        CoMentionItem(
            character_id=other_id,
            primary_name=name_by_id[other_id],
            shared_paragraphs=co_para_counts[other_id],
            shared_chapters=len(co_chapters[other_id]),
        )
        for other_id in co_chapters
    ]
    co_mentions.sort(
        key=lambda item: (-item.shared_paragraphs, -item.shared_chapters, item.primary_name)
    )

    character_facts = list_facts_for_character(
        conn,
        story_id,
        [primary_name, *aliases],
        at_chapter=at_chapter,
        include_detail=include_detail,
    )
    knowledge_items = list_character_knowledge(conn, story_id, character_id, at_chapter=at_chapter)

    return CharacterDetailResponse(
        id=character_id,
        story_id=story_id,
        primary_name=primary_name,
        aliases=aliases,
        first_chapter=first_chapter,
        last_chapter=last_chapter,
        total_mentions=total_mentions,
        chapters=chapter_hits,
        co_mentions=co_mentions,
        facts=character_facts,
        knowledge=knowledge_items,
        backlinks=backlinks,
    )


VALID_SECRET_KNOWLEDGE_STATES = frozenset(
    {"known", "unknown", "suspected", "false_belief", "unknown_unspecified"}
)


def _infer_knowledge_state(note: str) -> str:
    clean = note.strip().lower()
    if not clean or "chưa xác định" in clean or "chưa ghi" in clean:
        return "unknown_unspecified"
    if "nghi ngờ" in clean or "nghi" in clean:
        return "suspected"
    if "hiểu sai" in clean or "nhầm" in clean or "tưởng" in clean:
        return "false_belief"
    if "chưa biết" in clean or "không biết" in clean:
        return "unknown"
    return "known"


def _normalize_clue_key_text(text: str) -> str:
    return normalize_for_match(text).lower().strip(" .!?…\"'“”‘’")


def _dedupe_pending_clues(conn: sqlite3.Connection, story_id: str) -> None:
    """Gộp manh mối pending trùng nội dung/chương/bằng chứng.

    Hai bản được coi là trùng khi cùng truyện, nội dung đã chuẩn hóa và
    chương gieo, đồng thời cùng đoạn bằng chứng hoặc cùng câu gốc. Bản
    manual được ưu tiên giữ, rồi tới bản có source_fact_id; metadata thủ
    công còn thiếu trên bản giữ lại được lấy từ bản trùng trước khi xóa.
    """
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(clues)").fetchall()}
    if not {"source_fact_id", "is_explicit"}.issubset(cols):
        return
    has_origin = "origin" in cols
    rows = [
        dict(row)
        for row in conn.execute(
            f"""
            SELECT id, content, planted_chapter, chapter_id, paragraph_id,
                   paragraph_position, quote_text, evidence_status, due_chapter, postpone_reason,
                   thread_id, source_fact_id, is_explicit, created_at
                   {", COALESCE(origin, '') AS origin, COALESCE(clue_key, '') AS clue_key" if has_origin else ""}
            FROM clues
            WHERE story_id = ? AND status = 'pending'
            ORDER BY created_at ASC, id ASC
            """,
            (story_id,),
        ).fetchall()
    ]
    parent = list(range(len(rows)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    buckets: dict[tuple[Any, ...], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        base = (
            _normalize_clue_key_text(str(row.get("content") or "")),
            row.get("planted_chapter"),
            str(row.get("chapter_id") or ""),
        )
        if row.get("paragraph_id"):
            buckets[(*base, "paragraph", str(row["paragraph_id"]))].append(index)
        quote_key = _normalize_clue_key_text(str(row.get("quote_text") or ""))
        if quote_key:
            buckets[(*base, "quote", quote_key)].append(index)
    for indexes in buckets.values():
        for index in indexes[1:]:
            union(indexes[0], index)

    groups: dict[int, list[int]] = defaultdict(list)
    for index in range(len(rows)):
        groups[find(index)].append(index)

    def keeper_rank(index: int) -> tuple[int, int, int, int, str, str]:
        row = rows[index]
        metadata = sum(
            bool(row.get(field))
            for field in ("due_chapter", "postpone_reason", "thread_id", "quote_text", "paragraph_id")
        )
        return (
            0 if str(row.get("origin") or "") == "manual" else 1,
            0 if row.get("source_fact_id") else 1,
            0 if row.get("is_explicit") else 1,
            -metadata,
            str(row.get("created_at") or ""),
            str(row.get("id") or ""),
        )

    for indexes in groups.values():
        if len(indexes) < 2:
            continue
        keeper_index = min(indexes, key=keeper_rank)
        keeper = rows[keeper_index]
        merged = dict(keeper)
        for index in indexes:
            if index == keeper_index:
                continue
            duplicate = rows[index]
            for field in (
                "chapter_id",
                "paragraph_id",
                "paragraph_position",
                "quote_text",
                "due_chapter",
                "postpone_reason",
                "thread_id",
            ):
                if not merged.get(field) and duplicate.get(field):
                    merged[field] = duplicate[field]
        conn.execute(
            """
            UPDATE clues
            SET chapter_id = ?, paragraph_id = ?, paragraph_position = ?,
                quote_text = ?, due_chapter = ?, postpone_reason = ?, thread_id = ?
            WHERE id = ? AND story_id = ?
            """,
            (
                merged.get("chapter_id"),
                merged.get("paragraph_id"),
                merged.get("paragraph_position"),
                str(merged.get("quote_text") or ""),
                merged.get("due_chapter"),
                str(merged.get("postpone_reason") or ""),
                str(merged.get("thread_id") or ""),
                str(keeper["id"]),
                story_id,
            ),
        )
        for index in indexes:
            if index != keeper_index:
                conn.execute(
                    "DELETE FROM clues WHERE id = ? AND story_id = ? AND status = 'pending'",
                    (str(rows[index]["id"]), story_id),
                )


def _chapter_paragraph_norms(
    conn: sqlite3.Connection, story_id: str
) -> tuple[dict[str, list[str]], dict[int, list[str]]]:
    """Đoạn gốc đã chuẩn hóa theo chương (id và số chương) để tìm quote."""
    by_id: dict[str, list[str]] = defaultdict(list)
    by_number: dict[int, list[str]] = defaultdict(list)
    for row in conn.execute(
        """
        SELECT p.chapter_id, c.number AS chapter_number, p.content
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.story_id = ? AND c.story_id = ?
        ORDER BY c.number ASC, p.position ASC
        """,
        (story_id, story_id),
    ).fetchall():
        norm = normalize_for_match(str(row["content"] or ""))
        by_id[str(row["chapter_id"])].append(norm)
        by_number[int(row["chapter_number"])].append(norm)
    return dict(by_id), dict(by_number)


def _quote_found_in_norms(quote_text: str, paragraph_norms: list[str]) -> bool:
    """Quote phải xuất hiện nguyên văn trong một đoạn của chương tương ứng.

    Chỉ chuẩn hóa như hiện có: khoảng trắng, dấu ngoặc/gạch ngang ba chấm
    qua ``normalize_for_match``, và bỏ dấu câu bao quanh quote. Không khớp
    mờ, không tìm sang chương khác.
    """
    norm_quote = normalize_for_match(quote_text or "").strip(" \t\"'“”‘’").rstrip(".!?…")
    if not norm_quote:
        return False
    return any(norm_quote in para_norm for para_norm in paragraph_norms)


def _prune_pending_without_evidence(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_norms: tuple[dict[str, list[str]], dict[int, list[str]]] | None = None,
) -> tuple[int, int]:
    """Loại thẻ pending không có bằng chứng tìm thấy trong chương gốc.

    Luật (người dùng: không tìm được quote thì loại luôn, không treo cảnh
    báo):

    - Dữ kiện ``review_status='pending'`` có quote rỗng hoặc không thấy
      trong chương của bằng chứng: xóa dữ kiện và bằng chứng mồ côi, trừ
      bằng chứng ``needs_review`` đã bị mất sau khi nhập lại chương.
    - Manh mối ``status='pending'`` có neo chương/đoạn (explicit, legacy
      hay manual đã neo) mà quote rỗng/không thấy trong chương tương ứng:
      xóa thẻ, trừ manh mối manual có bằng chứng ``needs_review`` sau nhập lại.
      Manh mối manual không neo là ghi chú riêng nên được giữ.
    - Lịch sử đã chốt (manh mối resolved, dữ kiện approved/rejected)
      không bao giờ bị xóa ở đây, kể cả khi chương sau này bị sửa mất
      quote.

    Hàm không tự mở giao dịch; nơi gọi bọc ``with conn``. Trả về
    ``(số dữ kiện đã xóa, số manh mối đã xóa)``.
    """
    if chapter_norms is None:
        chapter_norms_by_id, chapter_norms_by_number = _chapter_paragraph_norms(
            conn, story_id
        )
    else:
        chapter_norms_by_id, chapter_norms_by_number = chapter_norms

    facts_deleted = 0
    pending_facts = conn.execute(
        """
        SELECT f.id AS fact_id, f.evidence_id, e.chapter_id, e.quote_text, e.status AS evidence_status
        FROM facts f
        LEFT JOIN evidences e ON e.id = f.evidence_id
        WHERE f.story_id = ? AND f.review_status = 'pending'
        """,
        (story_id,),
    ).fetchall()
    orphan_evidence_ids: list[str] = []
    for row in pending_facts:
        # Bằng chứng bị mất sau khi nhập lại chương phải được giữ để tác giả kiểm tra.
        if row["evidence_status"] == "needs_review":
            continue
        norms = chapter_norms_by_id.get(str(row["chapter_id"]), [])
        if _quote_found_in_norms(str(row["quote_text"] or ""), norms):
            continue
        conn.execute(
            "DELETE FROM facts WHERE id = ? AND story_id = ? AND review_status = 'pending'",
            (str(row["fact_id"]), story_id),
        )
        facts_deleted += 1
        orphan_evidence_ids.append(str(row["evidence_id"]))
    if orphan_evidence_ids:
        # Chỉ dọn bằng chứng mồ côi thật sự: còn dữ kiện/kiến thức/cảnh báo
        # nào tham chiếu thì giữ nguyên.
        reference_checks: list[str] = []
        existing_tables = {
            str(r["name"])
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        for table, column in (
            ("facts", "evidence_id"),
            ("character_knowledge", "evidence_id"),
            ("contradiction_alerts", "evidence_a_id"),
            ("contradiction_alerts", "evidence_b_id"),
            ("character_locations", "evidence_id"),
            ("character_chapter_snapshots", "evidence_id"),
        ):
            if table in existing_tables:
                reference_checks.append(
                    f"NOT EXISTS (SELECT 1 FROM {table} WHERE {column} = evidences.id)"
                )
        if reference_checks:
            for evidence_id in orphan_evidence_ids:
                conn.execute(
                    "DELETE FROM evidences WHERE id = ? AND story_id = ? AND "
                    + " AND ".join(reference_checks),
                    (evidence_id, story_id),
                )

    clue_cols = {row["name"] for row in conn.execute("PRAGMA table_info(clues)").fetchall()}
    has_origin = "origin" in clue_cols
    pending_clues = conn.execute(
        f"""
        SELECT id, planted_chapter, chapter_id, paragraph_id, quote_text,
               source_fact_id, evidence_status
               {", COALESCE(origin, '') AS origin" if has_origin else ", '' AS origin"}
        FROM clues
        WHERE story_id = ? AND status = 'pending'
        """,
        (story_id,),
    ).fetchall()
    clues_deleted = 0
    for row in pending_clues:
        data = dict(row)
        anchored = bool(data.get("chapter_id") or data.get("paragraph_id"))
        if str(data.get("origin") or "") == "manual" and data.get("evidence_status") == "needs_review":
            continue
        if str(data.get("origin") or "") == "manual" and not anchored:
            # Ghi chú manual riêng, không neo bằng chứng: giữ.
            continue
        chapter_id = str(data.get("chapter_id") or "")
        if not chapter_id and data.get("paragraph_id"):
            para_row = conn.execute(
                "SELECT chapter_id FROM paragraphs WHERE id = ? AND story_id = ?",
                (str(data["paragraph_id"]), story_id),
            ).fetchone()
            chapter_id = str(para_row["chapter_id"]) if para_row is not None else ""
        if chapter_id:
            norms = chapter_norms_by_id.get(chapter_id, [])
        elif data.get("planted_chapter") is not None:
            norms = chapter_norms_by_number.get(int(data["planted_chapter"]), [])
        else:
            norms = []
        if _quote_found_in_norms(str(data.get("quote_text") or ""), norms):
            continue
        conn.execute(
            "DELETE FROM clues WHERE id = ? AND story_id = ? AND status = 'pending'",
            (str(data["id"]), story_id),
        )
        clues_deleted += 1
    return facts_deleted, clues_deleted


def _cleanup_legacy_auto_clues(conn: sqlite3.Connection, story_id: str) -> None:
    """Xóa manh mối pending mồ côi do bộ tự đồng bộ cũ sinh ra.

    Chỉ manh mối ``origin='manual'`` mới được giữ khi không có dữ kiện
    nguồn. Manh mối legacy_auto (hoặc chưa có origin) không nguồn bị dọn
    để giữ bất biến pending = C/D đủ điều kiện + manual. Manh mối đã trả
    được giữ như lịch sử.
    """
    clue_cols = {row["name"] for row in conn.execute("PRAGMA table_info(clues)").fetchall()}
    if "origin" not in clue_cols:
        return
    conn.execute(
        """
        DELETE FROM clues
        WHERE story_id = ?
          AND status = 'pending'
          AND source_fact_id IS NULL
          AND COALESCE(origin, '') != 'manual'
        """,
        (story_id,),
    )


def _sync_explicit_clues_from_facts(conn: sqlite3.Connection, story_id: str) -> None:
    """Đồng bộ manh mối theo luật tầng A/B/C/D.

    Bất biến sau đồng bộ: pending = manh mối sinh từ dữ kiện C (hoặc D độ
    tin cao, hoặc dữ kiện cũ is_clue rõ ràng) có clue_content dạng câu hỏi,
    đã ghi nhận (review_status='approved') và quote tìm thấy nguyên văn
    trong chương gốc, cộng manh mối manual (manual đã neo chương/đoạn cũng
    phải có quote tìm thấy; manual không neo là ghi chú riêng). Thẻ pending
    và dữ kiện pending thiếu bằng chứng bị loại, trừ bản ghi cần kiểm tra
    sau nhập lại; lịch sử resolved/approved được giữ. A/B, D độ tin thấp và dữ kiện thiếu
    câu hỏi riêng không sinh manh mối; không fallback sang
    world_truth/su_kien. xac_thuc không chặn sinh manh mối: câu hỏi C
    unknown vẫn vào hàng chờ.
    """
    fact_cols = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    clue_cols = {row["name"] for row in conn.execute("PRAGMA table_info(clues)").fetchall()}
    if "is_clue" not in fact_cols or "source_fact_id" not in clue_cols:
        with conn:
            _prune_pending_without_evidence(conn, story_id)
        return
    has_tang = "tang" in fact_cols
    has_origin = "origin" in clue_cols
    with conn:
        chapter_norms = _chapter_paragraph_norms(conn, story_id)
        chapter_norms_by_id = chapter_norms[0]
        _prune_pending_without_evidence(conn, story_id, chapter_norms)
        _cleanup_legacy_auto_clues(conn, story_id)
        if has_origin:
            # Gán origin/clue_key cho bản ghi tạo trực tiếp chưa qua migration.
            conn.execute(
                "UPDATE clues SET origin = 'explicit_fact' WHERE story_id = ? "
                "AND source_fact_id IS NOT NULL AND COALESCE(origin, '') IN ('', 'legacy_auto')",
                (story_id,),
            )
            conn.execute(
                "UPDATE clues SET clue_key = 'manual:' || id WHERE story_id = ? "
                "AND origin = 'manual' AND COALESCE(clue_key, '') = ''",
                (story_id,),
            )
        fact_rows = conn.execute(
            f"""
            SELECT f.id, f.subject_name, f.predicate, f.object_name, f.start_chapter,
                   f.world_truth, COALESCE(f.clue_content, '') AS clue_content,
                   COALESCE(f.clue_thread_id, '') AS clue_thread_id,
                   COALESCE(f.is_clue, 0) AS is_clue,
                   {("COALESCE(f.tang, '') AS tang, COALESCE(f.do_tin, '') AS do_tin, "
                     "COALESCE(f.client_key, '') AS client_key,") if has_tang else
                    "'' AS tang, '' AS do_tin, '' AS client_key,"}
                   e.chapter_id, e.paragraph_id, e.quote_text,
                   c.number AS chapter_number, p.position AS paragraph_position
            FROM facts f
            JOIN evidences e ON e.id = f.evidence_id
            JOIN chapters c ON c.id = e.chapter_id
            LEFT JOIN paragraphs p ON p.id = e.paragraph_id
            WHERE f.story_id = ? AND f.review_status = 'approved'
            ORDER BY c.number ASC, COALESCE(p.position, 0) ASC, f.created_at ASC
            """,
            (story_id,),
        ).fetchall()
        eligible: dict[str, dict[str, Any]] = {}
        for row in fact_rows:
            r = dict(row)
            # Dữ kiện approved mất quote trong chương gốc (chương đã sửa)
            # vẫn là lịch sử, nhưng không sinh/giữ thẻ manh mối pending.
            if fact_generates_clue(
                str(r.get("tang") or ""),
                str(r.get("do_tin") or ""),
                str(r.get("clue_content") or ""),
                is_clue=bool(r.get("is_clue")),
            ) and _quote_found_in_norms(
                str(r.get("quote_text") or ""),
                chapter_norms_by_id.get(str(r["chapter_id"]), []),
            ):
                eligible[str(r["id"])] = r

        # Manh mối pending sinh từ dữ kiện không còn đủ điều kiện (A/B, D
        # thấp, thiếu câu hỏi, bị từ chối/xóa) bị bỏ. Đã trả thì giữ lịch sử.
        pending_source_rows = conn.execute(
            "SELECT id, source_fact_id FROM clues WHERE story_id = ? "
            "AND status = 'pending' AND source_fact_id IS NOT NULL",
            (story_id,),
        ).fetchall()
        for row in pending_source_rows:
            if str(row["source_fact_id"]) not in eligible:
                conn.execute(
                    "DELETE FROM clues WHERE id = ? AND story_id = ? AND status = 'pending'",
                    (str(row["id"]), story_id),
                )

        valid_thread_ids = {
            str(r["id"])
            for r in conn.execute(
                "SELECT id FROM story_threads WHERE story_id = ?", (story_id,)
            ).fetchall()
        } if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'story_threads'"
        ).fetchone() else set()
        existing_rows = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT id, source_fact_id, content, status, thread_id, planted_chapter,
                       chapter_id, paragraph_id, quote_text
                       {", COALESCE(origin, '') AS origin, COALESCE(clue_key, '') AS clue_key" if has_origin else ""}
                FROM clues WHERE story_id = ?
                """,
                (story_id,),
            ).fetchall()
        ]
        existing_by_source = {
            str(r["source_fact_id"]): r for r in existing_rows if r.get("source_fact_id")
        }
        existing_by_clue_key = {
            str(r.get("clue_key")): r
            for r in existing_rows
            if str(r.get("clue_key") or "")
        }
        # Manh mối manual trùng nguyên văn câu hỏi + chương + bằng chứng đã
        # đại diện cho dữ kiện này; không sinh thêm bản explicit trùng.
        manual_keys = {
            (
                _normalize_clue_key_text(str(r.get("content") or "")),
                r.get("planted_chapter"),
                str(r.get("paragraph_id") or ""),
                _normalize_clue_key_text(str(r.get("quote_text") or "")),
            )
            for r in existing_rows
            if r.get("status") == "pending" and str(r.get("origin") or "") == "manual"
        }

        for fact_id, r in eligible.items():
            content = str(r.get("clue_content") or "").strip()
            clue_key = str(r.get("client_key") or "").strip() or f"fact:{fact_id}"
            thread_id = str(r.get("clue_thread_id") or "").strip()
            if thread_id not in valid_thread_ids:
                thread_id = ""
            existing = existing_by_source.get(fact_id) or existing_by_clue_key.get(clue_key)
            if existing is not None:
                if str(existing["status"]) == "pending":
                    if has_origin:
                        conn.execute(
                            """
                            UPDATE clues
                            SET content = ?, planted_chapter = ?, chapter_id = ?, paragraph_id = ?,
                                paragraph_position = ?, quote_text = ?, thread_id = ?,
                                is_explicit = 1, origin = 'explicit_fact', clue_key = ?,
                                source_fact_id = ?
                            WHERE id = ? AND story_id = ?
                            """,
                            (
                                content,
                                int(r["chapter_number"]),
                                str(r["chapter_id"]),
                                r["paragraph_id"],
                                r["paragraph_position"],
                                str(r["quote_text"] or ""),
                                thread_id,
                                clue_key,
                                fact_id,
                                str(existing["id"]),
                                story_id,
                            ),
                        )
                    else:
                        conn.execute(
                            """
                            UPDATE clues
                            SET content = ?, planted_chapter = ?, chapter_id = ?, paragraph_id = ?,
                                paragraph_position = ?, quote_text = ?, thread_id = ?, is_explicit = 1
                            WHERE id = ? AND story_id = ?
                            """,
                            (
                                content,
                                int(r["chapter_number"]),
                                str(r["chapter_id"]),
                                r["paragraph_id"],
                                r["paragraph_position"],
                                str(r["quote_text"] or ""),
                                thread_id,
                                str(existing["id"]),
                                story_id,
                            ),
                        )
                # Đã trả: giữ lịch sử, không sinh lại pending.
                continue
            manual_key = (
                _normalize_clue_key_text(content),
                int(r["chapter_number"]),
                str(r["paragraph_id"] or ""),
                _normalize_clue_key_text(str(r["quote_text"] or "")),
            )
            if manual_key in manual_keys:
                continue
            clue_id = str(uuid.uuid4())
            if has_origin:
                conn.execute(
                    """
                    INSERT INTO clues (
                        id, story_id, content, planted_chapter, status, chapter_id, paragraph_id,
                        paragraph_position, quote_text, thread_id, source_fact_id, is_explicit,
                        origin, clue_key
                    ) VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, 1, 'explicit_fact', ?)
                    """,
                    (
                        clue_id,
                        story_id,
                        content,
                        int(r["chapter_number"]),
                        str(r["chapter_id"]),
                        r["paragraph_id"],
                        r["paragraph_position"],
                        str(r["quote_text"] or ""),
                        thread_id,
                        fact_id,
                        clue_key,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO clues (
                        id, story_id, content, planted_chapter, status, chapter_id, paragraph_id,
                        paragraph_position, quote_text, thread_id, source_fact_id, is_explicit
                    ) VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        clue_id,
                        story_id,
                        content,
                        int(r["chapter_number"]),
                        str(r["chapter_id"]),
                        r["paragraph_id"],
                        r["paragraph_position"],
                        str(r["quote_text"] or ""),
                        thread_id,
                        fact_id,
                    ),
                )

        _dedupe_pending_clues(conn, story_id)


# Tên cũ giữ để các nơi gọi cũ không vỡ; hành vi mới chỉ đồng bộ manh mối rõ ràng.
def _sync_hanging_clues_from_facts(conn: sqlite3.Connection, story_id: str) -> None:
    _sync_explicit_clues_from_facts(conn, story_id)


def _compute_clue_lifecycle(
    status: str,
    postpone_reason: str,
    planted_chapter: int | None,
    due_chapter: int | None,
    current_chapter: int,
    threshold: int,
) -> str:
    if status == "resolved":
        return "resolved"
    if postpone_reason.strip():
        return "postponed"
    if due_chapter is not None and current_chapter > due_chapter:
        return "overdue"
    if planted_chapter is not None and (current_chapter - planted_chapter) > threshold:
        return "overdue"
    return "pending"


_CLUE_STOPWORDS = frozenset(
    {
        "nhân",
        "vật",
        "chương",
        "trong",
        "người",
        "được",
        "cùng",
        "không",
        "những",
        "chiếc",
        "một",
        "hắn",
        "nàng",
        "của",
        "với",
        "cho",
        "này",
        "kia",
        "đang",
        "từng",
        "bị",
        "làm",
        "khi",
        "nếu",
        "sau",
        "trước",
        "phải",
        "muốn",
        "biết",
        "thật",
        "việc",
        "điều",
        "chuyện",
        "anh",
        "em",
        "chị",
        "nơi",
        "chỗ",
        "lần",
        "ngày",
        "hôm",
        "rồi",
        "nữa",
        "vẫn",
        "chỉ",
        "rất",
        "quá",
        "hơn",
        "nhất",
        "vậy",
        "thế",
        "sao",
        "tại",
        "bởi",
        "nên",
        "còn",
        "cũng",
        "đã",
        "sẽ",
    }
)
def _extract_clue_tokens(text: str) -> set[str]:
    norm = normalize_for_match(text).lower()
    raw_tokens = re.findall(r"[^\W\d_]{2,}", norm, flags=re.UNICODE)
    return {tok for tok in raw_tokens if len(tok) >= 3 and tok not in _CLUE_STOPWORDS}


def _build_clue_thread_context(
    conn: sqlite3.Connection, story_id: str
) -> tuple[dict[str, str], list[tuple[str, str, int, set[str]]]]:
    thread_rows = conn.execute(
        "SELECT id, name FROM story_threads WHERE story_id = ? ORDER BY created_at ASC",
        (story_id,),
    ).fetchall()
    names_by_id = {str(r["id"]): str(r["name"]) for r in thread_rows}
    entry_rows = conn.execute(
        "SELECT thread_id, chapter_number, summary FROM thread_entries WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    entries: list[tuple[str, str, int, set[str]]] = []
    for er in entry_rows:
        tid = str(er["thread_id"])
        tname = names_by_id.get(tid, "")
        entries.append((tid, tname, int(er["chapter_number"]), _extract_clue_tokens(str(er["summary"]))))
    return names_by_id, entries


def _resolve_clue_thread(
    explicit_tid: str,
    clue_content: str,
    planted_chapter: int | None,
    names_by_id: dict[str, str],
    thread_entries: list[tuple[str, str, int, set[str]]],
) -> tuple[str, str]:
    if explicit_tid and explicit_tid in names_by_id:
        return explicit_tid, names_by_id[explicit_tid]
    clue_tokens = _extract_clue_tokens(clue_content)
    best_score = 0
    best_tid = ""
    best_name = "Chưa gắn tuyến"
    for tid, tname in names_by_id.items():
        name_tokens = _extract_clue_tokens(tname)
        score = len(clue_tokens & name_tokens) * 3
        if score > best_score:
            best_score = score
            best_tid = tid
            best_name = tname
    for tid, tname, ch_num, entry_tokens in thread_entries:
        overlap = len(clue_tokens & entry_tokens)
        if overlap == 0:
            continue
        score = overlap * 2 + (1 if planted_chapter is not None and ch_num == planted_chapter else 0)
        if score > best_score:
            best_score = score
            best_tid = tid
            best_name = tname or names_by_id.get(tid, "Chưa gắn tuyến")
    return (best_tid, best_name) if best_score > 0 else ("", "Chưa gắn tuyến")


def _load_later_evidence_pool(
    conn: sqlite3.Connection, story_id: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], set[str]]:
    fact_cols = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    has_tang = "tang" in fact_cols
    fact_rows = conn.execute(
        f"""
        SELECT c.number AS chapter_number, e.chapter_id, e.paragraph_id,
               p.position AS paragraph_position, e.quote_text,
               f.id AS fact_id, f.subject_name, f.predicate, f.object_name, f.world_truth
               {(", COALESCE(f.tang, '') AS tang, COALESCE(f.thao_tac, '') AS thao_tac, "
                 "COALESCE(f.lien_quan, '[]') AS lien_quan, "
                 "COALESCE(f.client_key, '') AS client_key, "
                 "COALESCE(f.chu_the, '[]') AS chu_the") if has_tang else
                ", '' AS tang, '' AS thao_tac, '[]' AS lien_quan, '' AS client_key, '[]' AS chu_the"}
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND f.review_status = 'approved'
        ORDER BY c.number ASC, COALESCE(p.position, 0) ASC
        """,
        (story_id,),
    ).fetchall()
    para_rows = conn.execute(
        """
        SELECT c.number AS chapter_number, c.id AS chapter_id,
               p.id AS paragraph_id, p.position AS paragraph_position, p.content
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.story_id = ? AND c.story_id = ?
        ORDER BY c.number ASC, p.position ASC
        """,
        (story_id, story_id),
    ).fetchall()
    facts_pool = [
        {
            **dict(r),
            "lien_quan_list": _parse_json_str_list(dict(r).get("lien_quan")),
            "chu_the_list": _parse_json_str_list(dict(r).get("chu_the")),
        }
        for r in fact_rows
    ]
    paras_pool = [
        {
            "chapter_number": int(r["chapter_number"]),
            "chapter_id": str(r["chapter_id"]),
            "paragraph_id": str(r["paragraph_id"]),
            "paragraph_position": int(r["paragraph_position"]),
            "content": str(r["content"]).strip(),
        }
        for r in para_rows
    ]
    entity_tokens: set[str] = set()
    for row in conn.execute(
        "SELECT primary_name AS name FROM entities WHERE story_id = ? "
        "UNION ALL SELECT alias_name AS name FROM entity_aliases WHERE story_id = ?",
        (story_id, story_id),
    ).fetchall():
        entity_tokens.update(tokenize_text(str(row["name"])))
    # Trùng tên nhân vật/chủ thể không chứng tỏ đoạn sau trả lời manh mối.
    for item in facts_pool:
        entity_tokens.update(tokenize_text(str(item.get("subject_name") or "")))
        for name in item.get("chu_the_list", []):
            entity_tokens.update(tokenize_text(str(name)))
    return facts_pool, paras_pool, entity_tokens


_RESOLUTION_STOPWORDS = _CLUE_STOPWORDS | frozenset(
    {
        "vì",
        "sao",
        "gì",
        "nào",
        "đâu",
        "ai",
        "có",
        "là",
        "thì",
        "mà",
        "ở",
        "ra",
        "lên",
        "xuống",
        "vào",
        "đi",
        "đến",
        "từ",
        "theo",
        "như",
        "về",
        "để",
        "bằng",
        "hay",
        "hoặc",
        "cả",
        "đều",
        "cứ",
        "hãy",
        "đừng",
        "chưa",
        "đó",
        "ấy",
        "nó",
        "họ",
        "ta",
        "mình",
        "tôi",
        "bạn",
        "cô",
        "cậu",
        "ông",
        "bà",
        "mẹ",
        "cha",
        "bố",
    }
)

# Dấu hiệu giải đáp rõ ràng: đoạn sau phải tự nói nó đang trả lời, không chỉ
# nhắc lại nhân vật/chi tiết (cảnh quan hệ, vòng cổ xuất hiện lại...).
_ANSWER_SIGNAL_TERMS = (
    "hóa ra",
    "hoá ra",
    "thật ra",
    "lý do là",
    "nguyên nhân là",
    "bí mật là",
    "sự thật là",
    "chính vì",
    "sở dĩ",
    "là vì",
    "bởi vì",
    "thú nhận",
    "giải thích rằng",
    "giải thích là",
    "lộ ra rằng",
    "phát hiện ra rằng",
    "phát hiện rằng",
    "cuối cùng cũng biết",
    "cuối cùng đã biết",
    "đã rõ lý do",
    "rõ lý do",
    "trả lời rằng",
    "nói rõ rằng",
    "cho biết lý do",
    "hoàn thành minh ước",
    "minh ước hoàn thành",
    "trao trả",
    "đã trả lại",
    "trả lại cho",
)


def _resolution_tokens(text: str) -> list[str]:
    return [tok for tok in tokenize_text(text) if tok not in _RESOLUTION_STOPWORDS]


def _distinctive_bigrams(tokens: list[str], entity_tokens: set[str]) -> set[tuple[str, str]]:
    return {
        (tokens[i], tokens[i + 1])
        for i in range(len(tokens) - 1)
        if tokens[i] not in entity_tokens and tokens[i + 1] not in entity_tokens
    }


def _mention_suggestion_score(
    clue_content: str, quote_text: str, entity_tokens: set[str]
) -> tuple[int, float, list[str], list[tuple[str, str]]] | None:
    """Chấm một quote hiển thị theo luật nhắc lại chặt.

    Chỉ xét chính quote sẽ hiển thị (không xét world_truth/object ẩn):
    bắt buộc dấu hiệu giải đáp rõ, ít nhất một bigram đặc trưng của manh
    mối xuất hiện nguyên cụm trong quote, overlap >= 3 token đặc trưng và
    coverage >= 0.5.
    """
    clue_tokens = _resolution_tokens(clue_content)
    distinctive = [tok for tok in clue_tokens if tok not in entity_tokens]
    distinctive_set = set(distinctive)
    if len(distinctive_set) < 3:
        return None
    quote_lower = normalize_for_match(quote_text).lower()
    if not any(term in quote_lower for term in _ANSWER_SIGNAL_TERMS):
        return None
    quote_tokens = _resolution_tokens(quote_text)
    quote_token_set = set(quote_tokens) - entity_tokens
    matched = sorted(distinctive_set & quote_token_set)
    overlap = len(matched)
    coverage = overlap / len(distinctive_set) if distinctive_set else 0.0
    if overlap < 3 or coverage < 0.5:
        return None
    clue_bigrams = _distinctive_bigrams(clue_tokens, entity_tokens)
    quote_bigrams = {
        (quote_tokens[i], quote_tokens[i + 1]) for i in range(len(quote_tokens) - 1)
    }
    matched_bigrams = sorted(clue_bigrams & quote_bigrams)
    if not matched_bigrams:
        return None
    return overlap, coverage, matched, matched_bigrams


def _excerpt_around_match(content: str, clue_content: str, limit: int = 220) -> str:
    """Cắt đoạn hiển thị quanh dấu hiệu giải đáp để quote chứa phần đã khớp."""
    if len(content) <= limit:
        return content
    lower = normalize_for_match(content).lower()
    anchor = -1
    for term in _ANSWER_SIGNAL_TERMS:
        pos = lower.find(term)
        if pos >= 0:
            anchor = pos
            break
    if anchor < 0:
        for tok in _resolution_tokens(clue_content):
            pos = lower.find(tok)
            if pos >= 0:
                anchor = pos
                break
    if anchor < 0:
        return f"{content[: limit - 3]}..."
    start = max(0, anchor - 60)
    end = min(len(content), start + limit)
    start = max(0, end - limit)
    excerpt = content[start:end].strip()
    if start > 0:
        excerpt = f"...{excerpt}"
    if end < len(content):
        excerpt = f"{excerpt}..."
    return excerpt


def _suggest_clue_resolution(
    clue_content: str,
    planted_chapter: int | None,
    status: str,
    facts_pool: list[dict[str, Any]],
    paras_pool: list[dict[str, Any]],
    entity_tokens: set[str] | None = None,
    clue_refs: set[str] | None = None,
    planted_paragraph_position: int | None = None,
) -> ClueResolutionSuggestion | None:
    """Hai nhãn đề xuất trả, không lẫn nhau.

    1. ``resolve_link``: dữ kiện ``thao_tac=resolve`` có ``lien_quan`` trỏ
       tới manh mối này (clue id/clue_key/source fact/client_key). Đây là
       nhãn duy nhất được duyệt hàng loạt bằng use_suggested.
    2. ``mention``: đoạn/dữ kiện sau nhắc lại kèm dấu hiệu giải đáp rõ,
       bigram đặc trưng trong chính quote hiển thị, coverage >= 0.5 và
       overlap >= 3. Chỉ gợi ý cho tác giả xem.
    """
    if status != "pending" or planted_chapter is None:
        return None
    entity_tokens = entity_tokens or set()
    refs = {ref for ref in (clue_refs or set()) if ref}

    def is_after(chapter_number: int, paragraph_position: Any) -> bool:
        if chapter_number > planted_chapter:
            return True
        if chapter_number < planted_chapter:
            return False
        if planted_paragraph_position is None or paragraph_position is None:
            return False
        return int(paragraph_position) > planted_paragraph_position

    # 1) Link resolve tường minh.
    resolve_candidates = [
        item
        for item in facts_pool
        if str(item.get("thao_tac") or "").lower() == "resolve"
        and refs
        and refs.intersection(str(ref) for ref in item.get("lien_quan_list", []))
        and is_after(int(item["chapter_number"]), item.get("paragraph_position"))
    ]
    if resolve_candidates:
        hit = min(
            resolve_candidates,
            key=lambda item: (
                int(item["chapter_number"]),
                int(item.get("paragraph_position") or 0),
            ),
        )
        return ClueResolutionSuggestion(
            chapter_number=int(hit["chapter_number"]),
            chapter_id=str(hit["chapter_id"]),
            paragraph_id=hit["paragraph_id"],
            paragraph_position=hit["paragraph_position"],
            quote_text=str(hit["quote_text"]),
            reason=(
                f"Có dữ kiện giải đáp (link resolve) ở Chương {hit['chapter_number']}: "
                "dữ kiện resolve trỏ thẳng tới manh mối này."
            ),
            kind="resolve_link",
            matched_tokens=[],
            coverage=1.0,
            overlap=0,
        )

    # 2) Nhắc lại kèm dấu hiệu giải đáp, chỉ xét quote sẽ hiển thị.
    best: tuple[tuple[float, int], dict[str, Any], str, tuple[int, float, list[str], list[tuple[str, str]]]] | None = None
    for item in facts_pool:
        if int(item["chapter_number"]) <= planted_chapter:
            continue
        quote_text = str(item.get("quote_text") or "")
        scored = _mention_suggestion_score(clue_content, quote_text, entity_tokens)
        if scored is None:
            continue
        overlap, coverage, _, _ = scored
        rank = (coverage, overlap)
        if best is None or rank > best[0]:
            best = (rank, item, quote_text, scored)
    for para in paras_pool:
        if para["chapter_number"] <= planted_chapter:
            continue
        excerpt = _excerpt_around_match(str(para["content"]), clue_content)
        scored = _mention_suggestion_score(clue_content, excerpt, entity_tokens)
        if scored is None:
            continue
        overlap, coverage, _, _ = scored
        # Ưu tiên dữ kiện đã duyệt hơn đoạn thô khi điểm bằng nhau.
        rank = (coverage, overlap)
        if best is None or rank > best[0]:
            best = (rank, para, excerpt, scored)
    if best is None:
        return None
    _, hit, quote_text, (overlap, coverage, matched, matched_bigrams) = best
    bigram_text = ", ".join(f"{a} {b}" for a, b in matched_bigrams[:3])
    return ClueResolutionSuggestion(
        chapter_number=int(hit["chapter_number"]),
        chapter_id=str(hit["chapter_id"]),
        paragraph_id=hit["paragraph_id"],
        paragraph_position=hit["paragraph_position"],
        quote_text=quote_text,
        reason=(
            f"Đoạn sau nhắc lại và có dấu hiệu giải đáp ở Chương {hit['chapter_number']} "
            f"(cụm trùng: {bigram_text}; bao phủ {coverage:.0%}, trùng {overlap} từ đặc trưng). "
            "Chỉ là gợi ý, cần tác giả xác nhận."
        ),
        kind="mention",
        matched_tokens=matched,
        coverage=round(coverage, 3),
        overlap=overlap,
    )


def _row_to_clue(
    row: sqlite3.Row,
    current_chapter: int = 0,
    threshold: int = 10,
    thread_id: str = "",
    thread_name: str = "Chưa gắn tuyến",
    resolution_suggestion: ClueResolutionSuggestion | None = None,
) -> ClueItem:
    data: dict[str, Any] = dict(row)
    postpone_reason = str(data.get("postpone_reason") or "")
    due_chap = data.get("due_chapter")
    planted_chap = data["planted_chapter"]
    explicit_tid = thread_id or str(data.get("thread_id") or "")
    lifecycle = _compute_clue_lifecycle(
        str(data["status"]),
        postpone_reason,
        int(planted_chap) if planted_chap is not None else None,
        int(due_chap) if due_chap is not None else None,
        current_chapter,
        threshold,
    )
    return ClueItem(
        id=data["id"],
        story_id=data["story_id"],
        content=data["content"],
        planted_chapter=planted_chap,
        resolved_chapter=data["resolved_chapter"],
        status=data["status"],
        chapter_id=data["chapter_id"],
        paragraph_id=data["paragraph_id"],
        paragraph_position=data["paragraph_position"],
        quote_text=data["quote_text"],
        evidence_status=str(data.get("evidence_status") or "valid"),
        due_chapter=due_chap,
        postpone_reason=postpone_reason,
        lifecycle_state=lifecycle,
        thread_id=explicit_tid,
        thread_name=thread_name,
        source_fact_id=str(data["source_fact_id"]) if data.get("source_fact_id") else None,
        is_explicit=bool(data.get("is_explicit", 1)),
        origin=str(data.get("origin") or ""),
        clue_key=str(data.get("clue_key") or ""),
        tang=str(data.get("source_tang") or "").strip().upper(),
        resolution_suggestion=resolution_suggestion,
    )


def list_clues(conn: sqlite3.Connection, story_id: str, status: str | None = None) -> list[ClueItem]:
    _sync_hanging_clues_from_facts(conn, story_id)
    story_row = conn.execute("SELECT clue_threshold FROM stories WHERE id = ?", (story_id,)).fetchone()
    threshold = int(story_row["clue_threshold"]) if story_row is not None else 10
    max_row = conn.execute(
        "SELECT COALESCE(MAX(number), 0) AS max_chap FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()
    current_chapter = int(max_row["max_chap"]) if max_row is not None else 0
    if status in ("pending", "resolved"):
        rows = conn.execute(
            """
            SELECT id, story_id, content, planted_chapter, resolved_chapter, status,
                   chapter_id, paragraph_id, paragraph_position, quote_text, evidence_status, due_chapter, postpone_reason,
                   COALESCE(thread_id, '') AS thread_id, source_fact_id, COALESCE(is_explicit, 1) AS is_explicit, COALESCE(origin, '') AS origin, COALESCE(clue_key, '') AS clue_key, COALESCE((SELECT NULLIF(f.client_key, '') FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_client_key, COALESCE((SELECT f.tang FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_tang
            FROM clues
            WHERE story_id = ? AND status = ?
            ORDER BY COALESCE(planted_chapter, 0) ASC, created_at ASC, id ASC
            """,
            (story_id, status),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT id, story_id, content, planted_chapter, resolved_chapter, status,
                   chapter_id, paragraph_id, paragraph_position, quote_text, evidence_status, due_chapter, postpone_reason,
                   COALESCE(thread_id, '') AS thread_id, source_fact_id, COALESCE(is_explicit, 1) AS is_explicit, COALESCE(origin, '') AS origin, COALESCE(clue_key, '') AS clue_key, COALESCE((SELECT NULLIF(f.client_key, '') FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_client_key, COALESCE((SELECT f.tang FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_tang
            FROM clues
            WHERE story_id = ?
            ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END,
                     COALESCE(planted_chapter, 0) ASC,
                     created_at ASC,
                     id ASC
            """,
            (story_id,),
        ).fetchall()
    names_by_id, thread_entries = _build_clue_thread_context(conn, story_id)
    facts_pool, paras_pool, entity_tokens = _load_later_evidence_pool(conn, story_id)
    result: list[ClueItem] = []
    for row in rows:
        rd = dict(row)
        planted = int(rd["planted_chapter"]) if rd["planted_chapter"] is not None else None
        tid, tname = _resolve_clue_thread(
            str(rd.get("thread_id") or ""),
            str(rd["content"]),
            planted,
            names_by_id,
            thread_entries,
        )
        clue_refs = {
            str(rd.get("id") or ""),
            str(rd.get("clue_key") or ""),
            str(rd.get("source_fact_id") or ""),
            str(rd.get("source_client_key") or ""),
        }
        suggestion = _suggest_clue_resolution(
            str(rd["content"]),
            planted,
            str(rd["status"]),
            facts_pool,
            paras_pool,
            entity_tokens,
            clue_refs=clue_refs,
            planted_paragraph_position=(
                int(rd["paragraph_position"]) if rd.get("paragraph_position") is not None else None
            ),
        )
        result.append(
            _row_to_clue(
                row,
                current_chapter=current_chapter,
                threshold=threshold,
                thread_id=tid,
                thread_name=tname,
                resolution_suggestion=suggestion,
            )
        )
    return result


def create_clue(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_id: str,
    paragraph_id: str,
    content: str,
    quote_text: str,
    thread_id: str = "",
) -> ClueItem | None:
    clean_content = content.strip()
    if not clean_content:
        raise ValueError("Nội dung manh mối không được để trống.")

    clean_thread_id = thread_id.strip()
    if clean_thread_id:
        trow = conn.execute(
            "SELECT id FROM story_threads WHERE id = ? AND story_id = ?",
            (clean_thread_id, story_id),
        ).fetchone()
        if trow is None:
            raise ValueError("Không tìm thấy tuyến truyện được chọn trong truyện này.")

    row = conn.execute(
        """
        SELECT c.number AS chapter_number, p.position AS paragraph_position, p.content AS paragraph_content
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.id = ? AND p.chapter_id = ? AND p.story_id = ? AND c.story_id = ?
        """,
        (paragraph_id, chapter_id, story_id, story_id),
    ).fetchone()
    if row is None:
        return None

    para_content = row["paragraph_content"]
    clean_quote = quote_text.strip() or para_content
    if normalize_for_match(clean_quote) not in normalize_for_match(para_content):
        raise ValueError("Câu gốc làm bằng chứng không tồn tại trong đoạn văn đã chọn.")

    clue_id = str(uuid.uuid4())
    with conn:
        conn.execute(
            """
            INSERT INTO clues (
                id, story_id, content, planted_chapter, status,
                chapter_id, paragraph_id, paragraph_position, quote_text, thread_id, is_explicit,
                origin, clue_key
            )
            VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, 1, 'manual', ?)
            """,
            (
                clue_id,
                story_id,
                clean_content,
                int(row["chapter_number"]),
                chapter_id,
                paragraph_id,
                int(row["paragraph_position"]),
                clean_quote,
                clean_thread_id,
                f"manual:{clue_id}",
            ),
        )
    created = conn.execute(
        """
        SELECT id, story_id, content, planted_chapter, resolved_chapter, status,
               chapter_id, paragraph_id, paragraph_position, quote_text, evidence_status, due_chapter, postpone_reason,
               COALESCE(thread_id, '') AS thread_id, source_fact_id, COALESCE(is_explicit, 1) AS is_explicit, COALESCE(origin, '') AS origin, COALESCE(clue_key, '') AS clue_key, COALESCE((SELECT NULLIF(f.client_key, '') FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_client_key, COALESCE((SELECT f.tang FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_tang
        FROM clues
        WHERE id = ?
        """,
        (clue_id,),
    ).fetchone()
    assert created is not None
    names_by_id, thread_entries = _build_clue_thread_context(conn, story_id)
    tid, tname = _resolve_clue_thread(
        clean_thread_id,
        clean_content,
        int(row["chapter_number"]),
        names_by_id,
        thread_entries,
    )
    return _row_to_clue(created, thread_id=tid, thread_name=tname)


def resolve_clue(
    conn: sqlite3.Connection,
    story_id: str,
    clue_id: str,
    resolved_chapter: int,
) -> ClueItem | None:
    if resolved_chapter < 1:
        raise ValueError("Số chương trả manh mối phải từ 1 trở lên.")

    existing = conn.execute(
        "SELECT id FROM clues WHERE id = ? AND story_id = ?",
        (clue_id, story_id),
    ).fetchone()
    if existing is None:
        return None

    with conn:
        conn.execute(
            "UPDATE clues SET status = 'resolved', resolved_chapter = ? WHERE id = ? AND story_id = ?",
            (resolved_chapter, clue_id, story_id),
        )
    updated = conn.execute(
        """
        SELECT id, story_id, content, planted_chapter, resolved_chapter, status,
               chapter_id, paragraph_id, paragraph_position, quote_text, evidence_status, due_chapter, postpone_reason,
               COALESCE(thread_id, '') AS thread_id, source_fact_id, COALESCE(is_explicit, 1) AS is_explicit, COALESCE(origin, '') AS origin, COALESCE(clue_key, '') AS clue_key, COALESCE((SELECT NULLIF(f.client_key, '') FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_client_key, COALESCE((SELECT f.tang FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_tang
        FROM clues
        WHERE id = ?
        """,
        (clue_id,),
    ).fetchone()
    assert updated is not None
    return _row_to_clue(updated)


def batch_update_clues(
    conn: sqlite3.Connection,
    story_id: str,
    clue_ids: list[str],
    action: str,
    *,
    resolved_chapter: int | None = None,
    due_chapter: int | None = None,
    postpone_reason: str = "",
    use_suggested: bool = False,
) -> ClueBatchActionResponse:
    unique_ids = list(dict.fromkeys(cid.strip() for cid in clue_ids if cid.strip()))
    if not unique_ids:
        raise ValueError("Cần chọn ít nhất một manh mối để duyệt hàng loạt.")

    all_clues = {c.id: c for c in list_clues(conn, story_id)}
    target_clues = [all_clues[cid] for cid in unique_ids if cid in all_clues]
    if not target_clues:
        raise ValueError("Không tìm thấy manh mối hợp lệ trong truyện đang chọn.")

    max_row = conn.execute(
        "SELECT COALESCE(MAX(number), 1) AS max_chap FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()
    fallback_chap = max(1, int(max_row["max_chap"])) if max_row is not None else 1

    updated_count = 0
    with conn:
        for clue in target_clues:
            if action == "resolve":
                res_ch = resolved_chapter
                if (
                    res_ch is None
                    and use_suggested
                    and clue.resolution_suggestion is not None
                    and clue.resolution_suggestion.kind == "resolve_link"
                ):
                    # Chỉ link resolve tường minh mới được duyệt hàng loạt;
                    # gợi ý nhắc lại (mention) không tự thành chương trả.
                    res_ch = clue.resolution_suggestion.chapter_number
                if res_ch is None:
                    res_ch = clue.planted_chapter or fallback_chap
                if res_ch < 1:
                    raise ValueError("Số chương trả manh mối phải từ 1 trở lên.")
                conn.execute(
                    "UPDATE clues SET status = 'resolved', resolved_chapter = ?, postpone_reason = '' "
                    "WHERE id = ? AND story_id = ?",
                    (res_ch, clue.id, story_id),
                )
            elif action == "postpone":
                reason = postpone_reason.strip() or "Tạm gác lại"
                conn.execute(
                    "UPDATE clues SET postpone_reason = ? WHERE id = ? AND story_id = ?",
                    (reason, clue.id, story_id),
                )
            elif action == "reopen":
                conn.execute(
                    "UPDATE clues SET status = 'pending', resolved_chapter = NULL, postpone_reason = '' "
                    "WHERE id = ? AND story_id = ?",
                    (clue.id, story_id),
                )
            elif action == "set_due":
                if due_chapter is not None and due_chapter < 1:
                    raise ValueError("Chương dự kiến trả phải từ 1 trở lên.")
                conn.execute(
                    "UPDATE clues SET due_chapter = ? WHERE id = ? AND story_id = ?",
                    (due_chapter, clue.id, story_id),
                )
            updated_count += 1

    return ClueBatchActionResponse(
        story_id=story_id,
        updated_count=updated_count,
        clues=list_clues(conn, story_id),
    )


def get_forgotten_clues(conn: sqlite3.Connection, story_id: str) -> ForgottenCluesResponse | None:
    _sync_hanging_clues_from_facts(conn, story_id)
    story_row = conn.execute(
        "SELECT clue_threshold FROM stories WHERE id = ?",
        (story_id,),
    ).fetchone()
    if story_row is None:
        return None

    story_data: dict[str, Any] = dict(story_row)
    threshold = int(story_data["clue_threshold"])
    max_row = conn.execute(
        "SELECT COALESCE(MAX(number), 0) AS max_chap FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()
    current_chapter = int(dict(max_row)["max_chap"]) if max_row is not None else 0

    rows = conn.execute(
        """
        SELECT id, story_id, content, planted_chapter, resolved_chapter, status,
               chapter_id, paragraph_id, paragraph_position, quote_text, evidence_status, due_chapter,
               postpone_reason, COALESCE(thread_id, '') AS thread_id, source_fact_id,
               COALESCE(is_explicit, 1) AS is_explicit, COALESCE(origin, '') AS origin,
               COALESCE(clue_key, '') AS clue_key,
               COALESCE((SELECT NULLIF(f.client_key, '') FROM facts f WHERE f.id = clues.source_fact_id), '') AS source_client_key
        FROM clues
        WHERE story_id = ? AND status = 'pending' AND planted_chapter IS NOT NULL
        ORDER BY planted_chapter ASC, id ASC
        """,
        (story_id,),
    ).fetchall()

    forgotten: list[ForgottenClueItem] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        planted = int(data["planted_chapter"])
        elapsed = max(0, current_chapter - planted)
        if elapsed > threshold:
            forgotten.append(
                ForgottenClueItem(
                    id=data["id"],
                    story_id=data["story_id"],
                    content=data["content"],
                    planted_chapter=planted,
                    resolved_chapter=data["resolved_chapter"],
                    status=data["status"],
                    chapter_id=data["chapter_id"],
                    paragraph_id=data["paragraph_id"],
                    paragraph_position=data["paragraph_position"],
                    quote_text=data["quote_text"],
                    evidence_status=str(data.get("evidence_status") or "valid"),
                    due_chapter=data.get("due_chapter"),
                    postpone_reason=str(data.get("postpone_reason") or ""),
                    thread_id=str(data.get("thread_id") or ""),
                    source_fact_id=str(data["source_fact_id"]) if data.get("source_fact_id") else None,
                    is_explicit=bool(data.get("is_explicit", 1)),
                    origin=str(data.get("origin") or ""),
                    clue_key=str(data.get("clue_key") or ""),
                    chapters_elapsed=elapsed,
                    current_chapter=current_chapter,
                )
            )
    forgotten.sort(key=lambda item: (-item.chapters_elapsed, item.planted_chapter or 0))
    return ForgottenCluesResponse(
        story_id=story_id,
        threshold=threshold,
        current_chapter=current_chapter,
        forgotten_clues=forgotten,
    )


def update_clue_threshold(
    conn: sqlite3.Connection,
    story_id: str,
    threshold: int,
) -> ForgottenCluesResponse | None:
    if threshold < 1:
        raise ValueError("Ngưỡng cảnh báo phải từ 1 chương trở lên.")
    if not story_exists(conn, story_id):
        return None
    with conn:
        conn.execute(
            "UPDATE stories SET clue_threshold = ? WHERE id = ?",
            (threshold, story_id),
        )
    return get_forgotten_clues(conn, story_id)


def _compute_foreshadowing_gap(
    world_truth: str,
    character_knowledge_note: str,
    reader_seen_note: str,
    start_chapter: int,
    reader_seen_chapter: int | None,
) -> bool:
    wt = world_truth.strip().lower()
    ck = character_knowledge_note.strip().lower()
    rn = reader_seen_note.strip().lower()
    if not (wt or ck or rn or reader_seen_chapter is not None):
        return False
    if reader_seen_chapter is None and (wt or ck):
        return True
    if reader_seen_chapter is not None and reader_seen_chapter > start_chapter:
        return True
    if wt and ck and wt != ck:
        return True
    if wt and rn and wt != rn:
        return True
    return False


_FACT_BASE_SELECT = """
        SELECT
            f.id, f.subject_name, f.predicate, f.object_name,
            f.start_chapter, f.end_chapter, f.scene_context, f.certainty,
            f.review_status, f.fact_tier, COALESCE(f.is_tier_pinned, 0) AS is_tier_pinned,
            COALESCE(f.importance_level, 'important') AS importance_level,
            COALESCE(f.is_clue, 0) AS is_clue,
            COALESCE(f.clue_content, '') AS clue_content,
            COALESCE(f.clue_thread_id, '') AS clue_thread_id,
            COALESCE(f.watch_status, 'none') AS watch_status,
            COALESCE(f.location_name, '') AS location_name,
            (
                SELECT GROUP_CONCAT(linked_id)
                FROM (
                    SELECT CASE WHEN fl.fact_id = f.id THEN fl.linked_fact_id ELSE fl.fact_id END AS linked_id
                    FROM fact_links fl
                    WHERE fl.story_id = f.story_id AND (fl.fact_id = f.id OR fl.linked_fact_id = f.id)
                )
            ) AS linked_fact_ids_csv,
            COALESCE(f.tang, '') AS tang, COALESCE(f.thao_tac, '') AS thao_tac,
            COALESCE(f.xac_thuc, '') AS xac_thuc, COALESCE(f.do_tin, '') AS do_tin,
            COALESCE(f.ly_do, '') AS ly_do, f.truoc, f.sau,
            COALESCE(f.lien_quan, '[]') AS lien_quan,
            COALESCE(f.client_key, '') AS client_key, COALESCE(f.nguon, '') AS nguon,
            f.nguoi_cung_cap, COALESCE(f.chu_the, '[]') AS chu_the,
            COALESCE(f.short_title, '') AS short_title,
            f.evidence_type, f.review_note, f.reviewed_at,
            f.world_truth, f.character_knowledge_note, f.reader_seen_note, f.reader_seen_chapter,
            e.chapter_id, c.number AS chapter_number, e.paragraph_id,
            p.position AS paragraph_position, e.quote_text, e.status AS evidence_status
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
"""


def _fetch_fact_by_id(conn: sqlite3.Connection, story_id: str, fact_id: str) -> FactItem | None:
    row = conn.execute(
        _FACT_BASE_SELECT + " WHERE f.id = ? AND f.story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    return _row_to_fact(row) if row is not None else None


def _row_to_fact(row: sqlite3.Row) -> FactItem:
    data: dict[str, Any] = dict(row)
    world_truth = str(data.get("world_truth") or "")
    char_note = str(data.get("character_knowledge_note") or "")
    reader_note = str(data.get("reader_seen_note") or "")
    reader_chap = data.get("reader_seen_chapter")
    start_chap = int(data["start_chapter"])
    return FactItem(
        id=data["id"],
        subject=data["subject_name"],
        relation=data["predicate"],
        object=data["object_name"],
        start_chapter=start_chap,
        end_chapter=data["end_chapter"],
        scene_context=data["scene_context"],
        certainty=data["certainty"],
        chapter_id=data["chapter_id"],
        chapter_number=int(data["chapter_number"]),
        paragraph_id=data["paragraph_id"],
        paragraph_position=data["paragraph_position"],
        quote_text=data["quote_text"],
        evidence_status=data["evidence_status"],
        review_status=data["review_status"],
        fact_tier=str(data.get("fact_tier") or "core"),
        importance_level=_normalize_importance(
            str(data.get("importance_level") or "auto"), str(data.get("fact_tier") or "core")
        ),
        is_clue=bool(data.get("is_clue")),
        clue_content=str(data.get("clue_content") or ""),
        clue_thread_id=str(data.get("clue_thread_id") or ""),
        watch_status=_normalize_watch_status(str(data.get("watch_status") or "none")),
        linked_fact_ids=[
            item for item in str(data.get("linked_fact_ids_csv") or "").split(",") if item
        ],
        location_name=str(data.get("location_name") or ""),
        is_tier_pinned=bool(data.get("is_tier_pinned")),
        evidence_type=str(data.get("evidence_type") or "narrator"),
        review_note=data["review_note"],
        reviewed_at=data["reviewed_at"],
        world_truth=world_truth,
        character_knowledge_note=char_note,
        reader_seen_note=reader_note,
        reader_seen_chapter=int(reader_chap) if reader_chap is not None else None,
        has_foreshadowing_gap=_compute_foreshadowing_gap(
            world_truth, char_note, reader_note, start_chap, int(reader_chap) if reader_chap is not None else None
        ),
        tang=str(data.get("tang") or ""),
        thao_tac=str(data.get("thao_tac") or ""),
        xac_thuc=str(data.get("xac_thuc") or ""),
        do_tin=str(data.get("do_tin") or ""),
        ly_do=str(data.get("ly_do") or ""),
        truoc=str(data["truoc"]) if data.get("truoc") else None,
        sau=str(data["sau"]) if data.get("sau") else None,
        lien_quan=_parse_json_str_list(data.get("lien_quan")),
        client_key=str(data.get("client_key") or ""),
        nguon=str(data.get("nguon") or ""),
        nguoi_cung_cap=str(data["nguoi_cung_cap"]) if data.get("nguoi_cung_cap") else None,
        chu_the=_parse_json_str_list(data.get("chu_the")),
        short_title=derive_short_title(
            str(data.get("short_title") or ""),
            data["subject_name"],
            data["predicate"],
        ),
    )


def list_facts_for_character(
    conn: sqlite3.Connection,
    story_id: str,
    names: list[str],
    at_chapter: int | None = None,
    include_detail: bool = False,
) -> list[FactItem]:
    norm_names = {normalize_for_match(n).lower() for n in names if n.strip()}
    if not norm_names:
        return []

    chapter_clause = ""
    params: list[Any] = [story_id, story_id]
    if at_chapter is not None:
        chapter_clause = " AND f.start_chapter <= ? AND (f.end_chapter IS NULL OR f.end_chapter >= ?)"
        params.extend([at_chapter, at_chapter])
    detail_clause = "" if include_detail else " AND COALESCE(f.fact_tier, 'core') != 'detail'"

    rows = conn.execute(
        _FACT_BASE_SELECT
        + f" WHERE f.story_id = ? AND c.story_id = ? AND f.review_status = 'approved'{chapter_clause}{detail_clause} "
        "ORDER BY f.start_chapter ASC, COALESCE(p.position, 0) ASC, f.created_at ASC",
        tuple(params),
    ).fetchall()

    matched: list[FactItem] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        subj = normalize_for_match(data["subject_name"]).lower()
        obj = normalize_for_match(data["object_name"]).lower()
        if subj in norm_names or obj in norm_names:
            matched.append(_row_to_fact(row))
    return matched



def _promote_linked_fact(conn: sqlite3.Connection, story_id: str, fact_id: str) -> None:
    conn.execute(
        """
        UPDATE facts
        SET importance_level = 'important',
            fact_tier = CASE WHEN COALESCE(fact_tier, 'core') = 'detail' THEN 'core' ELSE fact_tier END,
            watch_status = 'promoted'
        WHERE id = ? AND story_id = ?
        """,
        (fact_id, story_id),
    )


def _link_facts(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    linked_fact_ids: list[str],
    link_reason: str = "",
) -> list[str]:
    """Nối hai dữ kiện và nâng cả hai thành quan trọng/đã nâng cấp."""
    clean_ids = list(dict.fromkeys(item.strip() for item in linked_fact_ids if item.strip()))
    clean_ids = [item for item in clean_ids if item != fact_id]
    for linked_id in clean_ids:
        exists = conn.execute(
            "SELECT 1 FROM facts WHERE id = ? AND story_id = ?",
            (linked_id, story_id),
        ).fetchone()
        if exists is None:
            raise ValueError(f"Không tìm thấy dữ kiện liên kết {linked_id} trong truyện này.")
        first, second = sorted((fact_id, linked_id))
        conn.execute(
            """
            INSERT INTO fact_links (id, story_id, fact_id, linked_fact_id, link_reason)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(story_id, fact_id, linked_fact_id)
            DO UPDATE SET link_reason = excluded.link_reason
            """,
            (str(uuid.uuid4()), story_id, first, second, link_reason.strip()),
        )
        _promote_linked_fact(conn, story_id, linked_id)
    if clean_ids:
        _promote_linked_fact(conn, story_id, fact_id)
    return clean_ids


def _apply_import_classification(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    item: FactImportItem,
    resolved_linked_ids: list[str],
) -> tuple[str, str, str, bool]:
    has_links = bool(resolved_linked_ids)
    effective_is_clue, effective_watch = _effective_fact_clue_state(item)
    fact_tier, importance = _resolve_fact_classification(
        item.fact_tier,
        item.importance_level,
        is_clue=effective_is_clue,
        has_links=has_links,
    )
    watch_status = effective_watch
    if has_links and watch_status == "none":
        watch_status = "promoted"
    current = conn.execute(
        "SELECT fact_tier, importance_level, COALESCE(is_tier_pinned, 0) AS pinned "
        "FROM facts WHERE id = ? AND story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if current is not None and bool(current["pinned"]):
        # Tác giả đã ghim mức: nạp lại không được lặng lẽ hạ/nâng mức đó.
        # Chỉ tín hiệu mới rất rõ (đánh dấu manh mối hoặc nối hint) mới nâng
        # dữ kiện thường đã ghim lên quan trọng.
        pinned_tier = str(current["fact_tier"] or "core")
        if pinned_tier == "detail" and (effective_is_clue or has_links):
            fact_tier, importance = "core", "important"
        else:
            fact_tier = pinned_tier
            importance = "normal" if pinned_tier == "detail" else "important"
    conn.execute(
        """
        UPDATE facts
        SET fact_tier = ?, importance_level = ?, is_clue = ?, clue_content = ?,
            clue_thread_id = ?, watch_status = ?, location_name = ?,
            tang = ?, thao_tac = ?, xac_thuc = ?, do_tin = ?, ly_do = ?,
            truoc = ?, sau = ?, lien_quan = ?, client_key = ?, nguon = ?,
            nguoi_cung_cap = ?, chu_the = ?, certainty = ?, review_status = ?
        WHERE id = ? AND story_id = ?
        """,
        (
            fact_tier,
            importance,
            1 if effective_is_clue else 0,
            item.clue_content.strip(),
            item.clue_thread_id.strip(),
            watch_status,
            item.location_name.strip(),
            (item.tang or "").strip().upper(),
            (item.thao_tac or "").strip().lower(),
            (item.xac_thuc or "").strip().lower(),
            (item.do_tin or "").strip().lower(),
            (item.ly_do or "").strip(),
            (item.truoc or "").strip() or None,
            (item.sau or "").strip() or None,
            json.dumps([ref.strip() for ref in item.lien_quan if ref.strip()], ensure_ascii=False),
            item.client_key.strip(),
            (item.nguon or "").strip().lower(),
            (item.nguoi_cung_cap or "").strip() or None,
            json.dumps([name.strip() for name in item.chu_the if name.strip()], ensure_ascii=False),
            (item.xac_thuc or item.certainty or "").strip().lower(),
            _effective_review_status(item),
            fact_id,
            story_id,
        ),
    )
    if resolved_linked_ids:
        _link_facts(conn, story_id, fact_id, resolved_linked_ids, item.link_reason)
    return fact_tier, importance, watch_status, effective_is_clue



def import_facts(
    conn: sqlite3.Connection,
    story_id: str,
    items: list[FactImportItem],
    only_first_5_chapters: bool = False,
    replace_existing: bool = False,
) -> FactImportResponse:
    accepted: list[FactItem] = []
    rejected: list[RejectedFactItem] = []
    skipped_count = 0
    deferred_count = 0
    replaced_count = 0
    removed_compound_entities = 0

    validated: list[tuple[FactImportItem, dict[str, Any], int, int, str]] = []
    batch_client_keys_all = [other.client_key.strip() for other in items if other.client_key.strip()]
    duplicate_client_keys = {
        key for key in batch_client_keys_all if batch_client_keys_all.count(key) > 1
    }
    seen_client_keys: set[str] = set()
    for idx, item in enumerate(items, start=1):
        chap_num = item.evidence.chapter_number
        para_pos = item.evidence.paragraph_position
        quote_raw = item.evidence.quote_text.strip()

        if only_first_5_chapters and chap_num > 5:
            deferred_count += 1
            continue

        if not item.subject.strip() or not item.relation.strip():
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason="Thiếu chủ thể hoặc quan hệ của dữ kiện.",
                )
            )
            continue

        if not quote_raw:
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason="Thiếu câu gốc làm bằng chứng.",
                )
            )
            continue

        para_row = conn.execute(
            """
            SELECT c.id AS chapter_id, p.id AS paragraph_id, p.content AS content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE c.story_id = ? AND p.story_id = ? AND c.number = ? AND p.position = ?
            """,
            (story_id, story_id, chap_num, para_pos),
        ).fetchone()

        if para_row is None:
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason=f"Không tìm thấy chương {chap_num}, đoạn {para_pos} trong truyện đang chọn.",
                )
            )
            continue

        para_data: dict[str, Any] = dict(para_row)
        if normalize_for_match(quote_raw) not in normalize_for_match(para_data["content"]):
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason=f"Câu trích không tồn tại trong chương {chap_num}, đoạn {para_pos}.",
                )
            )
            continue
        field_errors = validate_fact_import_item_fields(item)
        if item.client_key.strip() in duplicate_client_keys:
            if item.client_key.strip() in seen_client_keys:
                field_errors.append(
                    f"client_key '{item.client_key.strip()}' bị trùng trong cùng lô nạp."
                )
            seen_client_keys.add(item.client_key.strip())
        if field_errors:
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason=" ".join(field_errors),
                )
            )
            continue
        try:
            _normalize_watch_status(item.watch_status)
        except ValueError as exc:
            rejected.append(
                RejectedFactItem(index=idx, subject=item.subject, relation=item.relation, reason=str(exc))
            )
            continue
        batch_client_keys = {other.client_key.strip() for other in items if other.client_key.strip()}
        missing_client_keys = [
            key.strip() for key in item.linked_client_keys if key.strip() and key.strip() not in batch_client_keys
        ]
        if missing_client_keys:
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason=f"Không tìm thấy dữ kiện liên kết trong cùng lô: {', '.join(missing_client_keys)}.",
                )
            )
            continue
        missing_linked_ids: list[str] = []
        for linked_id in item.linked_fact_ids:
            clean_linked_id = linked_id.strip()
            if not clean_linked_id:
                continue
            row = conn.execute(
                "SELECT COALESCE(is_tier_pinned, 0) AS pinned FROM facts WHERE id = ? AND story_id = ?",
                (clean_linked_id, story_id),
            ).fetchone()
            if row is None or (replace_existing and not bool(row["pinned"])):
                missing_linked_ids.append(clean_linked_id)
        if missing_linked_ids:
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason=f"Không tìm thấy dữ kiện liên kết trong truyện: {', '.join(missing_linked_ids)}.",
                )
            )
            continue
        missing_lien_quan: list[str] = []
        for ref in item.lien_quan:
            clean_ref = ref.strip()
            if not clean_ref or clean_ref in batch_client_keys:
                continue
            fact_ref = conn.execute(
                "SELECT COALESCE(is_tier_pinned, 0) AS pinned FROM facts "
                "WHERE story_id = ? AND (id = ? OR client_key = ?) LIMIT 1",
                (story_id, clean_ref, clean_ref),
            ).fetchone()
            clue_ref = conn.execute(
                "SELECT COALESCE(origin, '') AS origin FROM clues "
                "WHERE story_id = ? AND (id = ? OR clue_key = ?) LIMIT 1",
                (story_id, clean_ref, clean_ref),
            ).fetchone()
            if fact_ref is None and clue_ref is None:
                missing_lien_quan.append(clean_ref)
            elif replace_existing:
                survives = (
                    (fact_ref is not None and bool(fact_ref["pinned"]))
                    or (clue_ref is not None and str(clue_ref["origin"]) == "manual")
                )
                if not survives:
                    missing_lien_quan.append(clean_ref)
        if missing_lien_quan:
            rejected.append(
                RejectedFactItem(
                    index=idx,
                    subject=item.subject,
                    relation=item.relation,
                    reason=(
                        "lien_quan trỏ tới dữ kiện/manh mối không tồn tại "
                        f"(hoặc sẽ bị thay khi replace): {', '.join(missing_lien_quan)}."
                    ),
                )
            )
            continue
        validated.append((item, para_data, chap_num, para_pos, quote_raw))

    if replace_existing and not validated:
        return FactImportResponse(
            story_id=story_id,
            accepted_count=0,
            skipped_count=0,
            rejected_count=len(rejected),
            deferred_count=deferred_count,
            replaced_count=0,
            removed_compound_entities=0,
            accepted=[],
            rejected=rejected,
        )

    seen_batch_keys: dict[tuple[str, str, str, str, str, str, str], str] = {}
    client_key_to_fact_id: dict[str, str] = {}
    pending_classifications: list[tuple[str, FactImportItem]] = []
    with conn:
        if replace_existing and validated:
            replaced_ids = [
                str(row["id"])
                for row in conn.execute(
                    "SELECT id FROM facts WHERE story_id = ? AND COALESCE(is_tier_pinned, 0) = 0",
                    (story_id,),
                ).fetchall()
            ]
            replaced_count = len(replaced_ids)
            if replaced_ids:
                placeholders = ", ".join("?" for _ in replaced_ids)
                # Xóa manh mối của dữ kiện bị thay cùng transaction; manh mối
                # manual không nguồn được giữ.
                conn.execute(
                    f"DELETE FROM clues WHERE story_id = ? AND source_fact_id IN ({placeholders})",
                    (story_id, *replaced_ids),
                )
            _cleanup_legacy_auto_clues(conn, story_id)
            conn.execute(
                "DELETE FROM facts WHERE story_id = ? AND COALESCE(is_tier_pinned, 0) = 0",
                (story_id,),
            )
            conn.execute(
                """
                DELETE FROM evidences
                WHERE story_id = ?
                  AND id NOT IN (
                    SELECT evidence_id FROM facts WHERE story_id = ?
                    UNION
                    SELECT evidence_id FROM character_locations WHERE evidence_id IS NOT NULL
                    UNION
                    SELECT evidence_id FROM character_knowledge WHERE evidence_id IS NOT NULL
                  )
                """,
                (story_id, story_id),
            )
            ent_rows = conn.execute(
                "SELECT id, primary_name FROM entities WHERE story_id = ? AND kind = 'character'",
                (story_id,),
            ).fetchall()
            for erow in ent_rows:
                if is_compound_character_name(str(erow["primary_name"])):
                    conn.execute("DELETE FROM entities WHERE id = ?", (erow["id"],))
                    removed_compound_entities += 1

        for item, para_data, chap_num, para_pos, quote_raw in validated:
            batch_key = (
                item.subject.strip().lower(),
                item.relation.strip().lower(),
                item.object.strip().lower(),
                str(para_data["chapter_id"]),
                str(para_data["paragraph_id"]),
                quote_raw.lower(),
                (item.tang or "").strip().upper(),
            )
            if batch_key in seen_batch_keys:
                skipped_count += 1
                existing_fact_id = seen_batch_keys[batch_key]
                if item.client_key.strip():
                    client_key_to_fact_id[item.client_key.strip()] = existing_fact_id
                pending_classifications.append((existing_fact_id, item))
                continue

            duplicate = conn.execute(
                """
                SELECT f.id
                FROM facts f
                JOIN evidences e ON e.id = f.evidence_id
                WHERE f.story_id = ?
                  AND f.subject_name = ?
                  AND f.predicate = ?
                  AND f.object_name = ?
                  AND e.chapter_id = ?
                  AND e.paragraph_id = ?
                  AND e.quote_text = ?
                  AND COALESCE(f.tang, '') = ?
                LIMIT 1
                """,
                (
                    story_id,
                    item.subject.strip(),
                    item.relation.strip(),
                    item.object.strip(),
                    para_data["chapter_id"],
                    para_data["paragraph_id"],
                    quote_raw,
                    (item.tang or "").strip().upper(),
                ),
            ).fetchone()
            if duplicate is not None:
                skipped_count += 1
                existing_fact_id = str(duplicate["id"])
                seen_batch_keys[batch_key] = existing_fact_id
                if item.client_key.strip():
                    client_key_to_fact_id[item.client_key.strip()] = existing_fact_id
                # Nạp lại cùng dữ kiện vẫn cập nhật phân cấp/cờ manh mối/link,
                # để dữ liệu đã nạp không phải xóa nạp lại từ đầu.
                pending_classifications.append((existing_fact_id, item))
                continue

            ev_id = str(uuid.uuid4())
            fact_id = str(uuid.uuid4())
            start_chap = item.start_chapter if item.start_chapter is not None else chap_num
            review_status = _effective_review_status(item)
            certainty = (item.xac_thuc or item.certainty or "").strip().lower()
            effective_is_clue, effective_watch = _effective_fact_clue_state(item)
            has_links = bool(
                [value for value in item.linked_fact_ids if value.strip()]
                or [value for value in item.linked_client_keys if value.strip()]
            )
            fact_tier, importance_level = _resolve_fact_classification(
                item.fact_tier,
                item.importance_level,
                is_clue=effective_is_clue,
                has_links=has_links,
            )
            watch_status = (
                "promoted" if has_links and effective_watch == "none" else effective_watch
            )
            evidence_type = _normalize_evidence_type(item.evidence_type)
            conn.execute(
                """
                INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status)
                VALUES (?, ?, ?, ?, ?, 'valid')
                """,
                (ev_id, story_id, para_data["chapter_id"], para_data["paragraph_id"], quote_raw),
            )
            conn.execute(
                """
                INSERT INTO facts (
                    id, story_id, subject_name, predicate, object_name,
                    start_chapter, end_chapter, scene_context, certainty, review_status,
                    fact_tier, importance_level, is_clue, clue_content, clue_thread_id,
                    watch_status, location_name, evidence_type,
                    world_truth, character_knowledge_note, reader_seen_note, reader_seen_chapter,
                    tang, thao_tac, xac_thuc, do_tin, ly_do, truoc, sau, lien_quan,
                    client_key, nguon, nguoi_cung_cap, chu_the, short_title,
                    evidence_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fact_id,
                    story_id,
                    item.subject.strip(),
                    item.relation.strip(),
                    item.object.strip(),
                    start_chap,
                    item.end_chapter,
                    item.scene_context,
                    certainty,
                    review_status,
                    fact_tier,
                    importance_level,
                    1 if effective_is_clue else 0,
                    item.clue_content.strip(),
                    item.clue_thread_id.strip(),
                    watch_status,
                    item.location_name.strip(),
                    evidence_type,
                    item.world_truth.strip(),
                    item.character_knowledge_note.strip(),
                    item.reader_seen_note.strip(),
                    item.reader_seen_chapter,
                    (item.tang or "").strip().upper(),
                    (item.thao_tac or "").strip().lower(),
                    (item.xac_thuc or "").strip().lower(),
                    (item.do_tin or "").strip().lower(),
                    (item.ly_do or "").strip(),
                    (item.truoc or "").strip() or None,
                    (item.sau or "").strip() or None,
                    json.dumps(
                        [ref.strip() for ref in item.lien_quan if ref.strip()],
                        ensure_ascii=False,
                    ),
                    item.client_key.strip(),
                    (item.nguon or "").strip().lower(),
                    (item.nguoi_cung_cap or "").strip() or None,
                    json.dumps(
                        [name.strip() for name in item.chu_the if name.strip()],
                        ensure_ascii=False,
                    ),
                    (item.short_title or "").strip(),
                    ev_id,
                ),
            )
            accepted.append(
                FactItem(
                    id=fact_id,
                    subject=item.subject.strip(),
                    relation=item.relation.strip(),
                    object=item.object.strip(),
                    start_chapter=start_chap,
                    end_chapter=item.end_chapter,
                    scene_context=item.scene_context,
                    certainty=certainty,
                    chapter_id=para_data["chapter_id"],
                    chapter_number=chap_num,
                    paragraph_id=para_data["paragraph_id"],
                    paragraph_position=para_pos,
                    quote_text=quote_raw,
                    evidence_status="valid",
                    review_status=review_status,
                    fact_tier=fact_tier,
                    importance_level=importance_level,
                    is_clue=effective_is_clue,
                    clue_content=item.clue_content.strip(),
                    clue_thread_id=item.clue_thread_id.strip(),
                    watch_status=watch_status,
                    linked_fact_ids=[],
                    location_name=item.location_name.strip(),
                    evidence_type=evidence_type,
                    review_note="",
                    reviewed_at="",
                    world_truth=item.world_truth.strip(),
                    character_knowledge_note=item.character_knowledge_note.strip(),
                    reader_seen_note=item.reader_seen_note.strip(),
                    reader_seen_chapter=item.reader_seen_chapter,
                    has_foreshadowing_gap=_compute_foreshadowing_gap(
                        item.world_truth,
                        item.character_knowledge_note,
                        item.reader_seen_note,
                        start_chap,
                        item.reader_seen_chapter,
                    ),
                    tang=(item.tang or "").strip().upper(),
                    thao_tac=(item.thao_tac or "").strip().lower(),
                    xac_thuc=(item.xac_thuc or "").strip().lower(),
                    do_tin=(item.do_tin or "").strip().lower(),
                    ly_do=(item.ly_do or "").strip(),
                    truoc=(item.truoc or "").strip() or None,
                    sau=(item.sau or "").strip() or None,
                    lien_quan=[ref.strip() for ref in item.lien_quan if ref.strip()],
                    client_key=item.client_key.strip(),
                    nguon=(item.nguon or "").strip().lower(),
                    nguoi_cung_cap=(item.nguoi_cung_cap or "").strip() or None,
                    chu_the=[name.strip() for name in item.chu_the if name.strip()],
                    short_title=derive_short_title(
                        item.short_title,
                        item.subject.strip(),
                        item.relation.strip(),
                    ),
                )
            )
            seen_batch_keys[batch_key] = fact_id
            if item.client_key.strip():
                client_key_to_fact_id[item.client_key.strip()] = fact_id
            pending_classifications.append((fact_id, item))
            subj_clean = item.subject.strip()
            existing_names = {
                r["primary_name"].strip().lower()
                for r in conn.execute(
                    "SELECT primary_name FROM entities WHERE story_id = ? AND kind = 'character'",
                    (story_id,),
                ).fetchall()
            } | {
                r["alias_name"].strip().lower()
                for r in conn.execute(
                    "SELECT alias_name FROM entity_aliases WHERE story_id = ?",
                    (story_id,),
                ).fetchall()
            }
            if subj_clean and not is_compound_character_name(subj_clean) and subj_clean.lower() not in existing_names:
                is_bg = 1 if is_background_character_name(subj_clean) else 0
                conn.execute(
                    "INSERT INTO entities (id, story_id, kind, primary_name, is_background) VALUES (?, ?, 'character', ?, ?)",
                    (f"char-{uuid.uuid4().hex[:8]}", story_id, subj_clean, is_bg),
                )
        accepted_by_id = {fact.id: fact for fact in accepted}
        for fact_id, item in pending_classifications:
            resolved_linked_ids = [value.strip() for value in item.linked_fact_ids if value.strip()]
            resolved_linked_ids.extend(
                client_key_to_fact_id[key.strip()]
                for key in item.linked_client_keys
                if key.strip() in client_key_to_fact_id
            )
            fact_tier, importance_level, watch_status, effective_is_clue = _apply_import_classification(
                conn, story_id, fact_id, item, resolved_linked_ids
            )
            if fact_id in accepted_by_id:
                accepted_fact = accepted_by_id[fact_id]
                accepted_fact.fact_tier = fact_tier
                accepted_fact.importance_level = importance_level
                accepted_fact.is_clue = effective_is_clue
                accepted_fact.clue_content = item.clue_content.strip()
                accepted_fact.clue_thread_id = item.clue_thread_id.strip()
                accepted_fact.watch_status = watch_status
                accepted_fact.location_name = item.location_name.strip()
                accepted_fact.linked_fact_ids = list(
                    dict.fromkeys(
                        [value for value in resolved_linked_ids if value != fact_id]
                    )
                )
        if accepted:
            min_ch = min(f.chapter_number for f in accepted)
            max_ch = max(f.chapter_number for f in accepted)
            chap_range = f"Chương {min_ch}" if min_ch == max_ch else f"Chương {min_ch}–{max_ch}"
            ev_rows = conn.execute(
                f"SELECT evidence_id FROM facts WHERE id IN ({', '.join('?' for _ in accepted)})",
                tuple(f.id for f in accepted),
            ).fetchall()
            conn.execute(
                """
                INSERT INTO import_batches (id, story_id, batch_kind, actor, source_chapter_range, item_count, status, snapshot_json)
                VALUES (?, ?, 'facts', 'tacgia', ?, ?, 'committed', ?)
                """,
                (
                    str(uuid.uuid4()),
                    story_id,
                    chap_range,
                    len(accepted),
                    json.dumps(
                        {
                            "fact_ids": [f.id for f in accepted],
                            "evidence_ids": [str(dict(r)["evidence_id"]) for r in ev_rows],
                        },
                        ensure_ascii=False,
                    ),
                ),
            )

    _sync_explicit_clues_from_facts(conn, story_id)
    return FactImportResponse(
        story_id=story_id,
        accepted_count=len(accepted),
        skipped_count=skipped_count,
        rejected_count=len(rejected),
        deferred_count=deferred_count,
        replaced_count=replaced_count,
        removed_compound_entities=removed_compound_entities,
        accepted=accepted,
        rejected=rejected,
    )


def process_jsonl_fact_import(
    conn: sqlite3.Connection,
    story_id: str,
    content: str,
    *,
    dry_run: bool = True,
    replace_existing: bool = False,
    only_first_5_chapters: bool = False,
) -> JsonlFactImportResponse:
    """Validator + adapter JSONL A/B/C/D, dry-run mặc định.

    Dry-run trả lỗi/cảnh báo/trường bị mất và bản ``FactImportRequest`` đã
    chuyển đổi mà không ghi DB. Chỉ khi không còn lỗi và ``dry_run=False``
    mới gọi ``import_facts``.
    """
    paragraphs = [
        {
            "chapter_number": int(row["chapter_number"]),
            "paragraph_position": int(row["paragraph_position"]),
            "content": str(row["content"]),
        }
        for row in conn.execute(
            """
            SELECT c.number AS chapter_number, p.position AS paragraph_position, p.content
            FROM paragraphs p JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ?
            ORDER BY c.number ASC, p.position ASC
            """,
            (story_id, story_id),
        ).fetchall()
    ]
    known_fact_ids: dict[str, str] = {}
    for row in conn.execute(
        "SELECT id, COALESCE(client_key, '') AS client_key FROM facts WHERE story_id = ?",
        (story_id,),
    ).fetchall():
        known_fact_ids[str(row["id"])] = str(row["id"])
        if str(row["client_key"]).strip():
            known_fact_ids.setdefault(str(row["client_key"]).strip(), str(row["id"]))
    known_ids: set[str] = set(known_fact_ids)
    for row in conn.execute(
        "SELECT id, COALESCE(clue_key, '') AS clue_key FROM clues WHERE story_id = ?",
        (story_id,),
    ).fetchall():
        known_ids.add(str(row["id"]))
        if str(row["clue_key"]).strip():
            known_ids.add(str(row["clue_key"]).strip())

    adapted = adapt_jsonl_to_fact_import(
        content,
        known_ids=known_ids,
        known_fact_ids=known_fact_ids,
        paragraphs=paragraphs,
        replace_existing=replace_existing,
        only_first_5_chapters=only_first_5_chapters,
    )
    errors = [JsonlIssueItem(**issue.to_dict()) for issue in adapted.errors]
    warnings = [JsonlIssueItem(**issue.to_dict()) for issue in adapted.warnings]
    if replace_existing and adapted.request is not None:
        batch_keys = {fact.client_key for fact in adapted.request.facts if fact.client_key}
        for fact in adapted.request.facts:
            external_refs = [ref for ref in fact.lien_quan if ref not in batch_keys]
            if external_refs:
                warnings.append(
                    JsonlIssueItem(
                        line=0,
                        client_key=fact.client_key,
                        field="lien_quan",
                        severity="warning",
                        message=(
                            "Replace sẽ thay dữ kiện cũ; lien_quan trỏ ra ngoài file "
                            f"({', '.join(external_refs)}) chỉ còn đúng nếu đích là dữ kiện "
                            "đã ghim hoặc manh mối manual."
                        ),
                    )
                )
    response = JsonlFactImportResponse(
        story_id=story_id,
        ok=adapted.ok,
        dry_run=dry_run,
        fact_count=len(adapted.request.facts) if adapted.request else 0,
        errors=errors,
        warnings=warnings,
        lost_fields=adapted.lost_fields,
        request=adapted.request,
        import_result=None,
    )
    if dry_run or not adapted.ok or adapted.request is None:
        return response
    response.import_result = import_facts(
        conn,
        story_id,
        adapted.request.facts,
        only_first_5_chapters=only_first_5_chapters,
        replace_existing=replace_existing,
    )
    response.ok = response.import_result.rejected_count == 0
    return response


def list_review_queue(
    conn: sqlite3.Connection,
    story_id: str,
    status: str | None = None,
) -> list[FactItem]:
    # Dọn pending thiếu bằng chứng, nhưng giữ bằng chứng cần kiểm tra sau nhập lại.
    with conn:
        _prune_pending_without_evidence(conn, story_id)
    base_sql = _FACT_BASE_SELECT + " WHERE f.story_id = ? AND c.story_id = ? "
    if status in ("pending", "approved", "rejected"):
        rows = conn.execute(
            base_sql + " AND f.review_status = ? ORDER BY f.start_chapter ASC, COALESCE(p.position, 0) ASC",
            (story_id, story_id, status),
        ).fetchall()
    else:
        rows = conn.execute(
            base_sql
            + " AND (f.review_status = 'pending' OR f.certainty != 'confirmed') "
            "ORDER BY CASE WHEN f.review_status = 'pending' THEN 0 ELSE 1 END, f.start_chapter ASC",
            (story_id, story_id),
        ).fetchall()
    return [_row_to_fact(row) for row in rows]


def review_fact(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    decision: str,
    note: str,
) -> FactItem | None:
    existing = conn.execute(
        "SELECT f.id, e.status AS evidence_status FROM facts f "
        "LEFT JOIN evidences e ON e.id = f.evidence_id "
        "WHERE f.id = ? AND f.story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if existing is None:
        return None
    if decision == "approved" and existing["evidence_status"] != "valid":
        raise ValueError("Chưa thể duyệt: câu gốc cần được kiểm tra lại.")

    with conn:
        conn.execute(
            """
            UPDATE facts
            SET review_status = ?, review_note = ?, reviewed_at = datetime('now')
            WHERE id = ? AND story_id = ?
            """,
            (decision, note.strip(), fact_id, story_id),
        )
    _sync_explicit_clues_from_facts(conn, story_id)
    return _fetch_fact_by_id(conn, story_id, fact_id)


def update_fact_knowledge_layers(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    *,
    world_truth: str,
    character_knowledge_note: str,
    reader_seen_note: str,
    reader_seen_chapter: int | None,
) -> FactItem | None:
    existing = conn.execute(
        "SELECT id FROM facts WHERE id = ? AND story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if existing is None:
        return None
    with conn:
        conn.execute(
            """
            UPDATE facts
            SET world_truth = ?,
                character_knowledge_note = ?,
                reader_seen_note = ?,
                reader_seen_chapter = ?
            WHERE id = ? AND story_id = ?
            """,
            (
                world_truth.strip(),
                character_knowledge_note.strip(),
                reader_seen_note.strip(),
                reader_seen_chapter,
                fact_id,
                story_id,
            ),
        )
    return _fetch_fact_by_id(conn, story_id, fact_id)


def update_fact_inline(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    *,
    subject: str,
    relation: str,
    object_name: str,
    certainty: str,
    tang: str | None = None,
    clue_content: str | None = None,
    short_title: str | None = None,
) -> FactItem | None:
    existing = conn.execute(
        "SELECT id FROM facts WHERE id = ? AND story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if existing is None:
        return None
    subj_clean = subject.strip()
    rel_clean = relation.strip()
    if not subj_clean or not rel_clean:
        raise ValueError("Chủ thể và quan hệ không được để trống.")
    cert_clean = certainty.strip() if certainty.strip() in {"confirmed", "inferred", "uncertain"} else "confirmed"
    updates = ["subject_name = ?", "predicate = ?", "object_name = ?", "certainty = ?"]
    params: list[Any] = [subj_clean, rel_clean, object_name.strip(), cert_clean]
    if tang is not None:
        clean_tang = tang.strip().upper()
        if clean_tang not in {"", "A", "B", "C", "D"}:
            raise ValueError("Tầng dữ kiện phải là A, B, C, D hoặc để trống.")
        updates.append("tang = ?")
        params.append(clean_tang)
    if clue_content is not None:
        updates.append("clue_content = ?")
        params.append(clue_content.strip())
    if short_title is not None:
        updates.append("short_title = ?")
        params.append(short_title.strip())
    params.extend([fact_id, story_id])
    with conn:
        conn.execute(
            f"UPDATE facts SET {', '.join(updates)} WHERE id = ? AND story_id = ?",
            tuple(params),
        )
    if tang is not None or clue_content is not None:
        _sync_explicit_clues_from_facts(conn, story_id)
    return _fetch_fact_by_id(conn, story_id, fact_id)


def update_fact_tier(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    fact_tier: str,
    pin: bool = True,
) -> FactItem | None:
    existing = conn.execute(
        "SELECT id FROM facts WHERE id = ? AND story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if existing is None:
        return None
    req = fact_tier.strip().lower()
    normalized = TIER_ALIASES.get(req)
    if normalized not in {"core", "milestone", "detail"}:
        raise ValueError("Mức dữ kiện phải là core (cốt lõi), milestone (mốc) hoặc detail (chi tiết chương).")
    importance = "normal" if normalized == "detail" else "important"
    with conn:
        conn.execute(
            """
            UPDATE facts SET fact_tier = ?, importance_level = ?, is_tier_pinned = ?
            WHERE id = ? AND story_id = ?
            """,
            (normalized, importance, 1 if pin else 0, fact_id, story_id),
        )
    return _fetch_fact_by_id(conn, story_id, fact_id)


def update_fact_classification(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    *,
    fact_tier: str | None = None,
    importance_level: str | None = None,
    is_clue: bool | None = None,
    clue_content: str | None = None,
    clue_thread_id: str | None = None,
    watch_status: str | None = None,
    linked_fact_ids: list[str] | None = None,
    link_reason: str = "",
    location_name: str | None = None,
    pin: bool = True,
) -> FactItem | None:
    existing = conn.execute(
        """
        SELECT fact_tier, importance_level, is_clue, clue_content, clue_thread_id,
               watch_status, location_name, COALESCE(tang, '') AS tang,
               COALESCE(do_tin, '') AS do_tin
        FROM facts WHERE id = ? AND story_id = ?
        """,
        (fact_id, story_id),
    ).fetchone()
    if existing is None:
        return None
    current = dict(existing)
    next_clue_content = (
        clue_content.strip()
        if clue_content is not None
        else str(current.get("clue_content") or "")
    )
    requested_is_clue = bool(current.get("is_clue")) if is_clue is None else bool(is_clue)
    # A/B không thành manh mối qua đường sửa phân cấp; C/D vẫn cần câu hỏi.
    next_is_clue = fact_generates_clue(
        str(current.get("tang") or ""),
        str(current.get("do_tin") or ""),
        next_clue_content,
        is_clue=requested_is_clue,
    )
    next_linked_ids = linked_fact_ids or []
    next_tier, next_importance = _resolve_fact_classification(
        fact_tier if fact_tier is not None else str(current.get("fact_tier") or "core"),
        importance_level
        if importance_level is not None
        else str(current.get("importance_level") or "auto"),
        is_clue=next_is_clue,
        has_links=bool(next_linked_ids),
    )
    next_watch = _normalize_watch_status(
        watch_status if watch_status is not None else str(current.get("watch_status") or "none")
    )
    if str(current.get("tang") or "").upper() == "D" and str(current.get("do_tin") or "").lower() == "thap":
        next_watch = "watching"
    elif next_linked_ids and next_watch == "none":
        next_watch = "promoted"
    next_thread_id = (
        clue_thread_id.strip()
        if clue_thread_id is not None
        else str(current.get("clue_thread_id") or "")
    )
    if next_thread_id:
        thread = conn.execute(
            "SELECT 1 FROM story_threads WHERE id = ? AND story_id = ?",
            (next_thread_id, story_id),
        ).fetchone()
        if thread is None:
            raise ValueError("Không tìm thấy tuyến truyện được chọn trong truyện này.")
    with conn:
        conn.execute(
            """
            UPDATE facts
            SET fact_tier = ?, importance_level = ?, is_clue = ?, clue_content = ?,
                clue_thread_id = ?, watch_status = ?, location_name = ?, is_tier_pinned = ?
            WHERE id = ? AND story_id = ?
            """,
            (
                next_tier,
                next_importance,
                1 if next_is_clue else 0,
                next_clue_content,
                next_thread_id,
                next_watch,
                location_name.strip()
                if location_name is not None
                else str(current.get("location_name") or ""),
                1 if pin else 0,
                fact_id,
                story_id,
            ),
        )
        if next_linked_ids:
            _link_facts(conn, story_id, fact_id, next_linked_ids, link_reason)
    _sync_explicit_clues_from_facts(conn, story_id)
    return _fetch_fact_by_id(conn, story_id, fact_id)


def upsert_secret_character_state(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    character_name: str,
    knowledge_state: str,
    since_chapter: int | None = None,
    note: str = "",
    quote_text: str = "",
) -> CharacterSecretStateItem | None:
    clean_char = character_name.strip()
    clean_state = knowledge_state.strip().lower()
    if not clean_char:
        raise ValueError("Tên nhân vật không được để trống.")
    if clean_state not in VALID_SECRET_KNOWLEDGE_STATES:
        raise ValueError("Mức biết phải là known, unknown, suspected, false_belief hoặc unknown_unspecified.")

    fact_row = conn.execute(
        "SELECT id FROM facts WHERE id = ? AND story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if fact_row is None:
        return None

    clean_quote = quote_text.strip()
    if clean_quote:
        norm_q = normalize_for_match(clean_quote)
        para_rows = conn.execute(
            "SELECT content FROM paragraphs WHERE story_id = ?",
            (story_id,),
        ).fetchall()
        if not any(norm_q in normalize_for_match(str(r["content"])) for r in para_rows):
            raise ValueError("Câu trích dẫn chứng không tồn tại trong văn bản truyện.")

    with conn:
        conn.execute(
            """
            INSERT INTO secret_knowledge_states (
                id, story_id, fact_id, character_name, knowledge_state, since_chapter, note, quote_text, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(story_id, fact_id, character_name) DO UPDATE SET
                knowledge_state = excluded.knowledge_state,
                since_chapter = excluded.since_chapter,
                note = excluded.note,
                quote_text = excluded.quote_text,
                updated_at = datetime('now')
            """,
            (
                f"sks-{uuid.uuid4().hex[:10]}",
                story_id,
                fact_id,
                clean_char,
                clean_state,
                since_chapter,
                note.strip(),
                clean_quote,
            ),
        )
    return CharacterSecretStateItem(
        character_name=clean_char,
        knowledge_state=clean_state,
        since_chapter=since_chapter,
        note=note.strip(),
        quote_text=clean_quote,
    )


def list_foreshadowing_gaps(conn: sqlite3.Connection, story_id: str) -> list[FactItem]:
    rows = conn.execute(
        """
        SELECT
            f.id, f.subject_name, f.predicate, f.object_name,
            f.start_chapter, f.end_chapter, f.scene_context, f.certainty,
            f.review_status, f.fact_tier, COALESCE(f.is_tier_pinned, 0) AS is_tier_pinned,
            COALESCE(f.importance_level, 'important') AS importance_level,
            COALESCE(f.is_clue, 0) AS is_clue,
            COALESCE(f.clue_content, '') AS clue_content,
            COALESCE(f.clue_thread_id, '') AS clue_thread_id,
            COALESCE(f.watch_status, 'none') AS watch_status,
            COALESCE(f.location_name, '') AS location_name,
            (
                SELECT GROUP_CONCAT(linked_id)
                FROM (
                    SELECT CASE WHEN fl.fact_id = f.id THEN fl.linked_fact_id ELSE fl.fact_id END AS linked_id
                    FROM fact_links fl
                    WHERE fl.story_id = f.story_id AND (fl.fact_id = f.id OR fl.linked_fact_id = f.id)
                )
            ) AS linked_fact_ids_csv,
            COALESCE(f.tang, '') AS tang, COALESCE(f.thao_tac, '') AS thao_tac,
            COALESCE(f.xac_thuc, '') AS xac_thuc, COALESCE(f.do_tin, '') AS do_tin,
            COALESCE(f.ly_do, '') AS ly_do, f.truoc, f.sau,
            COALESCE(f.lien_quan, '[]') AS lien_quan,
            COALESCE(f.client_key, '') AS client_key, COALESCE(f.nguon, '') AS nguon,
            f.nguoi_cung_cap, COALESCE(f.chu_the, '[]') AS chu_the,
            COALESCE(f.short_title, '') AS short_title,
            f.evidence_type, f.review_note, f.reviewed_at,
            f.world_truth, f.character_knowledge_note, f.reader_seen_note, f.reader_seen_chapter,
            e.chapter_id, c.number AS chapter_number, e.paragraph_id,
            p.position AS paragraph_position, e.quote_text, e.status AS evidence_status
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND c.story_id = ? AND f.review_status = 'approved'
        ORDER BY f.start_chapter ASC, COALESCE(p.position, 0) ASC
        """,
        (story_id, story_id),
    ).fetchall()
    state_rows = conn.execute(
        """
        SELECT fact_id, character_name, knowledge_state, since_chapter, note, quote_text
        FROM secret_knowledge_states
        WHERE story_id = ?
        ORDER BY character_name ASC
        """,
        (story_id,),
    ).fetchall()
    states_by_fact: dict[str, list[CharacterSecretStateItem]] = defaultdict(list)
    for sr in state_rows:
        sd = dict(sr)
        states_by_fact[str(sd["fact_id"])].append(
            CharacterSecretStateItem(
                character_name=str(sd["character_name"]),
                knowledge_state=str(sd["knowledge_state"]),
                since_chapter=sd["since_chapter"],
                note=str(sd["note"] or ""),
                quote_text=str(sd["quote_text"] or ""),
            )
        )

    items: list[FactItem] = []
    for r in rows:
        item = _row_to_fact(r)
        if not item.has_foreshadowing_gap:
            continue
        char_states = list(states_by_fact.get(item.id, []))
        if not any(cs.character_name.lower() == item.subject.strip().lower() for cs in char_states):
            char_states.insert(
                0,
                CharacterSecretStateItem(
                    character_name=item.subject,
                    knowledge_state=_infer_knowledge_state(item.character_knowledge_note),
                    since_chapter=item.start_chapter if _infer_knowledge_state(item.character_knowledge_note) == "known" else None,
                    note=item.character_knowledge_note or "Chưa ghi",
                    quote_text=item.quote_text,
                ),
            )
        item.character_states = char_states
        items.append(item)
    return items


def merge_character_alias(
    conn: sqlite3.Connection,
    story_id: str,
    alias_name: str,
    target_character_id: str,
) -> dict[str, Any] | None:
    target = conn.execute(
        "SELECT id, primary_name FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (target_character_id, story_id),
    ).fetchone()
    if target is None:
        return None
    clean_alias = alias_name.strip()
    if not clean_alias:
        raise ValueError("Tên biệt danh cần gộp không được để trống.")

    with conn:
        dup_row = conn.execute(
            "SELECT id FROM entities WHERE story_id = ? AND kind = 'character' AND lower(trim(primary_name)) = lower(?) AND id != ?",
            (story_id, clean_alias, target_character_id),
        ).fetchone()
        if dup_row is not None:
            dup_id = str(dict(dup_row)["id"])
            conn.execute(
                "UPDATE entity_aliases SET entity_id = ? WHERE entity_id = ? AND story_id = ?",
                (target_character_id, dup_id, story_id),
            )
            conn.execute(
                "UPDATE character_knowledge SET character_id = ? WHERE character_id = ? AND story_id = ?",
                (target_character_id, dup_id, story_id),
            )
            conn.execute(
                "UPDATE character_locations SET character_id = ? WHERE character_id = ? AND story_id = ?",
                (target_character_id, dup_id, story_id),
            )
            conn.execute("DELETE FROM entities WHERE id = ? AND story_id = ?", (dup_id, story_id))

        exists_alias = conn.execute(
            "SELECT 1 FROM entity_aliases WHERE entity_id = ? AND story_id = ? AND lower(trim(alias_name)) = lower(?)",
            (target_character_id, story_id, clean_alias),
        ).fetchone()
        if exists_alias is None and clean_alias.lower() != str(dict(target)["primary_name"]).strip().lower():
            conn.execute(
                "INSERT INTO entity_aliases (id, story_id, entity_id, alias_name) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), story_id, target_character_id, clean_alias),
            )

    return {
        "target_character_id": target_character_id,
        "target_name": str(dict(target)["primary_name"]),
        "merged_alias": clean_alias,
    }


def _row_to_knowledge(row: sqlite3.Row) -> KnowledgeItem:
    data: dict[str, Any] = dict(row)
    return KnowledgeItem(
        id=data["id"],
        story_id=data["story_id"],
        character_id=data["character_id"],
        knowledge_content=data["knowledge_content"],
        known_from_chapter=int(data["known_from_chapter"]),
        chapter_id=data["chapter_id"],
        paragraph_id=data["paragraph_id"],
        paragraph_position=data["paragraph_position"],
        quote_text=data["quote_text"],
        evidence_status=data["evidence_status"],
    )


def list_character_knowledge(
    conn: sqlite3.Connection,
    story_id: str,
    character_id: str,
    at_chapter: int | None = None,
) -> list[KnowledgeItem]:
    chapter_clause = " AND k.known_from_chapter <= ?" if at_chapter is not None else ""
    params: list[Any] = [story_id, character_id]
    if at_chapter is not None:
        params.append(at_chapter)
    rows = conn.execute(
        f"""
        SELECT
            k.id,
            k.story_id,
            k.character_id,
            k.knowledge_content,
            k.known_from_chapter,
            e.chapter_id,
            e.paragraph_id,
            p.position AS paragraph_position,
            e.quote_text,
            e.status AS evidence_status
        FROM character_knowledge k
        JOIN evidences e ON e.id = k.evidence_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE k.story_id = ? AND k.character_id = ?{chapter_clause}
        ORDER BY k.known_from_chapter ASC, COALESCE(p.position, 0) ASC, k.created_at ASC
        """,
        tuple(params),
    ).fetchall()
    return [_row_to_knowledge(row) for row in rows]


def add_character_knowledge(
    conn: sqlite3.Connection,
    story_id: str,
    character_id: str,
    knowledge_content: str,
    chapter_id: str,
    paragraph_id: str,
    quote_text: str,
) -> KnowledgeItem | None:
    clean_knowledge = knowledge_content.strip()
    if not clean_knowledge:
        raise ValueError("Nội dung điều nhân vật biết không được để trống.")

    char_row = conn.execute(
        "SELECT id FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (character_id, story_id),
    ).fetchone()
    if char_row is None:
        return None

    para_row = conn.execute(
        """
        SELECT c.number AS chapter_number, p.position AS paragraph_position, p.content AS content
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.id = ? AND p.chapter_id = ? AND p.story_id = ? AND c.story_id = ?
        """,
        (paragraph_id, chapter_id, story_id, story_id),
    ).fetchone()
    if para_row is None:
        return None

    para_data: dict[str, Any] = dict(para_row)
    clean_quote = quote_text.strip()
    if not clean_quote or normalize_for_match(clean_quote) not in normalize_for_match(
        para_data["content"]
    ):
        raise ValueError("Câu gốc làm bằng chứng không tồn tại trong đoạn văn đã chọn.")

    ev_id = str(uuid.uuid4())
    k_id = str(uuid.uuid4())
    known_chap = int(para_data["chapter_number"])

    with conn:
        conn.execute(
            """
            INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status)
            VALUES (?, ?, ?, ?, ?, 'valid')
            """,
            (ev_id, story_id, chapter_id, paragraph_id, clean_quote),
        )
        conn.execute(
            """
            INSERT INTO character_knowledge (
                id, story_id, character_id, knowledge_content, known_from_chapter, evidence_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (k_id, story_id, character_id, clean_knowledge, known_chap, ev_id),
        )

    return KnowledgeItem(
        id=k_id,
        story_id=story_id,
        character_id=character_id,
        knowledge_content=clean_knowledge,
        known_from_chapter=known_chap,
        chapter_id=chapter_id,
        paragraph_id=paragraph_id,
        paragraph_position=int(para_data["paragraph_position"]),
        quote_text=clean_quote,
        evidence_status="valid",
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
                    names_hint = ", ".join(name for _, _, name in entities)
                    sample_para = (
                        f"Đoạn mở đầu của {chap_title}. "
                        f"{names_hint} cùng nhắc tới mảnh ngọc vỡ trong đêm mưa."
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
                    "INSERT OR IGNORE INTO clues (id, story_id, content, status, origin, clue_key) "
                    "VALUES (?, ?, ?, ?, 'manual', ?)",
                    (clue_id, story_id, content, status, f"manual:{clue_id}"),
                )

    from .timeline import seed_demo_timeline

    seed_demo_timeline(conn)
    return list_stories(conn)


def list_import_batches(conn: sqlite3.Connection, story_id: str) -> list[ImportBatchItem]:
    rows = conn.execute(
        """
        SELECT id, story_id, batch_kind, actor, source_chapter_range, item_count, status, created_at, rolled_back_at
        FROM import_batches
        WHERE story_id = ?
        ORDER BY created_at DESC, rowid DESC
        LIMIT 30
        """,
        (story_id,),
    ).fetchall()
    return [ImportBatchItem(**dict(r)) for r in rows]


def rollback_import_batch(
    conn: sqlite3.Connection,
    story_id: str,
    batch_id: str,
) -> ImportBatchRollbackResponse | None:
    row = conn.execute(
        "SELECT id, batch_kind, status, snapshot_json FROM import_batches WHERE id = ? AND story_id = ?",
        (batch_id, story_id),
    ).fetchone()
    if row is None:
        return None
    bdata = dict(row)
    if bdata["status"] == "rolled_back":
        raise ValueError("Lô nhập này đã được quay lui trước đó.")

    snap = json.loads(str(bdata["snapshot_json"] or "{}"))
    reverted = 0
    with conn:
        if bdata["batch_kind"] == "chapters":
            created_ids = [str(cid) for cid in snap.get("created_chapter_ids", [])]
            for cid in created_ids:
                conn.execute(
                    "DELETE FROM paragraphs_fts WHERE paragraph_id IN (SELECT id FROM paragraphs WHERE chapter_id = ?)",
                    (cid,),
                )
                conn.execute("DELETE FROM chapters WHERE id = ? AND story_id = ?", (cid, story_id))
                reverted += 1
            for prev in snap.get("previous_chapters", []):
                cid = str(prev["id"])
                conn.execute(
                    "UPDATE chapters SET title = ?, raw_text = ?, content_hash = ?, status = ? WHERE id = ? AND story_id = ?",
                    (prev["title"], prev["raw_text"], prev["content_hash"], prev["status"], cid, story_id),
                )
                _process_single_chapter(conn, cid, split_paragraphs(str(prev["raw_text"])))
                reverted += 1
        elif bdata["batch_kind"] == "facts":
            fact_ids = [str(fid) for fid in snap.get("fact_ids", [])]
            ev_ids = [str(eid) for eid in snap.get("evidence_ids", [])]
            for fid in fact_ids:
                conn.execute("DELETE FROM facts WHERE id = ? AND story_id = ?", (fid, story_id))
                reverted += 1
            for eid in ev_ids:
                conn.execute("DELETE FROM evidences WHERE id = ? AND story_id = ?", (eid, story_id))

        conn.execute(
            "UPDATE import_batches SET status = 'rolled_back', rolled_back_at = datetime('now') WHERE id = ? AND story_id = ?",
            (batch_id, story_id),
        )
    return ImportBatchRollbackResponse(batch_id=batch_id, status="rolled_back", reverted_count=reverted)
