"""Sao lưu tự động kho truyện SQLite, xuất dữ kiện JSON và khôi phục vào vị trí riêng."""

from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def create_backup(
    db_path: Path | str,
    backup_root: Path | str | None = None,
    avatars_dir: Path | str | None = None,
) -> Path:
    """Tạo bản sao lưu an toàn (SQLite online backup + thư mục ảnh cục bộ) vào backups/<timestamp>/."""
    src_db = Path(db_path).resolve()
    if not src_db.is_file():
        raise FileNotFoundError("Không tìm thấy tệp cơ sở dữ liệu nguồn để sao lưu.")

    root = Path(backup_root).resolve() if backup_root else src_db.parents[1] / "backups"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    dest_dir = root / f"backup-{stamp}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_db = dest_dir / src_db.name

    src_conn = sqlite3.connect(src_db)
    dst_conn = sqlite3.connect(dest_db)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    resolved_avatars = Path(avatars_dir).resolve() if avatars_dir else src_db.parent / "avatars"
    if resolved_avatars.is_dir():
        shutil.copytree(resolved_avatars, dest_dir / "avatars", dirs_exist_ok=True)

    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "db_filename": src_db.name,
        "has_avatars": (dest_dir / "avatars").is_dir(),
    }
    (dest_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return dest_dir


def restore_backup_to_isolated_dir(
    backup_dir: Path | str,
    target_dir: Path | str,
    *,
    active_db_path: Path | str | None = None,
) -> Path:
    """Khôi phục bản sao lưu vào một thư mục riêng, tuyệt đối không ghi đè kho đang sử dụng."""
    src_dir = Path(backup_dir).resolve()
    manifest_path = src_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("Thư mục sao lưu không hợp lệ (thiếu manifest.json).")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    db_name = str(manifest["db_filename"])
    src_db = src_dir / db_name
    if not src_db.is_file():
        raise FileNotFoundError("Thiếu tệp cơ sở dữ liệu trong bản sao lưu.")

    dest_dir = Path(target_dir).resolve()
    dest_db = dest_dir / db_name
    if active_db_path is not None and dest_db == Path(active_db_path).resolve():
        raise ValueError("Không được khôi phục đè lên cơ sở dữ liệu đang sử dụng.")

    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_db, dest_db)
    if (src_dir / "avatars").is_dir():
        shutil.copytree(src_dir / "avatars", dest_dir / "avatars", dirs_exist_ok=True)
    return dest_db


def export_story_facts_json(conn: sqlite3.Connection, story_id: str) -> dict[str, Any]:
    """Xuất dữ kiện và bằng chứng của đúng một truyện ra cấu trúc JSON."""
    story_row = conn.execute(
        "SELECT id, title, author, clue_threshold FROM stories WHERE id = ?",
        (story_id,),
    ).fetchone()
    if story_row is None:
        raise LookupError("Không tìm thấy truyện được chọn.")
    story: dict[str, Any] = dict(story_row)

    fact_rows = conn.execute(
        """
        SELECT
            f.id,
            f.subject_name,
            f.predicate,
            f.object_name,
            f.start_chapter,
            f.end_chapter,
            f.scene_context,
            f.certainty,
            f.review_status,
            e.chapter_id,
            c.number AS chapter_number,
            c.title AS chapter_title,
            e.paragraph_id,
            p.position AS paragraph_position,
            e.quote_text,
            e.status AS evidence_status
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND e.story_id = ? AND c.story_id = ?
        ORDER BY f.start_chapter ASC, f.created_at ASC
        """,
        (story_id, story_id, story_id),
    ).fetchall()

    facts_out: list[dict[str, Any]] = []
    for row in fact_rows:
        fdata: dict[str, Any] = dict(row)
        facts_out.append(
            {
                "id": str(fdata["id"]),
                "subject": str(fdata["subject_name"]),
                "relation": str(fdata["predicate"]),
                "object": str(fdata["object_name"]),
                "start_chapter": int(fdata["start_chapter"]),
                "end_chapter": int(fdata["end_chapter"]) if fdata["end_chapter"] is not None else None,
                "scene_context": str(fdata["scene_context"]),
                "certainty": str(fdata["certainty"]),
                "review_status": str(fdata["review_status"]),
                "evidence": {
                    "chapter_id": str(fdata["chapter_id"]),
                    "chapter_number": int(fdata["chapter_number"]),
                    "chapter_title": str(fdata["chapter_title"]),
                    "paragraph_id": str(fdata["paragraph_id"]) if fdata["paragraph_id"] else None,
                    "paragraph_position": int(fdata["paragraph_position"])
                    if fdata["paragraph_position"] is not None
                    else None,
                    "quote_text": str(fdata["quote_text"]),
                    "status": str(fdata["evidence_status"]),
                },
            }
        )

    return {
        "story": {
            "id": str(story["id"]),
            "title": str(story["title"]),
            "author": str(story["author"]),
            "clue_threshold": int(story["clue_threshold"]),
        },
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "facts_count": len(facts_out),
        "facts": facts_out,
    }
