"""Sao lưu tự động kho truyện SQLite, xuất dữ kiện JSON và khôi phục vào vị trí riêng."""

from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_UPLOADED_BACKUP_BYTES = 100 * 1024 * 1024
SQLITE_MAGIC_HEADER = b"SQLite format 3\x00"


def _resolve_default_backup_root(db_path: Path) -> Path:
    parent_dir = db_path.parent
    grandparent = db_path.parents[1] if len(db_path.parents) > 1 else parent_dir
    if grandparent == Path("/") or parent_dir == Path("/tmp") or not os.access(grandparent, os.W_OK):
        return (parent_dir / "backups").resolve()
    return (grandparent / "backups").resolve()


def create_backup(
    db_path: Path | str,
    backup_root: Path | str | None = None,
    avatars_dir: Path | str | None = None,
) -> Path:
    """Tạo bản sao lưu an toàn (SQLite online backup + thư mục ảnh cục bộ) vào backups/<timestamp>/."""
    src_db = Path(db_path).resolve()
    if not src_db.is_file():
        raise FileNotFoundError("Không tìm thấy tệp cơ sở dữ liệu nguồn để sao lưu.")

    root = Path(backup_root).resolve() if backup_root else _resolve_default_backup_root(src_db)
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


def _inspect_sqlite_counts(db_file: Path) -> tuple[int, int]:
    """Kiểm tra tính toàn vẹn của tệp SQLite sao lưu và đếm số truyện, số chương."""
    try:
        conn = sqlite3.connect(f"file:{db_file.resolve()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise ValueError("Không mở được tệp cơ sở dữ liệu SQLite.") from exc
    try:
        check_row = conn.execute("PRAGMA quick_check").fetchone()
        if not check_row or str(check_row[0]).lower() != "ok":
            raise ValueError("Tệp SQLite bị hỏng hoặc không vượt qua kiểm tra toàn vẹn.")
        tables = {
            str(r[0])
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        story_count = (
            int(conn.execute("SELECT COUNT(*) FROM stories").fetchone()[0])
            if "stories" in tables
            else 0
        )
        chapter_count = (
            int(conn.execute("SELECT COUNT(*) FROM chapters").fetchone()[0])
            if "chapters" in tables
            else 0
        )
        return story_count, chapter_count
    except sqlite3.DatabaseError as exc:
        raise ValueError("Tệp sao lưu không phải cơ sở dữ liệu SQLite hợp lệ.") from exc
    finally:
        conn.close()


def restore_uploaded_backup_to_isolated_dir(
    filename: str,
    content: bytes,
    active_db_path: Path | str,
) -> dict[str, Any]:
    """Kiểm tra và giải nén tệp sao lưu tải lên vào thư mục thử nghiệm riêng, không ghi đè kho đang chạy."""
    clean_name = Path(filename or "backup.zip").name
    ext = Path(clean_name).suffix.lower()
    if ext not in {".zip", ".sqlite3", ".db"}:
        raise ValueError("Định dạng sao lưu không hợp lệ. Chỉ nhận .zip, .sqlite3 hoặc .db.")
    if not content:
        raise ValueError("Tệp sao lưu rỗng (0 byte).")
    if len(content) > MAX_UPLOADED_BACKUP_BYTES:
        raise ValueError("Tệp sao lưu vượt quá giới hạn 100 MB.")

    active_resolved = Path(active_db_path).resolve()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    dest_dir = (_resolve_default_backup_root(active_resolved) / f"restored-upload-{stamp}").resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    facts_files: list[str] = []
    restored_db_path: Path | None = None
    story_count = 0
    chapter_count = 0

    try:
        if ext in {".sqlite3", ".db"}:
            if not content.startswith(SQLITE_MAGIC_HEADER):
                raise ValueError("Tệp không có chữ ký SQLite hợp lệ.")
            target_db = (dest_dir / "story_bible.sqlite3").resolve()
            if target_db == active_resolved:
                raise ValueError("Không được khôi phục đè lên cơ sở dữ liệu đang sử dụng.")
            target_db.write_bytes(content)
            story_count, chapter_count = _inspect_sqlite_counts(target_db)
            restored_db_path = target_db
        else:
            try:
                zf = zipfile.ZipFile(io.BytesIO(content))
            except zipfile.BadZipFile as exc:
                raise ValueError("Tệp nén .zip bị hỏng hoặc không hợp lệ.") from exc
            with zf:
                members = [info for info in zf.infolist() if not info.is_dir()]
                if not members:
                    raise ValueError("Gói sao lưu .zip không chứa tệp nào.")
                for info in members:
                    member_path = Path(info.filename)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ValueError("Gói sao lưu .zip chứa đường dẫn không an toàn.")
                    target = (dest_dir / member_path).resolve()
                    if not target.is_relative_to(dest_dir) or target == active_resolved:
                        raise ValueError("Đường dẫn giải nén vượt ngoài thư mục thử nghiệm cho phép.")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(info, "r") as src, target.open("wb") as dst:
                        shutil.copyfileobj(src, dst)
                    if member_path.suffix.lower() in {".sqlite3", ".db"} and restored_db_path is None:
                        restored_db_path = target
                    elif member_path.suffix.lower() == ".json" and "facts" in member_path.parts:
                        facts_files.append(member_path.name)
            if restored_db_path is not None:
                story_count, chapter_count = _inspect_sqlite_counts(restored_db_path)
    except Exception:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise

    return {
        "restored_dir": str(dest_dir),
        "db_path": str(restored_db_path) if restored_db_path else "",
        "filename": clean_name,
        "size_bytes": len(content),
        "story_count": story_count,
        "chapter_count": chapter_count,
        "facts_files": facts_files,
    }
