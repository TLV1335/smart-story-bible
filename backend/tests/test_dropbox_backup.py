import json
from pathlib import Path

from fastapi.testclient import TestClient

from app import dropbox_backup
from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> tuple[TestClient, Path]:
    db_file = tmp_path / "data" / "story_bible.sqlite3"
    db_file.parent.mkdir(parents=True, exist_ok=True)
    init_db(db_file)
    app = create_app(db_path=db_file, auth_required=False)
    return TestClient(app), db_file


def test_dropbox_oauth_backup_list_and_isolated_restore(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DROPBOX_APP_KEY", "test_app_key_123")
    client, db_file = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    # 1. Trạng thái ban đầu: đã cấu hình key, chưa kết nối
    st0 = client.get("/api/backup/dropbox/status")
    assert st0.status_code == 200
    assert st0.json()["configured"] is True
    assert st0.json()["connected"] is False

    # 2. Lấy auth-url PKCE
    auth_res = client.get("/api/backup/dropbox/auth-url")
    assert auth_res.status_code == 200
    auth_data = auth_res.json()
    assert "code_challenge=" in auth_data["auth_url"]
    state = auth_data["state"]

    uploaded_store: dict[str, bytes] = {}

    def fake_http_request(url: str, *, method: str = "POST", headers=None, body: bytes | None = None):
        if url == dropbox_backup.DROPBOX_TOKEN_URL:
            return 200, json.dumps(
                {
                    "access_token": "fake_access_tok",
                    "refresh_token": "fake_refresh_tok",
                    "expires_in": 14400,
                }
            ).encode("utf-8")
        if url == dropbox_backup.DROPBOX_ACCOUNT_URL:
            return 200, json.dumps(
                {
                    "name": {"display_name": "Tác giả Test"},
                    "email": "tacgia@example.com",
                }
            ).encode("utf-8")
        if url == dropbox_backup.DROPBOX_UPLOAD_URL:
            arg = json.loads((headers or {})["Dropbox-API-Arg"])
            path = arg["path"]
            uploaded_store[path] = body or b""
            return 200, json.dumps({"path_display": path}).encode("utf-8")
        if url == dropbox_backup.DROPBOX_LIST_FOLDER_URL:
            entries = [
                {
                    ".tag": "file",
                    "name": Path(p).name,
                    "path_display": p,
                    "size": len(content),
                    "server_modified": "2026-12-14T13:00:00Z",
                }
                for p, content in uploaded_store.items()
            ]
            return 200, json.dumps({"entries": entries}).encode("utf-8")
        if url == dropbox_backup.DROPBOX_DOWNLOAD_URL:
            arg = json.loads((headers or {})["Dropbox-API-Arg"])
            path = arg["path"]
            return 200, uploaded_store[path]
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(dropbox_backup, "_http_request", fake_http_request)

    # 3. Đổi mã xác thực lấy token (lưu ngoài Git cạnh db_file)
    ex_res = client.post("/api/backup/dropbox/exchange", json={"code": "auth_code_abc", "state": state})
    assert ex_res.status_code == 200
    assert ex_res.json()["connected"] is True
    assert ex_res.json()["account_name"] == "Tác giả Test"
    assert (db_file.parent / "dropbox_tokens.json").is_file()

    # 4. Sao lưu ngay lên Dropbox
    run_res = client.post("/api/backup/dropbox/run")
    assert run_res.status_code == 200
    run_data = run_res.json()
    assert run_data["status"] == "success"
    assert run_data["dropbox_path"].startswith("/SmartStoryBible/smart-story-bible-backup-")
    assert run_data["size_bytes"] > 0

    st1 = client.get("/api/backup/dropbox/status")
    assert st1.json()["last_backup_status"] == "success"
    assert st1.json()["last_backup_file"] == run_data["dropbox_path"]

    # 5. Liệt kê bản sao trên Dropbox
    list_res = client.get("/api/backup/dropbox/list")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # 6. Khôi phục vào thư mục thử nghiệm riêng, không ghi đè kho đang chạy
    restore_res = client.post(
        "/api/backup/dropbox/restore-test",
        json={"dropbox_path": run_data["dropbox_path"]},
    )
    assert restore_res.status_code == 200
    restore_data = restore_res.json()
    restored_db = Path(restore_data["db_path"])
    assert restored_db.is_file()
    assert restored_db.resolve() != db_file.resolve()
    assert "mau-giang-ho.json" in restore_data["facts_files"]

    # 7. Lịch tự động & ngắt kết nối
    sched_res = client.post("/api/backup/dropbox/schedule", json={"interval_minutes": 60})
    assert sched_res.status_code == 200
    assert sched_res.json()["auto_interval_minutes"] == 60

    disc_res = client.post("/api/backup/dropbox/disconnect")
    assert disc_res.status_code == 200
    assert disc_res.json()["connected"] is False
    assert not (db_file.parent / "dropbox_tokens.json").exists()
