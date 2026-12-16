"""Nghiệp vụ Đợt P1-A: Lưới tuyến truyện, Manh mối có hạn, Bảng sức khỏe, Thẻ tóm tắt & Ghi chú nhanh."""

from __future__ import annotations

import sqlite3
import uuid
from typing import Any

from app.repositories import _row_to_clue, list_chapters, list_characters, list_clues, story_exists
from app.schemas import (
    AbsentCharacterItem,
    ChapterSummaryCardResponse,
    ClueItem,
    ColdThreadItem,
    PlotGridResponse,
    QuickNoteItem,
    StoryHealthDashboardResponse,
    StoryThreadItem,
    StoryThreadReportsResponse,
    ThreadBriefReportItem,
    ThreadEntryItem,
)

COLD_THREAD_GAP = 2
ABSENT_CHAR_GAP = 2


def update_clue_due_chapter(
    conn: sqlite3.Connection,
    story_id: str,
    clue_id: str,
    *,
    due_chapter: int | None,
    postpone_reason: str,
) -> ClueItem | None:
    row = conn.execute(
        "SELECT id FROM clues WHERE id = ? AND story_id = ?",
        (clue_id, story_id),
    ).fetchone()
    if row is None:
        return None
    with conn:
        conn.execute(
            "UPDATE clues SET due_chapter = ?, postpone_reason = ? WHERE id = ? AND story_id = ?",
            (due_chapter, postpone_reason.strip(), clue_id, story_id),
        )
    updated = conn.execute("SELECT * FROM clues WHERE id = ? AND story_id = ?", (clue_id, story_id)).fetchone()
    assert updated is not None
    return _row_to_clue(updated)


def create_story_thread(conn: sqlite3.Connection, story_id: str, name: str, color: str = "#2563eb") -> StoryThreadItem:
    if not story_exists(conn, story_id):
        raise ValueError("Không tìm thấy truyện được chọn.")
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Tên tuyến truyện không được để trống.")
    tid = str(uuid.uuid4())
    with conn:
        conn.execute(
            "INSERT INTO story_threads (id, story_id, name, color) VALUES (?, ?, ?, ?)",
            (tid, story_id, clean_name, color.strip() or "#2563eb"),
        )
    return StoryThreadItem(id=tid, name=clean_name, color=color.strip() or "#2563eb", is_cold=False, cold_gap=0, entries=[])


def add_thread_entry(
    conn: sqlite3.Connection,
    story_id: str,
    thread_id: str,
    *,
    chapter_number: int,
    summary: str,
    fact_id: str | None = None,
) -> ThreadEntryItem:
    thread = conn.execute(
        "SELECT id FROM story_threads WHERE id = ? AND story_id = ?",
        (thread_id, story_id),
    ).fetchone()
    if thread is None:
        raise LookupError("Không tìm thấy tuyến truyện trong truyện đang chọn.")
    clean_sum = summary.strip()
    if not clean_sum:
        raise ValueError("Tóm tắt diễn biến tuyến truyện không được để trống.")
    eid = str(uuid.uuid4())
    with conn:
        conn.execute(
            "INSERT INTO thread_entries (id, story_id, thread_id, chapter_number, summary, fact_id) VALUES (?, ?, ?, ?, ?, ?)",
            (eid, story_id, thread_id, chapter_number, clean_sum, fact_id),
        )
    return ThreadEntryItem(
        id=eid,
        thread_id=thread_id,
        chapter_number=chapter_number,
        summary=clean_sum,
        fact_id=fact_id,
    )


def get_plot_grid(conn: sqlite3.Connection, story_id: str) -> PlotGridResponse:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    chapters = list_chapters(conn, story_id)
    latest_chap = max((c.number for c in chapters), default=0)

    thread_rows = conn.execute(
        "SELECT id, name, color FROM story_threads WHERE story_id = ? ORDER BY created_at ASC",
        (story_id,),
    ).fetchall()
    entry_rows = conn.execute(
        "SELECT id, thread_id, chapter_number, summary, fact_id FROM thread_entries WHERE story_id = ? ORDER BY chapter_number ASC, created_at ASC",
        (story_id,),
    ).fetchall()

    entries_by_thread: dict[str, list[ThreadEntryItem]] = {}
    for r in entry_rows:
        ed: dict[str, Any] = dict(r)
        item = ThreadEntryItem(
            id=str(ed["id"]),
            thread_id=str(ed["thread_id"]),
            chapter_number=int(ed["chapter_number"]),
            summary=str(ed["summary"]),
            fact_id=ed.get("fact_id"),
        )
        entries_by_thread.setdefault(item.thread_id, []).append(item)

    threads_out: list[StoryThreadItem] = []
    for r in thread_rows:
        td: dict[str, Any] = dict(r)
        tid = str(td["id"])
        ents = entries_by_thread.get(tid, [])
        last_ch = max((e.chapter_number for e in ents), default=0)
        gap = max(0, latest_chap - last_ch) if latest_chap > 0 else 0
        is_cold = latest_chap > 0 and (len(ents) == 0 or gap >= COLD_THREAD_GAP)
        threads_out.append(
            StoryThreadItem(
                id=tid,
                name=str(td["name"]),
                color=str(td["color"]),
                is_cold=is_cold,
                cold_gap=gap,
                entries=ents,
            )
        )
    return PlotGridResponse(story_id=story_id, chapters=chapters, threads=threads_out)


def get_chapter_summary_card(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_id: str,
) -> ChapterSummaryCardResponse | None:
    chap = conn.execute(
        "SELECT id, number, title FROM chapters WHERE id = ? AND story_id = ?",
        (chapter_id, story_id),
    ).fetchone()
    if chap is None:
        return None
    cdata = dict(chap)
    chap_num = int(cdata["number"])
    fact_rows = conn.execute(
        """
        SELECT f.subject_name, f.predicate, f.object_name
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        WHERE f.story_id = ? AND f.review_status = 'approved'
          AND (e.chapter_id = ? OR f.start_chapter = ?)
        ORDER BY f.created_at ASC
        LIMIT 3
        """,
        (story_id, chapter_id, chap_num),
    ).fetchall()
    lines = [
        f"{dict(r)['subject_name']} {dict(r)['predicate']} {dict(r)['object_name']}.".strip()
        for r in fact_rows
    ]
    return ChapterSummaryCardResponse(
        chapter_id=str(cdata["id"]),
        chapter_number=chap_num,
        title=str(cdata["title"]),
        summary_lines=lines,
    )


def list_quick_notes(conn: sqlite3.Connection, story_id: str) -> list[QuickNoteItem]:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    rows = conn.execute(
        """
        SELECT q.id, q.story_id, q.chapter_id, q.paragraph_id, c.number AS chapter_number, q.content, q.created_at
        FROM quick_notes q
        LEFT JOIN chapters c ON c.id = q.chapter_id
        WHERE q.story_id = ?
        ORDER BY q.created_at DESC, q.rowid DESC
        """,
        (story_id,),
    ).fetchall()
    return [QuickNoteItem(**dict(r)) for r in rows]


def create_quick_note(
    conn: sqlite3.Connection,
    story_id: str,
    *,
    content: str,
    chapter_id: str | None = None,
    paragraph_id: str | None = None,
) -> QuickNoteItem:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    clean = content.strip()
    if not clean:
        raise ValueError("Nội dung ghi chú không được để trống.")
    nid = str(uuid.uuid4())
    with conn:
        conn.execute(
            "INSERT INTO quick_notes (id, story_id, chapter_id, paragraph_id, content) VALUES (?, ?, ?, ?, ?)",
            (nid, story_id, chapter_id, paragraph_id, clean),
        )
    row = conn.execute(
        """
        SELECT q.id, q.story_id, q.chapter_id, q.paragraph_id, c.number AS chapter_number, q.content, q.created_at
        FROM quick_notes q
        LEFT JOIN chapters c ON c.id = q.chapter_id
        WHERE q.id = ?
        """,
        (nid,),
    ).fetchone()
    assert row is not None
    return QuickNoteItem(**dict(row))


def delete_quick_note(conn: sqlite3.Connection, story_id: str, note_id: str) -> bool:
    with conn:
        cur = conn.execute("DELETE FROM quick_notes WHERE id = ? AND story_id = ?", (note_id, story_id))
    return cur.rowcount > 0


def get_story_health_dashboard(conn: sqlite3.Connection, story_id: str) -> StoryHealthDashboardResponse:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    chapters = list_chapters(conn, story_id)
    latest_chap = max((c.number for c in chapters), default=0)

    # 1. Manh mối tới/quá hạn
    clues = list_clues(conn, story_id, status="pending")
    overdue_clues = [
        c for c in clues if c.due_chapter is not None and latest_chap >= c.due_chapter
    ]

    # 2. Nhân vật chính lâu không xuất hiện
    chars = list_characters(conn, story_id)
    absent_chars: list[AbsentCharacterItem] = []
    for ch in chars[:5]:
        if ch.total_mentions == 0:
            continue
        last_ch = ch.last_chapter
        gap = latest_chap - last_ch if last_ch is not None else latest_chap
        if latest_chap > 0 and gap >= ABSENT_CHAR_GAP:
            absent_chars.append(
                AbsentCharacterItem(
                    character_id=ch.id,
                    primary_name=ch.primary_name,
                    last_chapter=last_ch,
                    gap_chapters=gap,
                )
            )

    # 3. Tuyến nguội
    grid = get_plot_grid(conn, story_id)
    cold_threads = [
        ColdThreadItem(
            thread_id=t.id,
            name=t.name,
            last_chapter=max((e.chapter_number for e in t.entries), default=None),
            gap_chapters=t.cold_gap,
        )
        for t in grid.threads
        if t.is_cold
    ]

    # 4. Dữ kiện chờ duyệt & mâu thuẫn đang mở
    pending_row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM facts WHERE story_id = ? AND review_status = 'pending' AND COALESCE(fact_tier, 'core') != 'detail'",
        (story_id,),
    ).fetchone()
    open_contr_row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM contradiction_alerts WHERE story_id = ? AND status = 'open'",
        (story_id,),
    ).fetchone()

    return StoryHealthDashboardResponse(
        story_id=story_id,
        latest_chapter=latest_chap,
        overdue_clues=overdue_clues,
        absent_main_characters=absent_chars,
        cold_threads=cold_threads,
        pending_review_count=int(dict(pending_row)["cnt"]) if pending_row else 0,
        open_contradictions_count=int(dict(open_contr_row)["cnt"]) if open_contr_row else 0,
    )


def get_thread_brief_reports(conn: sqlite3.Connection, story_id: str) -> StoryThreadReportsResponse:
    """Sinh báo cáo ngắn theo tuyến truyện, hồi, phe phái và địa điểm từ dữ kiện đã kiểm chứng."""
    reports: list[ThreadBriefReportItem] = []
    pending_clues = [c for c in list_clues(conn, story_id) if c.status == "pending"]

    # 1. Theo tuyến truyện (plot_threads)
    grid = get_plot_grid(conn, story_id)
    for t in grid.threads:
        recent = [
            f"Ch.{e.chapter_number}: {e.summary}"
            for e in sorted(t.entries, key=lambda x: x.chapter_number)[-3:]
        ]
        matching_clues = [
            c.content
            for c in pending_clues
            if any(w in c.content.lower() for w in t.name.lower().split() if len(w) >= 2)
        ][:3]
        state = (
            f"Đã ghi {len(t.entries)} mốc"
            if t.entries
            else "Chưa có mốc diễn biến nào trong tuyến này"
        )
        if t.is_cold:
            state += f" (tạm lắng {t.cold_gap} chương)"
        reports.append(
            ThreadBriefReportItem(
                scope_kind="thread",
                scope_id=t.id,
                title=f"Tuyến: {t.name}",
                current_state=state,
                recent_changes=recent,
                hanging_clues=matching_clues,
                fact_count=len(t.entries),
            )
        )

    # 2. Theo hồi / phần truyện (story_arcs)
    arcs = conn.execute(
        "SELECT id, name, start_chapter, end_chapter, is_current FROM story_arcs WHERE story_id = ? ORDER BY arc_order ASC",
        (story_id,),
    ).fetchall()
    for ar in arcs:
        ad = dict(ar)
        s_ch = int(ad["start_chapter"])
        e_ch = int(ad["end_chapter"]) if ad["end_chapter"] is not None else 999999
        facts_in_arc = conn.execute(
            """
            SELECT subject_name, predicate, object_name, start_chapter
            FROM facts
            WHERE story_id = ? AND review_status = 'approved' AND start_chapter BETWEEN ? AND ?
            ORDER BY start_chapter DESC LIMIT 3
            """,
            (story_id, s_ch, e_ch),
        ).fetchall()
        arc_clues = [
            c.content
            for c in pending_clues
            if c.planted_chapter is not None and s_ch <= c.planted_chapter <= e_ch
        ][:3]
        reports.append(
            ThreadBriefReportItem(
                scope_kind="arc",
                scope_id=str(ad["id"]),
                title=f"Hồi: {ad['name']}",
                current_state=(
                    f"Chương {s_ch}–{ad['end_chapter'] or 'nay'}"
                    + (" (đang viết)" if ad["is_current"] else "")
                ),
                recent_changes=[
                    f"Ch.{r['start_chapter']}: {r['subject_name']} {r['predicate']} {r['object_name']}".strip()
                    for r in facts_in_arc
                ],
                hanging_clues=arc_clues,
                fact_count=len(facts_in_arc),
            )
        )

    # 3. Theo phe phái (entities.faction)
    faction_rows = conn.execute(
        """
        SELECT faction, GROUP_CONCAT(primary_name, ', ') AS members, COUNT(*) AS cnt
        FROM entities
        WHERE story_id = ? AND kind = 'character' AND TRIM(faction) != ''
        GROUP BY faction
        ORDER BY cnt DESC, faction ASC
        """,
        (story_id,),
    ).fetchall()
    for fr in faction_rows:
        fd = dict(fr)
        reports.append(
            ThreadBriefReportItem(
                scope_kind="faction",
                scope_id=str(fd["faction"]),
                title=f"Phe: {fd['faction']}",
                current_state=f"{fd['cnt']} nhân vật: {fd['members']}",
                recent_changes=[],
                hanging_clues=[],
                fact_count=int(fd["cnt"]),
            )
        )

    # 4. Theo địa điểm (locations + character_locations)
    loc_rows = conn.execute(
        """
        SELECT l.id, l.name, COUNT(cl.id) AS visit_count, MAX(cl.from_chapter) AS last_ch
        FROM locations l
        LEFT JOIN character_locations cl ON cl.location_id = l.id AND cl.story_id = l.story_id AND cl.review_status = 'approved'
        WHERE l.story_id = ?
        GROUP BY l.id
        ORDER BY visit_count DESC, l.name ASC
        LIMIT 8
        """,
        (story_id,),
    ).fetchall()
    for lr in loc_rows:
        ld = dict(lr)
        last_ch = ld.get("last_ch")
        reports.append(
            ThreadBriefReportItem(
                scope_kind="location",
                scope_id=str(ld["id"]),
                title=f"Địa điểm: {ld['name']}",
                current_state=(
                    f"Có {ld['visit_count']} lượt hiện diện (gần nhất Ch.{last_ch})"
                    if last_ch is not None
                    else "Chưa ghi nhận nhân vật có mặt"
                ),
                recent_changes=[],
                hanging_clues=[],
                fact_count=int(ld["visit_count"]),
            )
        )

    return StoryThreadReportsResponse(story_id=story_id, reports=reports)
