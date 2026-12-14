"""Nghiệp vụ Đợt P1-B: Ảnh hưởng lan truyền, Luật cứng & truyện mẫu sai, Nhân vật ứng viên, Ngày trong truyện."""

from __future__ import annotations

import re
import sqlite3
import uuid
from typing import Any

from app.contradictions import run_contradiction_checks
from app.repositories import create_character, import_chapters, import_facts, story_exists
from app.schemas import (
    CharacterCandidateItem,
    FactEvidenceInput,
    FactImportItem,
    RippleImpactResponse,
    RuleBenchmarkResponse,
    StoryTimelineCheckResponse,
    StoryTimelineEventItem,
)
from app.text_processing import parse_chapters_from_texts

BENCHMARK_STORY_ID = "mau-kiem-thu-sai"


def get_fact_ripple_impact(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
) -> RippleImpactResponse | None:
    row = conn.execute(
        "SELECT id, subject_name, object_name, start_chapter FROM facts WHERE id = ? AND story_id = ?",
        (fact_id, story_id),
    ).fetchone()
    if row is None:
        return None
    fdata = dict(row)
    start_ch = int(fdata["start_chapter"])
    names = [str(fdata["subject_name"]).strip(), str(fdata["object_name"]).strip()]
    names_low = {n.lower() for n in names if n}

    # Các chương phía sau có nhắc tới nhân vật/đối tượng liên quan
    chap_rows = conn.execute(
        """
        SELECT DISTINCT c.number
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.story_id = ? AND c.story_id = ? AND c.number >= ?
        ORDER BY c.number ASC
        """,
        (story_id, story_id, start_ch),
    ).fetchall()
    affected_chapters: list[int] = []
    for cr in chap_rows:
        cnum = int(dict(cr)["number"])
        if cnum == start_ch:
            continue
        para_texts = conn.execute(
            "SELECT p.content FROM paragraphs p JOIN chapters c ON c.id = p.chapter_id WHERE c.story_id = ? AND c.number = ?",
            (story_id, cnum),
        ).fetchall()
        joined = " ".join(str(dict(pr)["content"]).lower() for pr in para_texts)
        if any(n in joined for n in names_low):
            affected_chapters.append(cnum)

    # Manh mối phía sau liên quan
    clue_rows = conn.execute(
        "SELECT content, planted_chapter FROM clues WHERE story_id = ? AND COALESCE(planted_chapter, 0) >= ?",
        (story_id, start_ch),
    ).fetchall()
    affected_clues = [
        str(dict(r)["content"])
        for r in clue_rows
        if any(n in str(dict(r)["content"]).lower() for n in names_low)
    ]

    # Dữ kiện phía sau liên quan
    later_facts = conn.execute(
        "SELECT id, subject_name, object_name FROM facts WHERE story_id = ? AND id != ? AND start_chapter >= ?",
        (story_id, fact_id, start_ch),
    ).fetchall()
    affected_fact_ids = [
        str(dict(r)["id"])
        for r in later_facts
        if str(dict(r)["subject_name"]).strip().lower() in names_low
        or str(dict(r)["object_name"]).strip().lower() in names_low
    ]

    affected_characters = sorted({n for n in names if n})
    return RippleImpactResponse(
        fact_id=fact_id,
        affected_chapters=affected_chapters,
        affected_clues=affected_clues,
        affected_characters=affected_characters,
        affected_fact_ids=affected_fact_ids,
    )


def delete_fact_with_ripple(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
) -> RippleImpactResponse | None:
    ripple = get_fact_ripple_impact(conn, story_id, fact_id)
    if ripple is None:
        return None
    with conn:
        conn.execute("DELETE FROM facts WHERE id = ? AND story_id = ?", (fact_id, story_id))
    return ripple


def create_character_candidate(
    conn: sqlite3.Connection,
    story_id: str,
    *,
    candidate_name: str,
    chapter_number: int = 1,
    paragraph_id: str | None = None,
    quote_text: str = "",
) -> CharacterCandidateItem:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    clean = candidate_name.strip()
    if not clean:
        raise ValueError("Tên nhân vật ứng viên không được để trống.")
    cid = str(uuid.uuid4())
    with conn:
        conn.execute(
            """
            INSERT INTO character_candidates (id, story_id, candidate_name, chapter_number, paragraph_id, quote_text, status)
            VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """,
            (cid, story_id, clean, chapter_number, paragraph_id, quote_text.strip()),
        )
    return CharacterCandidateItem(
        id=cid,
        story_id=story_id,
        candidate_name=clean,
        chapter_number=chapter_number,
        paragraph_id=paragraph_id,
        quote_text=quote_text.strip(),
        status="pending",
    )


def list_character_candidates(conn: sqlite3.Connection, story_id: str) -> list[CharacterCandidateItem]:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    rows = conn.execute(
        """
        SELECT id, story_id, candidate_name, chapter_number, paragraph_id, quote_text, status
        FROM character_candidates
        WHERE story_id = ?
        ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, chapter_number ASC, created_at DESC
        """,
        (story_id,),
    ).fetchall()
    return [CharacterCandidateItem(**dict(r)) for r in rows]


def resolve_character_candidate(
    conn: sqlite3.Connection,
    story_id: str,
    candidate_id: str,
    *,
    decision: str,
    target_character_id: str | None = None,
) -> CharacterCandidateItem | None:
    row = conn.execute(
        "SELECT id, story_id, candidate_name, chapter_number, paragraph_id, quote_text, status FROM character_candidates WHERE id = ? AND story_id = ?",
        (candidate_id, story_id),
    ).fetchone()
    if row is None:
        return None
    cdata = dict(row)
    cname = str(cdata["candidate_name"])

    if decision == "confirm":
        existing = conn.execute(
            "SELECT id FROM entities WHERE story_id = ? AND kind = 'character' AND lower(trim(primary_name)) = lower(?)",
            (story_id, cname),
        ).fetchone()
        if existing is None:
            create_character(conn, story_id, cname, [])
        new_status = "confirmed"
    elif decision == "merge":
        if not target_character_id:
            raise ValueError("Cần chọn nhân vật cũ để gộp ứng viên.")
        target = conn.execute(
            "SELECT id FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
            (target_character_id, story_id),
        ).fetchone()
        if target is None:
            raise ValueError("Không tìm thấy nhân vật đích để gộp.")
        with conn:
            conn.execute(
                "INSERT INTO entity_aliases (id, story_id, entity_id, alias_name) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), story_id, target_character_id, cname),
            )
        new_status = "merged"
    elif decision == "ignore":
        new_status = "ignored"
    else:
        raise ValueError("Quyết định xử lý ứng viên không hợp lệ.")

    with conn:
        conn.execute(
            "UPDATE character_candidates SET status = ?, merged_into_character_id = ? WHERE id = ? AND story_id = ?",
            (new_status, target_character_id, candidate_id, story_id),
        )
    cdata["status"] = new_status
    return CharacterCandidateItem(**cdata)


def scan_character_candidates(conn: sqlite3.Connection, story_id: str) -> list[CharacterCandidateItem]:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    known_rows = conn.execute(
        "SELECT primary_name FROM entities WHERE story_id = ? AND kind = 'character'",
        (story_id,),
    ).fetchall()
    alias_rows = conn.execute(
        "SELECT alias_name FROM entity_aliases WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    existing_cand_rows = conn.execute(
        "SELECT candidate_name FROM character_candidates WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    known_names = {str(dict(r)["primary_name"]).strip().lower() for r in known_rows}
    known_names |= {str(dict(r)["alias_name"]).strip().lower() for r in alias_rows}
    known_names |= {str(dict(r)["candidate_name"]).strip().lower() for r in existing_cand_rows}

    para_rows = conn.execute(
        """
        SELECT c.number AS chapter_number, p.id AS paragraph_id, p.content
        FROM paragraphs p
        JOIN chapters c ON c.id = p.chapter_id
        WHERE p.story_id = ? AND c.story_id = ?
        ORDER BY c.number ASC, p.position ASC
        """,
        (story_id, story_id),
    ).fetchall()
    # Tìm cụm 2-3 từ viết hoa đầu chữ cái giữa câu (tên riêng tiếng Việt giả lập)
    name_re = re.compile(r"\b([A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠ-Ỹ][a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]+(?:\s+[A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠ-Ỹ][a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]+){1,2})\b")
    for row in para_rows:
        pdata = dict(row)
        text = str(pdata["content"])
        for match in name_re.finditer(text):
            cand = match.group(1).strip()
            if cand.lower() not in known_names and not cand.startswith("Chương "):
                known_names.add(cand.lower())
                create_character_candidate(
                    conn,
                    story_id,
                    candidate_name=cand,
                    chapter_number=int(pdata["chapter_number"]),
                    paragraph_id=str(pdata["paragraph_id"]),
                    quote_text=text,
                )
    return list_character_candidates(conn, story_id)


def add_story_timeline_event(
    conn: sqlite3.Connection,
    story_id: str,
    *,
    chapter_number: int,
    story_day: int,
    time_label: str,
    character_name: str,
    location_name: str,
    is_flashback: bool,
    birth_day: int | None,
    quote_text: str,
) -> StoryTimelineEventItem:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    eid = str(uuid.uuid4())
    with conn:
        conn.execute(
            """
            INSERT INTO story_timeline_events (
                id, story_id, chapter_number, story_day, time_label, character_name,
                location_name, is_flashback, birth_day, quote_text
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                eid,
                story_id,
                chapter_number,
                story_day,
                time_label.strip(),
                character_name.strip(),
                location_name.strip(),
                1 if is_flashback else 0,
                birth_day,
                quote_text.strip(),
            ),
        )
    age = (story_day - birth_day) // 365 if birth_day is not None else None
    return StoryTimelineEventItem(
        id=eid,
        chapter_number=chapter_number,
        story_day=story_day,
        time_label=time_label.strip(),
        character_name=character_name.strip(),
        location_name=location_name.strip(),
        is_flashback=is_flashback,
        computed_age=age,
        quote_text=quote_text.strip(),
    )


def check_story_timeline_events(conn: sqlite3.Connection, story_id: str) -> StoryTimelineCheckResponse:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    rows = conn.execute(
        """
        SELECT id, chapter_number, story_day, time_label, character_name, location_name, is_flashback, birth_day, quote_text
        FROM story_timeline_events
        WHERE story_id = ?
        ORDER BY chapter_number ASC, created_at ASC
        """,
        (story_id,),
    ).fetchall()

    main_events: list[StoryTimelineEventItem] = []
    flashback_events: list[StoryTimelineEventItem] = []
    for r in rows:
        ed: dict[str, Any] = dict(r)
        b_day = ed.get("birth_day")
        s_day = int(ed["story_day"])
        item = StoryTimelineEventItem(
            id=str(ed["id"]),
            chapter_number=int(ed["chapter_number"]),
            story_day=s_day,
            time_label=str(ed["time_label"]),
            character_name=str(ed["character_name"]),
            location_name=str(ed["location_name"]),
            is_flashback=bool(ed["is_flashback"]),
            computed_age=(s_day - int(b_day)) // 365 if b_day is not None else None,
            quote_text=str(ed["quote_text"]),
        )
        if item.is_flashback:
            flashback_events.append(item)
        else:
            main_events.append(item)

    alerts: list[str] = []
    by_char_day: dict[tuple[str, int], set[str]] = {}
    last_day_by_char: dict[str, tuple[int, int]] = {}
    for ev in main_events:
        ckey = ev.character_name.strip().lower()
        if ev.location_name:
            locs = by_char_day.setdefault((ckey, ev.story_day), set())
            locs.add(ev.location_name)
            if len(locs) > 1:
                alerts.append(
                    f"Trùng vị trí: {ev.character_name} xuất hiện ở {', '.join(sorted(locs))} trong cùng ngày {ev.story_day}."
                )
        if ckey in last_day_by_char:
            prev_chap, prev_day = last_day_by_char[ckey]
            if ev.story_day < prev_day:
                alerts.append(
                    f"Thời gian đi lùi: {ev.character_name} ở Chương {ev.chapter_number} (ngày {ev.story_day}) sớm hơn Chương {prev_chap} (ngày {prev_day})."
                )
        last_day_by_char[ckey] = (ev.chapter_number, ev.story_day)

    return StoryTimelineCheckResponse(
        story_id=story_id,
        main_events=main_events,
        flashback_events=flashback_events,
        time_alerts=alerts,
    )


def seed_flawed_benchmark_story(conn: sqlite3.Connection) -> RuleBenchmarkResponse:
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO stories (id, title, author) VALUES (?, ?, ?)",
            (BENCHMARK_STORY_ID, "Truyện mẫu kiểm thử mâu thuẫn", "Hệ thống kiểm thử"),
        )
    raw = (
        "Chương 1: Trận chiến\n\n"
        "Trần Hạo chết dưới chân núi Bắc.\n\n"
        "Chương 2: Mâu thuẫn\n\n"
        "Trần Hạo có mặt tại tửu quán thành Nam, đồng thời ở tại kinh thành."
    )
    parsed = parse_chapters_from_texts([("benchmark.txt", raw)])
    import_chapters(conn, BENCHMARK_STORY_ID, parsed)
    create_character(conn, BENCHMARK_STORY_ID, "Trần Hạo", [])
    import_facts(
        conn,
        BENCHMARK_STORY_ID,
        [
            FactImportItem(
                subject="Trần Hạo",
                relation="đã chết",
                object="núi Bắc",
                start_chapter=1,
                certainty="confirmed",
                evidence=FactEvidenceInput(
                    chapter_number=1,
                    paragraph_position=1,
                    quote_text="Trần Hạo chết dưới chân núi Bắc.",
                ),
            ),
            FactImportItem(
                subject="Trần Hạo",
                relation="có mặt",
                object="tửu quán thành Nam",
                start_chapter=2,
                certainty="confirmed",
                evidence=FactEvidenceInput(
                    chapter_number=2,
                    paragraph_position=1,
                    quote_text="Trần Hạo có mặt tại tửu quán thành Nam",
                ),
            ),
            FactImportItem(
                subject="Trần Hạo",
                relation="ở tại",
                object="tửu quán thành Nam",
                start_chapter=2,
                certainty="confirmed",
                evidence=FactEvidenceInput(
                    chapter_number=2,
                    paragraph_position=1,
                    quote_text="Trần Hạo có mặt tại tửu quán thành Nam",
                ),
            ),
            FactImportItem(
                subject="Trần Hạo",
                relation="ở tại",
                object="kinh thành",
                start_chapter=2,
                certainty="confirmed",
                evidence=FactEvidenceInput(
                    chapter_number=2,
                    paragraph_position=1,
                    quote_text="đồng thời ở tại kinh thành.",
                ),
            ),
        ],
    )
    alerts = run_contradiction_checks(conn, BENCHMARK_STORY_ID)
    open_cnt = sum(1 for a in alerts if a.status == "open")
    dismissed_cnt = sum(1 for a in alerts if a.status == "dismissed")
    expected = 2
    recall = min(1.0, (open_cnt + dismissed_cnt) / expected)
    return RuleBenchmarkResponse(
        story_id=BENCHMARK_STORY_ID,
        expected_contradictions=expected,
        detected_open=open_cnt,
        detected_dismissed=dismissed_cnt,
        recall_rate=round(recall, 2),
    )
