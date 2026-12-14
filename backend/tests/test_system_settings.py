from pathlib import Path

from fastapi.testclient import TestClient

from app.auth import hash_password
from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path, str]:
    settings_file = tmp_path / "settings" / "system_settings.json"
    env_file = tmp_path / ".env"
    env_file.write_text("STORY_BIBLE_PORT=8000\n", encoding="utf-8")
    monkeypatch.setenv("STORY_BIBLE_SETTINGS_FILE", str(settings_file))
    monkeypatch.setenv("STORY_BIBLE_ENV_FILE", str(env_file))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg_config"))

    db_file = tmp_path / "storage_a" / "story_bible.sqlite3"
    db_file.parent.mkdir(parents=True, exist_ok=True)
    init_db(db_file)
    pw_hash = hash_password("mat-khau-thu")
    app = create_app(
        db_path=db_file,
        auth_password_hash=pw_hash,
        auth_secret="dummy_secret_for_test",
        auth_username="tacgia",
    )
    client = TestClient(app)
    assert client.get("/api/settings").status_code == 401
    login = client.post("/api/auth/login", json={"username": "tacgia", "password": "mat-khau-thu"})
    assert login.status_code == 200
    return client, db_file, pw_hash


def test_get_and_update_system_settings_hides_secrets(tmp_path: Path, monkeypatch) -> None:
    client, db_file, pw_hash = _make_client(tmp_path, monkeypatch)

    res = client.get("/api/settings")
    assert res.status_code == 200
    data = res.json()
    assert data["storage_dir"] == str(db_file.parent.resolve())
    assert data["password_configured"] is True
    assert data["auth_secret_configured"] is True
    # Không bao giờ trả về mật khẩu hay khóa bí mật
    raw_dump = res.text
    assert pw_hash not in raw_dump
    assert "mat-khau-thu" not in raw_dump
    assert "dummy_secret_for_test" not in raw_dump

    # Từ chối cổng hoặc đường hầm không hợp lệ
    bad_port = client.put("/api/settings", json={"server_port": 80})
    assert bad_port.status_code == 400
    bad_tunnel = client.put("/api/settings", json={"tunnel_url": "http://insecure.local"})
    assert bad_tunnel.status_code == 400

    # Cập nhật hợp lệ + bật tự khởi động (ghi unit vào XDG_CONFIG_HOME tạm)
    upd = client.put(
        "/api/settings",
        json={
            "server_port": 8080,
            "tunnel_url": "https://my-story.tailecc64a.ts.net",
            "local_backup_interval_minutes": 120,
            "default_clue_threshold": 14,
            "autostart_enabled": True,
        },
    )
    assert upd.status_code == 200
    upd_data = upd.json()
    assert upd_data["server_port"] == 8080
    assert upd_data["tunnel_url"] == "https://my-story.tailecc64a.ts.net"
    assert upd_data["local_backup_interval_minutes"] == 120
    assert upd_data["default_clue_threshold"] == 14
    unit_file = tmp_path / "xdg_config" / "systemd" / "user" / "smart-story-bible.service"
    assert unit_file.is_file()


def test_move_storage_directory_backs_up_and_keeps_data(tmp_path: Path, monkeypatch) -> None:
    client, _, _ = _make_client(tmp_path, monkeypatch)
    client.post("/api/stories/demo-seed")

    new_dir = tmp_path / "storage_b"
    new_dir.mkdir(parents=True, exist_ok=True)

    # Thiếu xác nhận -> 400
    no_confirm = client.post("/api/settings/storage-path", json={"new_dir": str(new_dir), "confirm_move": False})
    assert no_confirm.status_code == 400

    # Thư mục không tồn tại -> 404
    missing = client.post(
        "/api/settings/storage-path",
        json={"new_dir": str(tmp_path / "does_not_exist"), "confirm_move": True},
    )
    assert missing.status_code == 404

    # Chuyển hợp lệ -> sao lưu trước khi chuyển và dữ liệu vẫn đọc được ở kho mới
    moved = client.post("/api/settings/storage-path", json={"new_dir": str(new_dir), "confirm_move": True})
    assert moved.status_code == 200
    moved_data = moved.json()
    assert Path(moved_data["new_db_path"]).is_file()
    assert Path(moved_data["backup_dir"]).is_dir()

    stories = client.get("/api/stories")
    assert stories.status_code == 200
    assert len(stories.json()["stories"]) == 2
