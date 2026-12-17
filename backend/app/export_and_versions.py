"""Xuất toàn văn & sổ tay ra Markdown/Word (.docx), chụp phiên bản, xem khác biệt và quay lui (#83)."""

from __future__ import annotations

import io
import json
import sqlite3
import uuid
from typing import Any

from docx import Document

from app.repositories import list_clues, list_review_queue, story_exists
from app.schemas import StorySnapshotDiffResponse, StorySnapshotItem, StorySnapshotRollbackResponse
from app.text_processing import normalize_chapter_title


def export_story_bundle(conn: sqlite3.Connection, story_id: str, fmt: str = "md") -> tuple[bytes, str, str]:
    story_row = conn.execute("SELECT id, title, author FROM stories WHERE id = ?", (story_id,)).fetchone()
    if story_row is None:
        raise LookupError("Không tìm thấy truyện được chọn.")
    sdata = dict(story_row)

    chapters = conn.execute(
        "SELECT number, title, raw_text FROM chapters WHERE story_id = ? ORDER BY number ASC",
        (story_id,),
    ).fetchall()
    chars = conn.execute(
        "SELECT primary_name, faction, life_status FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC",
        (story_id,),
    ).fetchall()
    facts = list_review_queue(conn, story_id, "approved")
    clues = list_clues(conn, story_id)

    clean_fmt = fmt.strip().lower()
    if clean_fmt == "docx":
        doc = Document()
        doc.add_heading(str(sdata["title"]), level=0)
        if sdata.get("author"):
            doc.add_paragraph(f"Tác giả: {sdata['author']}")
        doc.add_heading("1. Sổ tay nhân vật", level=1)
        for c in chars:
            cd = dict(c)
            doc.add_paragraph(f"- {cd['primary_name']} ({cd['life_status']}, phe: {cd['faction'] or 'chưa rõ'})")
        doc.add_heading("2. Dữ kiện đã duyệt", level=1)
        for f in facts:
            doc.add_paragraph(f"- Ch.{f.start_chapter}: {f.subject} {f.relation} {f.object} — \"{f.quote_text}\"")
        doc.add_heading("3. Manh mối", level=1)
        for cl in clues:
            doc.add_paragraph(f"- [{cl.status}] {cl.content}")
        doc.add_heading("4. Toàn văn chương", level=1)
        for ch in chapters:
            chd = dict(ch)
            doc.add_heading(normalize_chapter_title(int(chd["number"]), str(chd["title"])), level=2)
            for para in str(chd["raw_text"]).split("\n\n"):
                if para.strip():
                    doc.add_paragraph(para.strip())
        buf = io.BytesIO()
        doc.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{story_id}.docx",
        )

    lines = [f"# {sdata['title']}", ""]
    if sdata.get("author"):
        lines.append(f"**Tác giả:** {sdata['author']}")
        lines.append("")
    lines.append("## 1. Sổ tay nhân vật")
    for c in chars:
        cd = dict(c)
        lines.append(f"- **{cd['primary_name']}** ({cd['life_status']}, phe: {cd['faction'] or 'chưa rõ'})")
    lines.append("")
    lines.append("## 2. Dữ kiện đã duyệt")
    for f in facts:
        lines.append(f"- Ch.{f.start_chapter}: {f.subject} {f.relation} {f.object} — *\"{f.quote_text}\"*")
    lines.append("")
    lines.append("## 3. Manh mối")
    for cl in clues:
        lines.append(f"- [{cl.status}] {cl.content}")
    lines.append("")
    lines.append("## 4. Toàn văn chương")
    for ch in chapters:
        chd = dict(ch)
        lines.append(f"### {normalize_chapter_title(int(chd['number']), str(chd['title']))}")
        lines.append(str(chd["raw_text"]))
        lines.append("")

    return "\n".join(lines).encode("utf-8"), "text/markdown; charset=utf-8", f"{story_id}.md"


def _capture_snapshot_dict(conn: sqlite3.Connection, story_id: str) -> dict[str, Any]:
    chapters = [
        dict(r)
        for r in conn.execute(
            "SELECT id, number, title, raw_text, content_hash, status FROM chapters WHERE story_id = ? ORDER BY number ASC",
            (story_id,),
        ).fetchall()
    ]
    facts = [
        dict(r)
        for r in conn.execute(
            """
            SELECT id, subject_name, predicate, object_name, start_chapter, end_chapter,
                   scene_context, certainty, review_status, fact_tier, importance_level,
                   is_clue, clue_content, clue_thread_id, watch_status, location_name,
                   is_tier_pinned, evidence_type, world_truth, character_knowledge_note,
                   reader_seen_note, reader_seen_chapter, tang, thao_tac, xac_thuc,
                   do_tin, ly_do, truoc, sau, lien_quan, client_key, nguon,
                   nguoi_cung_cap, chu_the, evidence_id
            FROM facts WHERE story_id = ?
            """,
            (story_id,),
        ).fetchall()
    ]
    clues = [
        dict(r)
        for r in conn.execute(
            """
            SELECT id, content, planted_chapter, resolved_chapter, status, chapter_id,
                   paragraph_id, paragraph_position, quote_text, thread_id, due_chapter,
                   postpone_reason, source_fact_id, is_explicit, origin, clue_key
            FROM clues WHERE story_id = ?
            """,
            (story_id,),
        ).fetchall()
    ]
    fact_links = [
        dict(r)
        for r in conn.execute(
            "SELECT id, fact_id, linked_fact_id, link_reason FROM fact_links WHERE story_id = ?",
            (story_id,),
        ).fetchall()
    ]
    return {"chapters": chapters, "facts": facts, "clues": clues, "fact_links": fact_links}


def create_story_snapshot(conn: sqlite3.Connection, story_id: str, label: str = "") -> StorySnapshotItem:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    sid = str(uuid.uuid4())
    clean_label = label.strip() or "Bản chụp thủ công"
    snap_json = json.dumps(_capture_snapshot_dict(conn, story_id), ensure_ascii=False)
    with conn:
        conn.execute(
            "INSERT INTO story_snapshots (id, story_id, label, snapshot_json) VALUES (?, ?, ?, ?)",
            (sid, story_id, clean_label, snap_json),
        )
    row = conn.execute(
        "SELECT id, story_id, label, created_at FROM story_snapshots WHERE id = ?",
        (sid,),
    ).fetchone()
    assert row is not None
    return StorySnapshotItem(**dict(row))


def list_story_snapshots(conn: sqlite3.Connection, story_id: str) -> list[StorySnapshotItem]:
    if not story_exists(conn, story_id):
        raise LookupError("Không tìm thấy truyện được chọn.")
    rows = conn.execute(
        "SELECT id, story_id, label, created_at FROM story_snapshots WHERE story_id = ? ORDER BY created_at DESC, rowid DESC",
        (story_id,),
    ).fetchall()
    return [StorySnapshotItem(**dict(r)) for r in rows]


def diff_story_snapshot(
    conn: sqlite3.Connection,
    story_id: str,
    snapshot_id: str,
) -> StorySnapshotDiffResponse | None:
    row = conn.execute(
        "SELECT snapshot_json FROM story_snapshots WHERE id = ? AND story_id = ?",
        (snapshot_id, story_id),
    ).fetchone()
    if row is None:
        return None
    old_snap = json.loads(str(dict(row)["snapshot_json"]))
    cur_snap = _capture_snapshot_dict(conn, story_id)

    old_chaps = {int(c["number"]): c["content_hash"] for c in old_snap.get("chapters", [])}
    cur_chaps = {int(c["number"]): c["content_hash"] for c in cur_snap.get("chapters", [])}

    added = sorted(n for n in cur_chaps if n not in old_chaps)
    removed = sorted(n for n in old_chaps if n not in cur_chaps)
    changed = sorted(n for n in cur_chaps if n in old_chaps and cur_chaps[n] != old_chaps[n])

    return StorySnapshotDiffResponse(
        snapshot_id=snapshot_id,
        chapters_added=added,
        chapters_removed=removed,
        chapters_changed=changed,
        facts_diff_count=abs(len(cur_snap.get("facts", [])) - len(old_snap.get("facts", []))),
        clues_diff_count=abs(len(cur_snap.get("clues", [])) - len(old_snap.get("clues", []))),
    )


def rollback_story_snapshot(
    conn: sqlite3.Connection,
    story_id: str,
    snapshot_id: str,
) -> StorySnapshotRollbackResponse | None:
    row = conn.execute(
        "SELECT snapshot_json FROM story_snapshots WHERE id = ? AND story_id = ?",
        (snapshot_id, story_id),
    ).fetchone()
    if row is None:
        return None
    create_story_snapshot(conn, story_id, "Tự động chụp trước khi quay lui")
    snap = json.loads(str(dict(row)["snapshot_json"]))

    chapters = snap.get("chapters", [])
    facts = snap.get("facts", [])
    clues = snap.get("clues", [])
    fact_links = snap.get("fact_links", [])

    with conn:
        conn.execute("DELETE FROM chapters WHERE story_id = ?", (story_id,))
        for ch in chapters:
            conn.execute(
                "INSERT INTO chapters (id, story_id, number, title, raw_text, content_hash, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (ch["id"], story_id, ch["number"], ch["title"], ch["raw_text"], ch["content_hash"], ch["status"]),
            )
        conn.execute("DELETE FROM clues WHERE story_id = ?", (story_id,))
        for cl in clues:
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, resolved_chapter, status,
                    chapter_id, paragraph_id, paragraph_position, quote_text, thread_id,
                    due_chapter, postpone_reason, source_fact_id, is_explicit, origin, clue_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cl["id"],
                    story_id,
                    cl["content"],
                    cl.get("planted_chapter"),
                    cl.get("resolved_chapter"),
                    cl["status"],
                    cl.get("chapter_id"),
                    cl.get("paragraph_id"),
                    cl.get("paragraph_position"),
                    cl.get("quote_text", ""),
                    cl.get("thread_id", ""),
                    cl.get("due_chapter"),
                    cl.get("postpone_reason", ""),
                    cl.get("source_fact_id"),
                    int(cl.get("is_explicit", 1)),
                    str(cl.get("origin") or ("explicit_fact" if cl.get("source_fact_id") else "manual")),
                    str(cl.get("clue_key") or ""),
                ),
            )
        conn.execute("DELETE FROM facts WHERE story_id = ?", (story_id,))
        for f in facts:
            conn.execute(
                """
                INSERT INTO facts (
                    id, story_id, subject_name, predicate, object_name, start_chapter,
                    end_chapter, scene_context, certainty, review_status, fact_tier,
                    importance_level, is_clue, clue_content, clue_thread_id, watch_status,
                    location_name, is_tier_pinned, evidence_type, world_truth,
                    character_knowledge_note, reader_seen_note, reader_seen_chapter,
                    tang, thao_tac, xac_thuc, do_tin, ly_do, truoc, sau, lien_quan,
                    client_key, nguon, nguoi_cung_cap, chu_the, evidence_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["id"],
                    story_id,
                    f["subject_name"],
                    f["predicate"],
                    f["object_name"],
                    f["start_chapter"],
                    f.get("end_chapter"),
                    f.get("scene_context", "main"),
                    f.get("certainty", "confirmed"),
                    f.get("review_status", "approved"),
                    f.get("fact_tier", "core"),
                    f.get("importance_level", "important"),
                    int(f.get("is_clue", 0)),
                    f.get("clue_content", ""),
                    f.get("clue_thread_id", ""),
                    f.get("watch_status", "none"),
                    f.get("location_name", ""),
                    int(f.get("is_tier_pinned", 0)),
                    f.get("evidence_type", "narrator"),
                    f.get("world_truth", ""),
                    f.get("character_knowledge_note", ""),
                    f.get("reader_seen_note", ""),
                    f.get("reader_seen_chapter"),
                    str(f.get("tang") or ""),
                    str(f.get("thao_tac") or ""),
                    str(f.get("xac_thuc") or ""),
                    str(f.get("do_tin") or ""),
                    str(f.get("ly_do") or ""),
                    f.get("truoc"),
                    f.get("sau"),
                    str(f.get("lien_quan") or "[]"),
                    str(f.get("client_key") or ""),
                    str(f.get("nguon") or ""),
                    f.get("nguoi_cung_cap"),
                    str(f.get("chu_the") or "[]"),
                    f["evidence_id"],
                ),
            )

        conn.execute("DELETE FROM fact_links WHERE story_id = ?", (story_id,))
        for link in fact_links:
            conn.execute(
                """
                INSERT OR IGNORE INTO fact_links
                    (id, story_id, fact_id, linked_fact_id, link_reason)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    link["id"],
                    story_id,
                    link["fact_id"],
                    link["linked_fact_id"],
                    link.get("link_reason", ""),
                ),
            )

    return StorySnapshotRollbackResponse(
        snapshot_id=snapshot_id,
        restored_chapters=len(chapters),
        restored_facts=len(facts),
        restored_clues=len(clues),
    )
