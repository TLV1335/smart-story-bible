"""Cổng đọc/ghi cho agent theo phạm vi truyện (#89) và mục tiêu viết nhẹ (#90)."""

from __future__ import annotations

from datetime import date, timedelta
import hashlib
import hmac
import secrets
import sqlite3
import uuid
from typing import Any

from .text_processing import normalize_chapter_title


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def list_agent_tokens(conn: sqlite3.Connection, story_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, story_id, agent_name, token_prefix, can_read, can_write, allowed_ops, revoked, created_at, last_used_at
        FROM agent_tokens
        WHERE story_id = ?
        ORDER BY created_at DESC
        """,
        (story_id,),
    ).fetchall()
    result: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        raw_ops = str(item.get("allowed_ops") or "")
        item["allowed_ops"] = [op.strip() for op in raw_ops.split(",") if op.strip()]
        result.append(item)
    return result


def create_agent_token(
    conn: sqlite3.Connection,
    story_id: str,
    agent_name: str,
    can_read: bool = True,
    can_write: bool = False,
    allowed_ops: list[str] | None = None,
) -> dict[str, Any]:
    token_id = _new_id("agtok")
    raw_token = f"ssb_{secrets.token_urlsafe(24)}"
    token_hash = _hash_token(raw_token)
    token_prefix = raw_token[:10]
    clean_ops = [op.strip() for op in (allowed_ops or []) if op.strip()]
    ops_csv = ",".join(clean_ops)
    conn.execute(
        """
        INSERT INTO agent_tokens (
            id, story_id, agent_name, token_hash, token_prefix, can_read, can_write, allowed_ops
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            token_id,
            story_id,
            agent_name.strip(),
            token_hash,
            token_prefix,
            1 if can_read else 0,
            1 if can_write else 0,
            ops_csv,
        ),
    )
    conn.commit()
    return {
        "id": token_id,
        "story_id": story_id,
        "agent_name": agent_name.strip(),
        "token_prefix": token_prefix,
        "can_read": 1 if can_read else 0,
        "can_write": 1 if can_write else 0,
        "allowed_ops": clean_ops,
        "revoked": 0,
        "raw_token": raw_token,
    }


def revoke_agent_token(conn: sqlite3.Connection, story_id: str, token_id: str) -> bool:
    cur = conn.execute(
        "UPDATE agent_tokens SET revoked = 1 WHERE id = ? AND story_id = ?",
        (token_id, story_id),
    )
    conn.commit()
    return cur.rowcount > 0


def record_agent_audit(
    conn: sqlite3.Connection,
    story_id: str,
    agent_name: str,
    token_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    status: str,
    summary: str,
) -> None:
    if not conn.execute("SELECT 1 FROM stories WHERE id = ?", (story_id,)).fetchone():
        return
    conn.execute(
        """
        INSERT INTO agent_audit_logs (
            id, story_id, agent_name, token_id, action, resource_type, resource_id, status, summary
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            _new_id("aglog"),
            story_id,
            agent_name,
            token_id,
            action,
            resource_type,
            resource_id,
            status,
            summary,
        ),
    )
    conn.commit()


def list_agent_logs(conn: sqlite3.Connection, story_id: str, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, story_id, agent_name, token_id, action, resource_type, resource_id, status, summary, created_at
        FROM agent_audit_logs
        WHERE story_id = ?
        ORDER BY created_at DESC, rowid DESC
        LIMIT ?
        """,
        (story_id, max(1, min(200, int(limit)))),
    ).fetchall()
    return [dict(r) for r in rows]


def verify_agent_access(
    conn: sqlite3.Connection,
    story_id: str,
    raw_token: str | None,
    required_scope: str,
    required_op: str | None = None,
) -> dict[str, Any]:
    if not raw_token or not raw_token.strip():
        record_agent_audit(
            conn,
            story_id,
            "unknown",
            "",
            required_scope,
            "story",
            story_id,
            "denied",
            "Thiếu X-Agent-Token",
        )
        raise PermissionError("Thiếu mã truy cập agent (X-Agent-Token).")

    candidate_hash = _hash_token(raw_token.strip())
    rows = conn.execute(
        """
        SELECT id, story_id, agent_name, token_hash, can_read, can_write, allowed_ops, revoked
        FROM agent_tokens
        WHERE revoked = 0
        """
    ).fetchall()
    matched = None
    for row in rows:
        if hmac.compare_digest(row["token_hash"], candidate_hash):
            matched = dict(row)
            break

    if not matched:
        record_agent_audit(
            conn,
            story_id,
            "unknown",
            "",
            required_scope,
            "story",
            story_id,
            "denied",
            "Mã truy cập không hợp lệ hoặc đã thu hồi",
        )
        raise PermissionError("Mã truy cập agent không hợp lệ hoặc đã bị thu hồi.")

    if matched["story_id"] != story_id:
        record_agent_audit(
            conn,
            matched["story_id"],
            matched["agent_name"],
            matched["id"],
            required_scope,
            "story",
            story_id,
            "denied",
            f"Vượt phạm vi truyện (thử truy cập {story_id})",
        )
        raise PermissionError("Mã truy cập agent không thuộc phạm vi truyện này.")

    if required_scope == "read" and not matched["can_read"]:
        record_agent_audit(
            conn,
            story_id,
            matched["agent_name"],
            matched["id"],
            "read",
            "story",
            story_id,
            "denied",
            "Không có quyền đọc",
        )
        raise PermissionError("Mã truy cập không có quyền đọc.")

    if required_scope == "write" and not matched["can_write"]:
        record_agent_audit(
            conn,
            story_id,
            matched["agent_name"],
            matched["id"],
            "write",
            "note",
            story_id,
            "denied",
            "Không có quyền ghi",
        )
        raise PermissionError("Mã truy cập không có quyền ghi.")

    raw_ops = str(matched.get("allowed_ops") or "").strip()
    if required_op and raw_ops:
        ops = {op.strip() for op in raw_ops.split(",") if op.strip()}
        if required_op not in ops:
            record_agent_audit(
                conn,
                story_id,
                matched["agent_name"],
                matched["id"],
                required_scope,
                required_op,
                story_id,
                "denied",
                f"Không có quyền thao tác {required_op}",
            )
            raise PermissionError(f"Mã truy cập không có quyền thao tác '{required_op}'.")

    conn.execute(
        "UPDATE agent_tokens SET last_used_at = datetime('now') WHERE id = ?",
        (matched["id"],),
    )
    conn.commit()
    return matched


def gateway_read_snapshot(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
) -> dict[str, Any]:
    story = conn.execute("SELECT id, title, author FROM stories WHERE id = ?", (story_id,)).fetchone()
    if not story:
        raise LookupError("Không tìm thấy truyện.")
    chapters = [
        dict(c)
        for c in conn.execute(
            "SELECT id, number, title, status FROM chapters WHERE story_id = ? ORDER BY number ASC",
            (story_id,),
        ).fetchall()
    ]
    characters = [
        dict(e)
        for e in conn.execute(
            "SELECT id, primary_name, faction, life_status FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC",
            (story_id,),
        ).fetchall()
    ]
    clues = [
        dict(cl)
        for cl in conn.execute(
            "SELECT id, content, status, planted_chapter FROM clues WHERE story_id = ? ORDER BY planted_chapter ASC",
            (story_id,),
        ).fetchall()
    ]
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "read",
        "snapshot",
        story_id,
        "allowed",
        f"Đọc tóm tắt truyện ({len(chapters)} chương, {len(characters)} nhân vật)",
    )
    return {
        "story": dict(story),
        "chapters": chapters,
        "characters": characters,
        "clues": clues,
    }


def gateway_write_note(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
    title: str,
    note_text: str,
    planted_chapter: int = 1,
) -> dict[str, Any]:
    clue_id = _new_id("clue")
    conn.execute(
        """
        INSERT INTO clues (
            id, story_id, content, planted_chapter, status, quote_text, is_explicit,
            origin, clue_key, created_at
        ) VALUES (?, ?, ?, ?, 'pending', ?, 1, 'manual', ?, datetime('now'))
        """,
        (
            clue_id,
            story_id,
            f"{title.strip()}: {note_text.strip()}",
            max(1, int(planted_chapter)),
            f"[Agent: {token_record['agent_name']}] {note_text.strip()}",
            f"manual:{clue_id}",
        ),
    )
    conn.commit()
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "write",
        "clue_note",
        clue_id,
        "allowed",
        f"Ghi manh mối/ghi chú: {title.strip()}",
    )
    return {"id": clue_id, "story_id": story_id, "title": title.strip(), "status": "open"}


def gateway_list_chapters(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
) -> dict[str, Any]:
    story = conn.execute("SELECT id, title, author FROM stories WHERE id = ?", (story_id,)).fetchone()
    if not story:
        raise LookupError("Không tìm thấy truyện.")
    rows = conn.execute(
        """
        SELECT c.id, c.number, c.title, c.status,
               (SELECT COUNT(*) FROM paragraphs p WHERE p.chapter_id = c.id) AS paragraph_count
        FROM chapters c
        WHERE c.story_id = ?
        ORDER BY c.number ASC
        """,
        (story_id,),
    ).fetchall()
    chapters = [
        {**dict(r), "title": normalize_chapter_title(int(r["number"]), str(r["title"]))}
        for r in rows
    ]
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "read",
        "chapters",
        story_id,
        "allowed",
        f"Đọc danh sách {len(chapters)} chương trong kho",
    )
    return {"story": dict(story), "chapters": chapters}


def gateway_read_chapter(
    conn: sqlite3.Connection,
    story_id: str,
    chapter_id: str,
    token_record: dict[str, Any],
) -> dict[str, Any]:
    chap = conn.execute(
        "SELECT id, story_id, number, title, status FROM chapters WHERE id = ? AND story_id = ?",
        (chapter_id, story_id),
    ).fetchone()
    if not chap:
        raise LookupError("Không tìm thấy chương trong truyện được cấp quyền.")
    paras = [
        dict(r)
        for r in conn.execute(
            "SELECT id, position, content FROM paragraphs WHERE chapter_id = ? AND story_id = ? ORDER BY position ASC",
            (chapter_id, story_id),
        ).fetchall()
    ]
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "read",
        "chapter",
        chapter_id,
        "allowed",
        f"Đọc {normalize_chapter_title(int(chap['number']), str(chap['title']))} ({len(paras)} đoạn)",
    )
    return {
        **dict(chap),
        "title": normalize_chapter_title(int(chap["number"]), str(chap["title"])),
        "paragraphs": paras,
    }


def gateway_write_facts(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
    items: list[Any],
    only_first_5_chapters: bool = False,
) -> dict[str, Any]:
    from .repositories import import_facts

    result = import_facts(conn, story_id, items, only_first_5_chapters=only_first_5_chapters)
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "write",
        "facts",
        story_id,
        "allowed",
        f"Nạp {result.accepted_count} dữ kiện (trùng: {result.skipped_count}, loại: {result.rejected_count})",
    )
    return result.model_dump()


def gateway_write_clue(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
    chapter_id: str,
    paragraph_id: str,
    content: str,
    quote_text: str,
) -> dict[str, Any]:
    from .repositories import create_clue

    clean_content = content.strip()
    existing = conn.execute(
        """
        SELECT id, story_id, content, planted_chapter, resolved_chapter, status,
               chapter_id, paragraph_id, paragraph_position, quote_text
        FROM clues
        WHERE story_id = ? AND paragraph_id = ? AND LOWER(TRIM(content)) = LOWER(?)
        LIMIT 1
        """,
        (story_id, paragraph_id, clean_content),
    ).fetchone()
    if existing is not None:
        record_agent_audit(
            conn,
            story_id,
            token_record["agent_name"],
            token_record["id"],
            "write",
            "clue",
            str(existing["id"]),
            "allowed",
            f"Bỏ qua trùng manh mối: {clean_content}",
        )
        return {"duplicate": True, "clue": dict(existing)}

    created = create_clue(conn, story_id, chapter_id, paragraph_id, clean_content, quote_text)
    if created is None:
        raise LookupError("Không tìm thấy chương/đoạn trong truyện này.")
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "write",
        "clue",
        created.id,
        "allowed",
        f"Ghi manh mối kèm câu gốc: {clean_content}",
    )
    return {"duplicate": False, "clue": created.model_dump()}


def gateway_write_edge_override(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
    source_name: str,
    target_name: str,
    short_label: str,
    is_directed: bool,
    direction_source: str | None,
    direction_target: str | None,
) -> dict[str, Any]:
    from .network import save_network_edge_override

    res = save_network_edge_override(
        conn,
        story_id,
        source_name,
        target_name,
        short_label,
        is_directed,
        direction_source,
        direction_target,
        actor=f"agent:{token_record['agent_name']}",
    )
    status = "denied" if res.get("author_locked") else "allowed"
    summary = (
        f"Bỏ qua ghi đè nhãn đã chốt tay ({source_name} — {target_name})"
        if res.get("author_locked")
        else f"Cập nhật nhãn quan hệ {source_name} — {target_name}: {short_label}"
    )
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "write",
        "edge_override",
        str(res.get("edge_key", "")),
        status,
        summary,
    )
    return res


def gateway_write_knowledge(
    conn: sqlite3.Connection,
    story_id: str,
    token_record: dict[str, Any],
    character_id: str,
    knowledge_content: str,
    chapter_id: str,
    paragraph_id: str,
    quote_text: str,
) -> dict[str, Any]:
    from .repositories import add_character_knowledge

    clean_content = knowledge_content.strip()
    existing = conn.execute(
        """
        SELECT k.id, k.character_id, k.knowledge_content
        FROM character_knowledge k
        JOIN evidences e ON e.id = k.evidence_id
        WHERE k.story_id = ? AND k.character_id = ? AND e.paragraph_id = ?
          AND LOWER(TRIM(k.knowledge_content)) = LOWER(?)
        LIMIT 1
        """,
        (story_id, character_id, paragraph_id, clean_content),
    ).fetchone()
    if existing is not None:
        record_agent_audit(
            conn,
            story_id,
            token_record["agent_name"],
            token_record["id"],
            "write",
            "knowledge",
            str(existing["id"]),
            "allowed",
            f"Bỏ qua trùng tri thức nhân vật: {clean_content}",
        )
        return {"duplicate": True, "item": dict(existing)}

    created = add_character_knowledge(
        conn, story_id, character_id, clean_content, chapter_id, paragraph_id, quote_text
    )
    if created is None:
        raise LookupError("Không tìm thấy nhân vật hoặc đoạn văn trong truyện này.")
    record_agent_audit(
        conn,
        story_id,
        token_record["agent_name"],
        token_record["id"],
        "write",
        "knowledge",
        created.id,
        "allowed",
        f"Ghi tri thức nhân vật kèm câu gốc: {clean_content}",
    )
    return {"duplicate": False, "item": created.model_dump()}


def _compute_streak(log_dates: list[str], today: date) -> int:
    active_days = {date.fromisoformat(d) for d in log_dates}
    if not active_days:
        return 0
    cursor = today if today in active_days else (today - timedelta(days=1))
    if cursor not in active_days:
        return 0
    streak = 0
    while cursor in active_days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def get_writing_goals(conn: sqlite3.Connection, story_id: str, today: date | None = None) -> dict[str, Any]:
    ref_today = today or date.today()
    goal_row = conn.execute(
        "SELECT daily_word_target, arc_word_target FROM writing_goals WHERE story_id = ?",
        (story_id,),
    ).fetchone()
    daily_target = int(goal_row["daily_word_target"]) if goal_row else 1000
    arc_target = int(goal_row["arc_word_target"]) if goal_row else 30000

    logs = [
        dict(r)
        for r in conn.execute(
            """
            SELECT id, story_id, log_date, words_written, note
            FROM writing_logs
            WHERE story_id = ?
            ORDER BY log_date DESC
            LIMIT 30
            """,
            (story_id,),
        ).fetchall()
    ]
    today_iso = ref_today.isoformat()
    today_words = sum(int(l["words_written"]) for l in logs if l["log_date"] == today_iso)
    active_dates = [l["log_date"] for l in logs if int(l["words_written"]) > 0]
    current_streak = _compute_streak(active_dates, ref_today)

    chapters = conn.execute(
        "SELECT raw_text FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchall()
    total_story_words = sum(len((row["raw_text"] or "").split()) for row in chapters)
    if total_story_words == 0:
        paragraphs = conn.execute(
            "SELECT content FROM paragraphs WHERE story_id = ?",
            (story_id,),
        ).fetchall()
        total_story_words = sum(len((row["content"] or "").split()) for row in paragraphs)

    return {
        "story_id": story_id,
        "daily_word_target": daily_target,
        "arc_word_target": arc_target,
        "today_words": today_words,
        "daily_progress_pct": min(100, round((today_words / max(1, daily_target)) * 100)),
        "current_streak": current_streak,
        "total_story_words": total_story_words,
        "arc_progress_pct": min(100, round((total_story_words / max(1, arc_target)) * 100)),
        "recent_logs": logs[:7],
    }


def update_writing_goals(
    conn: sqlite3.Connection,
    story_id: str,
    daily_word_target: int,
    arc_word_target: int,
) -> dict[str, Any]:
    conn.execute(
        """
        INSERT INTO writing_goals (story_id, daily_word_target, arc_word_target, updated_at)
        VALUES (?, ?, ?, datetime('now'))
        ON CONFLICT(story_id) DO UPDATE SET
            daily_word_target = excluded.daily_word_target,
            arc_word_target = excluded.arc_word_target,
            updated_at = datetime('now')
        """,
        (story_id, max(100, int(daily_word_target)), max(500, int(arc_word_target))),
    )
    conn.commit()
    return get_writing_goals(conn, story_id)


def log_writing_session(
    conn: sqlite3.Connection,
    story_id: str,
    words_written: int,
    log_date: str | None = None,
    note: str = "",
) -> dict[str, Any]:
    target_date = (log_date or date.today().isoformat()).strip()
    date.fromisoformat(target_date)
    clean_words = max(0, int(words_written))
    existing = conn.execute(
        "SELECT id, words_written FROM writing_logs WHERE story_id = ? AND log_date = ?",
        (story_id, target_date),
    ).fetchone()
    if existing:
        new_total = int(existing["words_written"]) + clean_words
        conn.execute(
            "UPDATE writing_logs SET words_written = ?, note = ? WHERE id = ?",
            (new_total, note.strip(), existing["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO writing_logs (id, story_id, log_date, words_written, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (_new_id("wlog"), story_id, target_date, clean_words, note.strip()),
        )
    conn.commit()
    return get_writing_goals(conn, story_id)
