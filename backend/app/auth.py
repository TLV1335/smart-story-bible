"""Xác thực một tài khoản tác giả bằng mật khẩu băm PBKDF2 và phiên cookie HttpOnly."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass

from fastapi import HTTPException, Request

SESSION_COOKIE_NAME = "ssb_session"
PBKDF2_ITERATIONS = 200_000


@dataclass(frozen=True)
class AuthConfig:
    username: str
    password_hash: str
    secret: str
    ttl_seconds: int
    cookie_secure: bool
    auth_required: bool

    @property
    def enabled(self) -> bool:
        return self.auth_required or bool(self.password_hash)


def hash_password(password: str) -> str:
    """Tạo chuỗi băm PBKDF2-SHA256 kèm muối ngẫu nhiên."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Đối chiếu mật khẩu với chuỗi băm PBKDF2-SHA256 theo thời gian hằng."""
    parts = stored_hash.strip().split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
    except ValueError:
        return False
    salt, expected_hex = parts[2], parts[3]
    if iterations < 10_000 or not salt or not expected_hex:
        return False
    computed_hex = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(computed_hex, expected_hex)


def load_auth_config(
    password_hash: str | None = None,
    secret: str | None = None,
    username: str | None = None,
    ttl_seconds: int | None = None,
    auth_required: bool | None = None,
) -> AuthConfig:
    resolved_hash = (
        password_hash
        if password_hash is not None
        else os.environ.get("STORY_BIBLE_PASSWORD_HASH", "").strip()
    )
    resolved_secret = (
        secret
        if secret is not None
        else os.environ.get("STORY_BIBLE_AUTH_SECRET", "").strip()
    )
    if not resolved_secret:
        resolved_secret = secrets.token_urlsafe(32)
    resolved_user = (
        username
        if username is not None
        else (os.environ.get("STORY_BIBLE_USERNAME", "tacgia").strip() or "tacgia")
    )
    if ttl_seconds is not None:
        resolved_ttl = ttl_seconds
    else:
        ttl_hours = int(os.environ.get("STORY_BIBLE_SESSION_TTL_HOURS", "24") or "24")
        resolved_ttl = max(60, ttl_hours * 3600)
    cookie_secure = os.environ.get("STORY_BIBLE_COOKIE_SECURE", "0") == "1"
    resolved_req = (
        auth_required
        if auth_required is not None
        else os.environ.get("STORY_BIBLE_AUTH_REQUIRED", "0") == "1"
    )
    return AuthConfig(
        username=resolved_user,
        password_hash=resolved_hash,
        secret=resolved_secret,
        ttl_seconds=resolved_ttl,
        cookie_secure=cookie_secure,
        auth_required=resolved_req,
    )


def create_session_token(config: AuthConfig, username: str, now: int | None = None) -> str:
    ts = int(time.time()) if now is None else int(now)
    payload = {"sub": username, "exp": ts + config.ttl_seconds}
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(config.secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(config: AuthConfig, token: str, now: int | None = None) -> str | None:
    if not token or "." not in token:
        return None
    b64, sig = token.split(".", 1)
    expected_sig = hmac.new(
        config.secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    padding = "=" * (-len(b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64 + padding).decode("utf-8"))
    except Exception:
        return None
    ts = int(time.time()) if now is None else int(now)
    if int(payload.get("exp", 0)) < ts:
        return None
    sub = str(payload.get("sub", ""))
    if not sub or not hmac.compare_digest(sub, config.username):
        return None
    return sub


def extract_token_from_request(request: Request) -> str:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return ""


def require_authenticated(request: Request) -> None:
    config: AuthConfig = request.app.state.auth_config
    if not config.enabled:
        return
    token = extract_token_from_request(request)
    if not verify_session_token(config, token):
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập bằng tài khoản tác giả để xem dữ liệu truyện.",
        )
