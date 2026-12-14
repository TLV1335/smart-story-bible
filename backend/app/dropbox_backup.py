"""Sao lưu và khôi phục bản sao kho truyện lên Dropbox (OAuth2 PKCE, không lưu mật khẩu)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .backup import create_backup, export_story_facts_json, restore_backup_to_isolated_dir
from .db import get_connection

DROPBOX_AUTH_URL = "https://www.dropbox.com/oauth2/authorize"
DROPBOX_TOKEN_URL = "https://api.dropboxapi.com/oauth2/token"
DROPBOX_ACCOUNT_URL = "https://api.dropboxapi.com/2/users/get_current_account"
DROPBOX_LIST_FOLDER_URL = "https://api.dropboxapi.com/2/files/list_folder"
DROPBOX_UPLOAD_URL = "https://content.dropboxapi.com/2/files/upload"
DROPBOX_DOWNLOAD_URL = "https://content.dropboxapi.com/2/files/download"
DROPBOX_APP_FOLDER = "/SmartStoryBible"

# Lưu cặp (state -> {code_verifier, redirect_uri, created_at}) trong bộ nhớ tiến trình
_PENDING_PKCE: dict[str, dict[str, str]] = {}


def _token_file_path(db_path: Path | str) -> Path:
    return Path(db_path).resolve().parent / "dropbox_tokens.json"


def _state_file_path(db_path: Path | str) -> Path:
    return Path(db_path).resolve().parent / "dropbox_state.json"


def _load_json_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_private_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def get_dropbox_app_key() -> str:
    return os.environ.get("DROPBOX_APP_KEY", "").strip()


def _http_request(
    url: str,
    *,
    method: str = "POST",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
) -> tuple[int, bytes]:
    if not url.startswith("https://"):
        raise ValueError("Chỉ chấp nhận kết nối HTTPS tới Dropbox.")
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Dropbox trả về lỗi HTTP {exc.code}: {detail[:300]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Không kết nối được tới Dropbox: {exc.reason}") from exc


def build_dropbox_auth_url(redirect_uri: str | None = None) -> dict[str, str]:
    app_key = get_dropbox_app_key()
    if not app_key:
        raise ValueError("Chưa cấu hình DROPBOX_APP_KEY trong biến môi trường máy nhà.")

    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

    params: dict[str, str] = {
        "client_id": app_key,
        "response_type": "code",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "token_access_type": "offline",
        "state": state,
    }
    clean_redirect = (redirect_uri or os.environ.get("DROPBOX_REDIRECT_URI", "")).strip()
    if clean_redirect:
        params["redirect_uri"] = clean_redirect

    _PENDING_PKCE[state] = {
        "code_verifier": verifier,
        "redirect_uri": clean_redirect,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if len(_PENDING_PKCE) > 32:
        oldest_key = next(iter(_PENDING_PKCE))
        _PENDING_PKCE.pop(oldest_key, None)

    return {
        "auth_url": f"{DROPBOX_AUTH_URL}?{urllib.parse.urlencode(params)}",
        "state": state,
        "redirect_uri": clean_redirect,
    }


def _fetch_account_profile(access_token: str) -> dict[str, str]:
    try:
        _, raw = _http_request(
            DROPBOX_ACCOUNT_URL,
            method="POST",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            body=b"null",
        )
        data = json.loads(raw.decode("utf-8"))
        name_obj = data.get("name") or {}
        return {
            "account_name": str(name_obj.get("display_name") or ""),
            "account_email": str(data.get("email") or ""),
        }
    except Exception:
        return {"account_name": "", "account_email": ""}


def exchange_dropbox_code(db_path: Path | str, code: str, state: str) -> dict[str, Any]:
    app_key = get_dropbox_app_key()
    if not app_key:
        raise ValueError("Chưa cấu hình DROPBOX_APP_KEY trong biến môi trường máy nhà.")
    pkce = _PENDING_PKCE.pop(state, None)
    if pkce is None:
        raise ValueError("Phiên xác thực Dropbox không hợp lệ hoặc đã hết hạn. Vui lòng bấm kết nối lại.")

    form: dict[str, str] = {
        "code": code.strip(),
        "grant_type": "authorization_code",
        "client_id": app_key,
        "code_verifier": pkce["code_verifier"],
    }
    if pkce.get("redirect_uri"):
        form["redirect_uri"] = pkce["redirect_uri"]

    encoded = urllib.parse.urlencode(form).encode("ascii")
    _, raw = _http_request(
        DROPBOX_TOKEN_URL,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=encoded,
    )
    token_data = json.loads(raw.decode("utf-8"))
    access_token = str(token_data.get("access_token") or "")
    if not access_token:
        raise RuntimeError("Dropbox không trả về access_token hợp lệ.")

    expires_in = int(token_data.get("expires_in") or 14400)
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in - 60))).isoformat()
    profile = _fetch_account_profile(access_token)
    saved = {
        "access_token": access_token,
        "refresh_token": str(token_data.get("refresh_token") or ""),
        "expires_at": expires_at,
        "account_name": profile["account_name"],
        "account_email": profile["account_email"],
        "connected_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_private_json(_token_file_path(db_path), saved)
    return get_dropbox_status(db_path)


def _refresh_access_token(db_path: Path | str, tokens: dict[str, Any]) -> str:
    refresh_token = str(tokens.get("refresh_token") or "")
    app_key = get_dropbox_app_key()
    if not refresh_token or not app_key:
        raise RuntimeError("Phiên Dropbox đã hết hạn, vui lòng kết nối lại.")

    encoded = urllib.parse.urlencode(
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": app_key,
        }
    ).encode("ascii")
    _, raw = _http_request(
        DROPBOX_TOKEN_URL,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=encoded,
    )
    refreshed = json.loads(raw.decode("utf-8"))
    new_access = str(refreshed.get("access_token") or "")
    if not new_access:
        raise RuntimeError("Không làm mới được khóa truy cập Dropbox.")

    expires_in = int(refreshed.get("expires_in") or 14400)
    tokens["access_token"] = new_access
    tokens["expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in - 60))).isoformat()
    _write_private_json(_token_file_path(db_path), tokens)
    return new_access


def _get_valid_access_token(db_path: Path | str) -> str:
    tokens = _load_json_file(_token_file_path(db_path))
    access_token = str(tokens.get("access_token") or "")
    if not access_token:
        raise ValueError("Chưa kết nối tài khoản Dropbox.")

    expires_at_raw = str(tokens.get("expires_at") or "")
    if expires_at_raw:
        try:
            expires_at = datetime.fromisoformat(expires_at_raw)
            if datetime.now(timezone.utc) >= expires_at and tokens.get("refresh_token"):
                return _refresh_access_token(db_path, tokens)
        except ValueError:
            pass
    return access_token


def disconnect_dropbox(db_path: Path | str) -> dict[str, Any]:
    token_path = _token_file_path(db_path)
    if token_path.is_file():
        token_path.unlink()
    return get_dropbox_status(db_path)


def get_dropbox_status(db_path: Path | str) -> dict[str, Any]:
    tokens = _load_json_file(_token_file_path(db_path))
    state = _load_json_file(_state_file_path(db_path))
    connected = bool(tokens.get("access_token"))
    return {
        "configured": bool(get_dropbox_app_key()),
        "connected": connected,
        "account_name": str(tokens.get("account_name") or "") if connected else "",
        "account_email": str(tokens.get("account_email") or "") if connected else "",
        "app_folder": DROPBOX_APP_FOLDER,
        "last_backup_at": state.get("last_backup_at"),
        "last_backup_file": state.get("last_backup_file"),
        "last_backup_status": state.get("last_backup_status") or "never",
        "last_error": state.get("last_error"),
        "auto_interval_minutes": int(state.get("auto_interval_minutes") or 0),
    }


def update_dropbox_schedule(db_path: Path | str, interval_minutes: int) -> dict[str, Any]:
    if interval_minutes < 0:
        raise ValueError("Chu kỳ sao lưu không hợp lệ.")
    state = _load_json_file(_state_file_path(db_path))
    state["auto_interval_minutes"] = int(interval_minutes)
    _write_private_json(_state_file_path(db_path), state)
    return get_dropbox_status(db_path)


def _package_backup_zip(db_path: Path | str) -> tuple[str, bytes]:
    resolved_db = Path(db_path).resolve()
    backup_dir = create_backup(resolved_db)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    zip_name = f"smart-story-bible-backup-{stamp}.zip"

    # Xuất dữ kiện JSON cho mọi truyện hiện có vào thư mục tạm của gói sao lưu
    conn = get_connection(resolved_db)
    try:
        story_rows = conn.execute("SELECT id FROM stories ORDER BY id ASC").fetchall()
        facts_dir = backup_dir / "facts_export"
        facts_dir.mkdir(parents=True, exist_ok=True)
        for row in story_rows:
            sid = str(row["id"])
            exported = export_story_facts_json(conn, sid)
            (facts_dir / f"{sid}.json").write_text(
                json.dumps(exported, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
    finally:
        conn.close()

    with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
        with zipfile.ZipFile(tmp.name, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(backup_dir.rglob("*")):
                if item.is_file():
                    zf.write(item, arcname=item.relative_to(backup_dir).as_posix())
        return zip_name, Path(tmp.name).read_bytes()


def run_dropbox_backup(db_path: Path | str) -> dict[str, Any]:
    state_path = _state_file_path(db_path)
    state = _load_json_file(state_path)
    try:
        access_token = _get_valid_access_token(db_path)
        zip_name, zip_bytes = _package_backup_zip(db_path)
        dropbox_path = f"{DROPBOX_APP_FOLDER}/{zip_name}"
        api_arg = json.dumps(
            {
                "path": dropbox_path,
                "mode": "add",
                "autorename": True,
                "mute": True,
            },
            ensure_ascii=True,
        )
        _, raw = _http_request(
            DROPBOX_UPLOAD_URL,
            method="POST",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Dropbox-API-Arg": api_arg,
                "Content-Type": "application/octet-stream",
            },
            body=zip_bytes,
        )
        uploaded = json.loads(raw.decode("utf-8"))
        now_iso = datetime.now(timezone.utc).isoformat()
        state.update(
            {
                "last_backup_at": now_iso,
                "last_backup_file": str(uploaded.get("path_display") or dropbox_path),
                "last_backup_status": "success",
                "last_error": None,
            }
        )
        _write_private_json(state_path, state)
        return {
            "status": "success",
            "dropbox_path": state["last_backup_file"],
            "size_bytes": len(zip_bytes),
            "created_at": now_iso,
        }
    except Exception as exc:
        state.update(
            {
                "last_backup_status": "error",
                "last_error": str(exc),
            }
        )
        _write_private_json(state_path, state)
        raise


def list_dropbox_backups(db_path: Path | str) -> list[dict[str, Any]]:
    access_token = _get_valid_access_token(db_path)
    payload = json.dumps({"path": DROPBOX_APP_FOLDER, "recursive": False}).encode("utf-8")
    try:
        _, raw = _http_request(
            DROPBOX_LIST_FOLDER_URL,
            method="POST",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            body=payload,
        )
    except RuntimeError as exc:
        if "path/not_found" in str(exc):
            return []
        raise

    data = json.loads(raw.decode("utf-8"))
    entries = data.get("entries") or []
    items: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get(".tag") != "file":
            continue
        name = str(entry.get("name") or "")
        if not name.endswith(".zip"):
            continue
        items.append(
            {
                "name": name,
                "path": str(entry.get("path_display") or f"{DROPBOX_APP_FOLDER}/{name}"),
                "size_bytes": int(entry.get("size") or 0),
                "modified_at": str(entry.get("server_modified") or ""),
            }
        )
    items.sort(key=lambda item: item["modified_at"], reverse=True)
    return items


def restore_dropbox_backup_to_test_dir(db_path: Path | str, dropbox_path: str) -> dict[str, Any]:
    clean_path = dropbox_path.strip()
    if not clean_path.startswith(f"{DROPBOX_APP_FOLDER}/") or not clean_path.endswith(".zip") or ".." in clean_path:
        raise ValueError("Đường dẫn bản sao Dropbox không hợp lệ.")

    access_token = _get_valid_access_token(db_path)
    api_arg = json.dumps({"path": clean_path}, ensure_ascii=True)
    _, zip_bytes = _http_request(
        DROPBOX_DOWNLOAD_URL,
        method="POST",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Dropbox-API-Arg": api_arg,
        },
        body=b"",
    )

    resolved_db = Path(db_path).resolve()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    backups_root = resolved_db.parents[1] / "backups"
    staging_dir = backups_root / f"dropbox-staging-{stamp}"
    test_target_dir = backups_root / f"dropbox-restore-test-{stamp}"
    staging_dir.mkdir(parents=True, exist_ok=True)

    try:
        with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
            Path(tmp.name).write_bytes(zip_bytes)
            with zipfile.ZipFile(tmp.name, "r") as zf:
                for info in zf.infolist():
                    member_path = Path(info.filename)
                    if member_path.is_absolute() or ".." in member_path.parts:
                        raise ValueError("Gói sao lưu chứa đường dẫn không an toàn.")
                zf.extractall(staging_dir)

        restored_db = restore_backup_to_isolated_dir(
            staging_dir,
            test_target_dir,
            active_db_path=resolved_db,
        )
        facts_files: list[str] = []
        facts_src = staging_dir / "facts_export"
        if facts_src.is_dir():
            facts_dest = test_target_dir / "facts_export"
            shutil.copytree(facts_src, facts_dest, dirs_exist_ok=True)
            facts_files = sorted(p.name for p in facts_dest.glob("*.json"))

        return {
            "restored_dir": str(test_target_dir),
            "db_path": str(restored_db),
            "facts_files": facts_files,
        }
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)


def should_run_scheduled_dropbox_backup(db_path: Path | str) -> bool:
    status = get_dropbox_status(db_path)
    interval = int(status.get("auto_interval_minutes") or 0)
    if not status.get("connected") or interval <= 0:
        return False
    last_raw = status.get("last_backup_at")
    if not last_raw:
        return True
    try:
        last_dt = datetime.fromisoformat(str(last_raw))
        return datetime.now(timezone.utc) >= last_dt + timedelta(minutes=interval)
    except ValueError:
        return True
