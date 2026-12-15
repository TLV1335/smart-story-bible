from pathlib import Path

from fastapi.testclient import TestClient

from app.auth import create_session_token, hash_password
from app.db import init_db
from app.main import create_app

ROOT = Path(__file__).resolve().parent.parent.parent


def test_single_account_auth_protects_stories_and_enforces_expiry(tmp_path: Path) -> None:
    db_file = tmp_path / "auth.sqlite3"
    init_db(db_file)
    pw_hash = hash_password("mat-khau-thu-nghiem-123")
    app = create_app(
        db_path=db_file,
        auth_password_hash=pw_hash,
        auth_secret="test-signing-secret-0123456789abcdef",
        auth_username="tacgia",
        auth_ttl_seconds=3600,
    )
    client = TestClient(app)

    # 1. Chưa đăng nhập -> không đọc được dữ liệu truyện, /health vẫn mở
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/stories").status_code == 401
    assert client.post("/api/stories/demo-seed").status_code == 401

    # 2. Sai mật khẩu -> 401
    bad_login = client.post(
        "/api/auth/login",
        json={"username": "tacgia", "password": "sai-mat-khau"},
    )
    assert bad_login.status_code == 401
    assert client.get("/api/stories").status_code == 401

    # 3. Đăng nhập đúng -> nhận cookie HttpOnly và đọc được truyện
    ok_login = client.post(
        "/api/auth/login",
        json={"username": "tacgia", "password": "mat-khau-thu-nghiem-123"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["authenticated"] is True
    assert "ssb_session" in client.cookies

    assert client.post("/api/stories/demo-seed").status_code == 200
    stories_res = client.get("/api/stories")
    assert stories_res.status_code == 200
    assert len(stories_res.json()["stories"]) == 2

    # 4. Đăng xuất -> không còn quyền đọc dữ liệu
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/stories").status_code == 401

    # 5. Token hết hạn -> không cho phép đọc dữ liệu
    expired_token = create_session_token(app.state.auth_config, "tacgia", now=1)
    exp_res = client.get(
        "/api/stories",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_res.status_code == 401


def test_cors_allows_only_configured_vercel_origin(tmp_path: Path) -> None:
    db_file = tmp_path / "cors.sqlite3"
    init_db(db_file)
    app = create_app(
        db_path=db_file,
        auth_password_hash=hash_password("mat-khau-thu-nghiem-123"),
        auth_secret="test-signing-secret-0123456789abcdef",
        cors_origins=["https://smart-story-bible-demo.vercel.app"],
    )
    client = TestClient(app)

    allowed = client.get(
        "/api/auth/status",
        headers={"Origin": "https://smart-story-bible-demo.vercel.app"},
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "https://smart-story-bible-demo.vercel.app"

    blocked = client.get(
        "/api/auth/status",
        headers={"Origin": "https://other-untrusted.vercel.app"},
    )
    assert blocked.status_code == 200
    assert "access-control-allow-origin" not in blocked.headers


def test_env_example_has_no_real_secrets() -> None:
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "pbkdf2_sha256$" not in env_example
    for line in env_example.splitlines():
        if line.startswith(("STORY_BIBLE_PASSWORD_HASH=", "STORY_BIBLE_AUTH_SECRET=")):
            _, value = line.split("=", 1)
            assert value.strip() == ""


def test_change_password_validates_current_persists_hash_and_invalidates_old_sessions(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_file = tmp_path / "auth-change.sqlite3"
    init_db(db_file)
    temp_env = tmp_path / ".env"
    old_pw = "mat-khau-cu-gia-lap-123"
    new_pw = "mat-khau-moi-gia-lap-456"
    old_hash = hash_password(old_pw)
    temp_env.write_text(
        f"STORY_BIBLE_PASSWORD_HASH={old_hash}\nSTORY_BIBLE_AUTH_SECRET=old-secret\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("STORY_BIBLE_ENV_FILE", str(temp_env))

    app = create_app(
        db_path=db_file,
        auth_password_hash=old_hash,
        auth_secret="old-secret-0123456789abcdef",
        auth_username="tacgia",
        auth_ttl_seconds=3600,
    )
    client = TestClient(app)

    login_res = client.post("/api/auth/login", json={"username": "tacgia", "password": old_pw})
    assert login_res.status_code == 200
    old_session_token = create_session_token(app.state.auth_config, "tacgia")

    wrong_curr = client.post(
        "/api/auth/change-password",
        json={"current_password": "sai-mat-khau", "new_password": new_pw, "confirm_password": new_pw},
    )
    assert wrong_curr.status_code == 400

    too_short = client.post(
        "/api/auth/change-password",
        json={"current_password": old_pw, "new_password": "123", "confirm_password": "123"},
    )
    assert too_short.status_code == 400

    mismatch = client.post(
        "/api/auth/change-password",
        json={"current_password": old_pw, "new_password": new_pw, "confirm_password": "khong-khop-123"},
    )
    assert mismatch.status_code == 400

    ok_res = client.post(
        "/api/auth/change-password",
        json={"current_password": old_pw, "new_password": new_pw, "confirm_password": new_pw},
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["changed"] is True
    assert body["logged_out"] is True

    # Phiên cũ bị vô hiệu hóa ngay lập tức
    assert client.get("/api/stories").status_code == 401
    assert (
        client.get("/api/stories", headers={"Authorization": f"Bearer {old_session_token}"}).status_code
        == 401
    )

    # Mật khẩu cũ không đăng nhập được nữa, mật khẩu mới đăng nhập được
    assert client.post("/api/auth/login", json={"username": "tacgia", "password": old_pw}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "tacgia", "password": new_pw}).status_code == 200

    env_text = temp_env.read_text(encoding="utf-8")
    assert "pbkdf2_sha256$" in env_text
    assert old_pw not in env_text
    assert new_pw not in env_text
