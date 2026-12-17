import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path]:
    monkeypatch.setenv("STORY_BIBLE_AUTH_REQUIRED", "false")
    db_path = tmp_path / "private" / "story_bible.sqlite3"
    init_db(db_path)
    app = create_app(db_path=db_path)
    return TestClient(app), db_path


def test_restore_backup_file_sqlite_isolated(tmp_path: Path, monkeypatch) -> None:
    client, db_path = _make_client(tmp_path, monkeypatch)
    seed_res = client.post("/api/stories/demo-seed")
    assert seed_res.status_code == 200
    backup_res = client.post("/api/backup/run")
    assert backup_res.status_code == 200
    raw_sqlite = (Path(backup_res.json()["backup_dir"]) / "story_bible.sqlite3").read_bytes()

    # Tạo thêm truyện mới trên DB đang chạy để đảm bảo khôi phục thử không ghi đè DB hiện tại
    create_res = client.post("/api/stories", json={"title": "Truyện hiện tại không bị ghi đè"})
    assert create_res.status_code == 200

    res = client.post(
        "/api/backup/restore-file",
        files={"file": ("sao-luu.sqlite3", raw_sqlite, "application/octet-stream")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["story_count"] == 2
    assert body["chapter_count"] == 4
    assert Path(body["db_path"]).is_file()
    assert Path(body["db_path"]).resolve() != db_path.resolve()

    stories_now = client.get("/api/stories").json()["stories"]
    assert any(s["title"] == "Truyện hiện tại không bị ghi đè" for s in stories_now)


def test_restore_backup_file_zip_and_rejects_invalid_or_zipslip(tmp_path: Path, monkeypatch) -> None:
    client, db_path = _make_client(tmp_path, monkeypatch)
    assert client.post("/api/stories/demo-seed").status_code == 200
    backup_res = client.post("/api/backup/run")
    assert backup_res.status_code == 200
    raw_sqlite = (Path(backup_res.json()["backup_dir"]) / "story_bible.sqlite3").read_bytes()

    # Gói zip hợp lệ
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("story_bible.sqlite3", raw_sqlite)
        zf.writestr("facts/demo.json", '{"facts": []}')
    res = client.post(
        "/api/backup/restore-file",
        files={"file": ("backup-test.zip", buf.getvalue(), "application/zip")},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["story_count"] == 2
    assert data["chapter_count"] == 4
    assert data["facts_files"] == ["demo.json"]

    # Gói zip chứa đường dẫn nguy hiểm (zip-slip) -> bị chặn 400
    bad_zip = io.BytesIO()
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("../evil.txt", "boom")
    bad_res = client.post(
        "/api/backup/restore-file",
        files={"file": ("bad.zip", bad_zip.getvalue(), "application/zip")},
    )
    assert bad_res.status_code == 400

    # Định dạng sai / sqlite hỏng -> 400 rõ ràng
    wrong_res = client.post(
        "/api/backup/restore-file",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert wrong_res.status_code == 400
    corrupt_res = client.post(
        "/api/backup/restore-file",
        files={"file": ("corrupt.sqlite3", b"not-a-sqlite-file", "application/octet-stream")},
    )
    assert corrupt_res.status_code == 400
