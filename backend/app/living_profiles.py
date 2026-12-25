"""Hồ sơ sống khâu 6 (#130): trạng thái nhân vật theo chương, tóm tắt có phiên bản và bảo vệ sửa tay tác giả."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from .schemas import CharacterSnapshotItem, VersionedSummaryItem
from .text_processing import normalize_for_match

ALLOWED_SUMMARY_SCOPES = frozenset({"chapter", "arc", "story"})


def _verify_quote_in_story(
    conn: sqlite3.Connection,
    story_id: str,
    quote_text: str,
    chapter_number: int | None = None,
) -> tuple[str, str] | None:
    norm_quote = normalize_for_match(quote_text.strip())
    if not norm_quote:
        return None
    if chapter_number is not None:
        rows = conn.execute(
            """
            SELECT c.id AS chapter_id, p.id AS paragraph_id, p.content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ? AND c.number = ?
            """,
            (story_id, story_id, chapter_number),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT c.id AS chapter_id, p.id AS paragraph_id, p.content
            FROM paragraphs p
            JOIN chapters c ON c.id = p.chapter_id
            WHERE p.story_id = ? AND c.story_id = ?
            """,
            (story_id, story_id),
        ).fetchall()
    for row in rows:
        if norm_quote in normalize_for_match(str(row["content"])):
            return str(row["chapter_id"]), str(row["paragraph_id"])
    return None


def upsert_character_snapshot(
    conn: sqlite3.Connection,
    story_id: str,
    character_id: str,
    chapter_number: int,
    location_name: str = "",
    activity_summary: str = "",
    relationship_status: str = "",
    secret_note: str = "",
    quote_text: str = "",
    actor: str = "author",
) -> dict[str, Any]:
    if chapter_number < 1:
        raise ValueError("Số chương phải từ 1 trở lên.")
    ent = conn.execute(
        "SELECT id FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (character_id, story_id),
    ).fetchone()
    if ent is None:
        raise LookupError("Không tìm thấy nhân vật trong truyện này.")

    clean_actor = actor.strip() or "author"
    existing = conn.execute(
        """
        SELECT id, character_id, chapter_number, location_name, activity_summary,
               relationship_status, secret_note, updated_by, updated_at
        FROM character_chapter_snapshots
        WHERE story_id = ? AND character_id = ? AND chapter_number = ?
        """,
        (story_id, character_id, chapter_number),
    ).fetchone()
    if existing is not None and clean_actor != "author" and str(existing["updated_by"]) == "author":
        return {
            "saved": False,
            "author_locked": True,
            "message": "Trạng thái chương này đã được tác giả sửa tay nên không ghi đè.",
            "snapshot": CharacterSnapshotItem(
                character_id=character_id,
                chapter_number=chapter_number,
                location_name=str(existing["location_name"]),
                activity_summary=str(existing["activity_summary"]),
                relationship_status=str(existing["relationship_status"]),
                secret_note=str(existing["secret_note"]),
                updated_by=str(existing["updated_by"]),
                updated_at=str(existing["updated_at"]),
            ).model_dump(),
        }

    ev_id: str | None = None
    clean_quote = quote_text.strip()
    if clean_actor != "author":
        has_content = any(value.strip() for value in (location_name, activity_summary, relationship_status, secret_note))
        if not has_content or not clean_quote:
            raise ValueError("Hồ sơ sống do Muse gửi cần có nội dung và câu gốc dẫn chứng.")
    if clean_quote:
        matched = _verify_quote_in_story(conn, story_id, clean_quote, chapter_number=chapter_number)
        if matched is None:
            raise ValueError(f"Câu trích không tồn tại trong chương {chapter_number} của truyện này.")
        ev_id = f"ev-{uuid.uuid4().hex[:8]}"
        conn.execute(
            """
            INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status)
            VALUES (?, ?, ?, ?, ?, 'valid')
            """,
            (ev_id, story_id, matched[0], matched[1], clean_quote),
        )

    snap_id = str(existing["id"]) if existing is not None else f"snap-{uuid.uuid4().hex[:10]}"
    with conn:
        conn.execute(
            """
            INSERT INTO character_chapter_snapshots (
                id, story_id, character_id, chapter_number, location_name,
                activity_summary, relationship_status, secret_note, evidence_id, updated_by, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(story_id, character_id, chapter_number) DO UPDATE SET
                location_name = excluded.location_name,
                activity_summary = excluded.activity_summary,
                relationship_status = excluded.relationship_status,
                secret_note = excluded.secret_note,
                evidence_id = COALESCE(excluded.evidence_id, character_chapter_snapshots.evidence_id),
                updated_by = excluded.updated_by,
                updated_at = datetime('now')
            """,
            (
                snap_id,
                story_id,
                character_id,
                chapter_number,
                location_name.strip(),
                activity_summary.strip(),
                relationship_status.strip(),
                secret_note.strip(),
                ev_id,
                clean_actor,
            ),
        )

    saved_row = conn.execute(
        """
        SELECT s.character_id, s.chapter_number, s.location_name, s.activity_summary,
               s.relationship_status, s.secret_note, COALESCE(e.quote_text, '') AS quote_text,
               s.updated_by, s.updated_at
        FROM character_chapter_snapshots s
        LEFT JOIN evidences e ON e.id = s.evidence_id
        WHERE s.story_id = ? AND s.character_id = ? AND s.chapter_number = ?
        """,
        (story_id, character_id, chapter_number),
    ).fetchone()
    assert saved_row is not None
    return {
        "saved": True,
        "author_locked": False,
        "snapshot": CharacterSnapshotItem(**dict(saved_row)).model_dump(),
    }


def list_character_snapshots(
    conn: sqlite3.Connection,
    story_id: str,
    character_id: str,
    at_chapter: int | None = None,
) -> list[CharacterSnapshotItem]:
    if conn.execute(
        "SELECT 1 FROM entities WHERE id = ? AND story_id = ? AND kind = 'character'",
        (character_id, story_id),
    ).fetchone() is None:
        raise LookupError("Không tìm thấy nhân vật trong truyện này.")

    params: list[Any] = [story_id, character_id]
    chap_filter = ""
    if at_chapter is not None:
        chap_filter = " AND s.chapter_number <= ?"
        params.append(at_chapter)

    rows = conn.execute(
        f"""
        SELECT s.character_id, s.chapter_number, s.location_name, s.activity_summary,
               s.relationship_status, s.secret_note, COALESCE(e.quote_text, '') AS quote_text,
               s.updated_by, s.updated_at
        FROM character_chapter_snapshots s
        LEFT JOIN evidences e ON e.id = s.evidence_id
        WHERE s.story_id = ? AND s.character_id = ?{chap_filter}
        ORDER BY s.chapter_number ASC
        """,
        tuple(params),
    ).fetchall()
    return [CharacterSnapshotItem(**dict(r)) for r in rows]


def save_versioned_summary(
    conn: sqlite3.Connection,
    story_id: str,
    scope_kind: str,
    scope_id: str,
    summary_text: str,
    key_points: list[str],
    source_fact_ids: list[str],
    quote_texts: list[str],
    generated_by: str = "author",
    lock_author: bool = True,
) -> dict[str, Any]:
    if conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone() is None:
        raise LookupError("Không tìm thấy truyện được chọn.")
    clean_scope = scope_kind.strip().lower()
    if clean_scope not in ALLOWED_SUMMARY_SCOPES:
        raise ValueError("Phạm vi tóm tắt phải là chapter, arc hoặc story.")
    clean_scope_id = scope_id.strip()
    clean_text = summary_text.strip()
    if not clean_scope_id or not clean_text:
        raise ValueError("Thiếu mã phạm vi hoặc nội dung tóm tắt.")

    actor = generated_by.strip().lower() or "author"
    latest = conn.execute(
        """
        SELECT id, version, summary_text, is_author_locked
        FROM story_summaries
        WHERE story_id = ? AND scope_kind = ? AND scope_id = ?
        ORDER BY version DESC
        LIMIT 1
        """,
        (story_id, clean_scope, clean_scope_id),
    ).fetchone()
    if latest is not None and actor != "author" and int(latest["is_author_locked"]) == 1:
        return {
            "saved": False,
            "author_locked": True,
            "message": "Bản tóm tắt này đã được tác giả chốt tay nên không ghi đè.",
            "latest_version": int(latest["version"]),
        }

    # Cổng kiểm chứng khi Muse (hoặc agent) gửi bản tóm tắt lên
    clean_fact_ids = [fid.strip() for fid in source_fact_ids if fid.strip()]
    clean_quotes = [q.strip() for q in quote_texts if q.strip()]
    if actor != "author":
        if not clean_fact_ids and not clean_quotes:
            raise ValueError("Bản tóm tắt do Muse sinh cần trỏ về ít nhất một fact_id hoặc câu gốc hợp lệ.")
        for fid in clean_fact_ids:
            row = conn.execute(
                "SELECT e.quote_text, p.content FROM facts f "
                "JOIN evidences e ON e.id = f.evidence_id AND e.story_id = f.story_id "
                "JOIN paragraphs p ON p.id = e.paragraph_id AND p.chapter_id = e.chapter_id "
                "AND p.story_id = f.story_id "
                "WHERE f.id = ? AND f.story_id = ? AND f.review_status = 'approved' "
                "AND e.status = 'valid'",
                (fid, story_id),
            ).fetchone()
            if row is None:
                raise ValueError(f"Dữ kiện kiểm chứng không hợp lệ hoặc chưa duyệt: {fid}")
            quote = normalize_for_match(str(row["quote_text"] or "").strip())
            if not quote or quote not in normalize_for_match(str(row["content"] or "")):
                raise ValueError(f"Câu gốc của dữ kiện không khớp đoạn truyện: {fid}")
        for q in clean_quotes:
            if _verify_quote_in_story(conn, story_id, q) is None:
                raise ValueError("Có câu gốc trong bản tóm tắt không tồn tại trong văn bản truyện.")

    next_version = (int(latest["version"]) + 1) if latest is not None else 1
    sum_id = f"sum-{uuid.uuid4().hex[:10]}"
    author_locked_flag = 1 if (actor == "author" and lock_author) else 0
    with conn:
        conn.execute(
            """
            INSERT INTO story_summaries (
                id, story_id, scope_kind, scope_id, version, summary_text,
                key_points_json, source_fact_ids_json, generated_by, is_author_locked
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sum_id,
                story_id,
                clean_scope,
                clean_scope_id,
                next_version,
                clean_text,
                json.dumps([kp.strip() for kp in key_points if kp.strip()], ensure_ascii=False),
                json.dumps(clean_fact_ids, ensure_ascii=False),
                actor,
                author_locked_flag,
            ),
        )

    item = VersionedSummaryItem(
        id=sum_id,
        story_id=story_id,
        scope_kind=clean_scope,
        scope_id=clean_scope_id,
        version=next_version,
        summary_text=clean_text,
        key_points=[kp.strip() for kp in key_points if kp.strip()],
        source_fact_ids=clean_fact_ids,
        generated_by=actor,
        is_author_locked=bool(author_locked_flag),
        created_at="",
    )
    return {"saved": True, "author_locked": False, "summary": item.model_dump()}


def list_versioned_summaries(
    conn: sqlite3.Connection,
    story_id: str,
    scope_kind: str | None = None,
    scope_id: str | None = None,
) -> list[VersionedSummaryItem]:
    if conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone() is None:
        raise LookupError("Không tìm thấy truyện được chọn.")
    clauses = ["story_id = ?"]
    params: list[Any] = [story_id]
    if scope_kind:
        clauses.append("scope_kind = ?")
        params.append(scope_kind.strip().lower())
    if scope_id:
        clauses.append("scope_id = ?")
        params.append(scope_id.strip())
    rows = conn.execute(
        f"""
        SELECT id, story_id, scope_kind, scope_id, version, summary_text,
               key_points_json, source_fact_ids_json, generated_by, is_author_locked, created_at
        FROM story_summaries
        WHERE {' AND '.join(clauses)}
        ORDER BY scope_kind ASC, scope_id ASC, version DESC
        """,
        tuple(params),
    ).fetchall()
    items: list[VersionedSummaryItem] = []
    for r in rows:
        d = dict(r)
        items.append(
            VersionedSummaryItem(
                id=str(d["id"]),
                story_id=str(d["story_id"]),
                scope_kind=str(d["scope_kind"]),
                scope_id=str(d["scope_id"]),
                version=int(d["version"]),
                summary_text=str(d["summary_text"]),
                key_points=json.loads(str(d["key_points_json"] or "[]")),
                source_fact_ids=json.loads(str(d["source_fact_ids_json"] or "[]")),
                generated_by=str(d["generated_by"]),
                is_author_locked=bool(d["is_author_locked"]),
                created_at=str(d["created_at"]),
            )
        )
    return items
