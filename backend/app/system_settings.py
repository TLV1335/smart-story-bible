"""Quản lý cài đặt hệ thống, đổi thư mục kho truyện an toàn và tự khởi động cùng máy."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

from .backup import create_backup

SERVICE_NAME = "smart-story-bible.service"


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _settings_file_path(db_path: Path | str) -> Path:
    # Lưu cạnh thư mục cấu hình gốc private-data hoặc thư mục chứa DB hiện tại
    env_file = os.environ.get("STORY_BIBLE_SETTINGS_FILE", "").strip()
    if env_file:
        return Path(env_file).resolve()
    return _project_root() / "private-data" / "system_settings.json"


def _load_settings_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_settings_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _update_local_env_keys(updates: dict[str, str]) -> None:
    """Cập nhật một số khóa cấu hình trong .env cục bộ (nếu tệp đã tồn tại)."""
    env_path_raw = os.environ.get("STORY_BIBLE_ENV_FILE", "").strip()
    if not env_path_raw and (
        os.environ.get("STORY_BIBLE_SETTINGS_FILE", "").strip()
        or os.environ.get("PYTEST_CURRENT_TEST", "").strip()
    ):
        # Đang chạy cấu hình tách biệt (vd: kiểm thử) -> không ghi đè .env thật của máy nhà
        return
    env_path = Path(env_path_raw) if env_path_raw else _project_root() / ".env"
    if not env_path.is_file():
        return
    lines = env_path.read_text(encoding="utf-8").splitlines()
    seen: set[str] = set()
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue
        key = line.split("=", 1)[0].strip()
        if key in updates:
            new_lines.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            new_lines.append(line)
    for key, val in updates.items():
        if key not in seen:
            new_lines.append(f"{key}={val}")
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def persist_auth_credentials(password_hash: str, auth_secret: str) -> None:
    """Lưu mã băm mật khẩu và khóa ký phiên mới vào .env cục bộ trên máy nhà."""
    _update_local_env_keys(
        {
            "STORY_BIBLE_PASSWORD_HASH": password_hash,
            "STORY_BIBLE_AUTH_SECRET": auth_secret,
        }
    )


def _systemd_service_path() -> Path:
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg_config) if xdg_config else Path.home() / ".config"
    return base / "systemd" / "user" / SERVICE_NAME


def get_autostart_state(saved_flag: bool = False) -> tuple[bool, str]:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        return saved_flag, "unavailable"
    try:
        res = subprocess.run(
            [systemctl, "--user", "is-enabled", SERVICE_NAME],
            capture_output=True,
            text=True,
            timeout=5,
        )
        out = res.stdout.strip().lower()
        if res.returncode == 0 and out in {"enabled", "enabled-runtime"}:
            return True, "enabled"
        if out in {"disabled", "static", "masked"} or "not found" in res.stderr.lower():
            return False, "disabled"
        return saved_flag, "unavailable"
    except Exception:
        return saved_flag, "unavailable"


def set_autostart_state(enabled: bool) -> tuple[bool, str]:
    service_path = _systemd_service_path()
    root_dir = _project_root()
    script_path = root_dir / "scripts" / "start_home_server.sh"

    if enabled:
        service_path.parent.mkdir(parents=True, exist_ok=True)
        unit_content = (
            "[Unit]\n"
            "Description=Smart Story Bible Home Server & Tailscale Funnel\n"
            "After=network-online.target\n\n"
            "[Service]\n"
            "Type=simple\n"
            f"WorkingDirectory={root_dir}\n"
            f"ExecStart=/usr/bin/env bash {script_path}\n"
            "Restart=on-failure\n"
            "RestartSec=10\n\n"
            "[Install]\n"
            "WantedBy=default.target\n"
        )
        service_path.write_text(unit_content, encoding="utf-8")

    systemctl = shutil.which("systemctl")
    if not systemctl:
        return enabled, "unavailable"
    try:
        subprocess.run([systemctl, "--user", "daemon-reload"], capture_output=True, text=True, timeout=5)
        action = "enable" if enabled else "disable"
        res = subprocess.run(
            [systemctl, "--user", action, SERVICE_NAME],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0:
            return enabled, "enabled" if enabled else "disabled"
        return enabled, "unavailable"
    except Exception:
        return enabled, "unavailable"


def get_system_settings(app: Any) -> dict[str, Any]:
    db_path = Path(app.state.db_path).resolve()
    settings_path = _settings_file_path(db_path)
    saved = _load_settings_json(settings_path)

    port_raw = saved.get("server_port", os.environ.get("STORY_BIBLE_PORT", "8000"))
    try:
        server_port = int(port_raw)
    except (TypeError, ValueError):
        server_port = 8000

    tunnel_url = str(saved.get("tunnel_url", os.environ.get("STORY_BIBLE_TUNNEL_URL", "")) or "")
    backup_interval = int(
        saved.get("local_backup_interval_minutes", os.environ.get("STORY_BIBLE_BACKUP_INTERVAL_MINUTES", "0")) or 0
    )
    clue_threshold = int(saved.get("default_clue_threshold", 10) or 10)
    autostart_enabled, autostart_status = get_autostart_state(bool(saved.get("autostart_enabled", False)))

    auth_cfg = app.state.auth_config
    dropbox_configured = bool(os.environ.get("DROPBOX_APP_KEY", "").strip())
    dropbox_connected = (db_path.parent / "dropbox_tokens.json").is_file()
    omniroute_enabled = bool(saved.get("omniroute_enabled", False))
    omniroute_configured = bool(os.environ.get("OMNIROUTE_API_KEY", "").strip())

    return {
        "storage_dir": str(db_path.parent),
        "db_path": str(db_path),
        "server_port": server_port,
        "tunnel_url": tunnel_url,
        "local_backup_interval_minutes": backup_interval,
        "default_clue_threshold": clue_threshold,
        "autostart_enabled": autostart_enabled,
        "autostart_status": autostart_status,
        "auth_enabled": bool(auth_cfg.auth_required),
        "auth_username": str(auth_cfg.username),
        "password_configured": bool(auth_cfg.password_hash),
        "auth_secret_configured": bool(auth_cfg.secret),
        "session_ttl_hours": max(1, int(auth_cfg.ttl_seconds) // 3600),
        "dropbox_configured": dropbox_configured,
        "dropbox_connected": dropbox_connected,
        "omniroute_enabled": omniroute_enabled,
        "omniroute_configured": omniroute_configured,
    }


def update_system_settings(
    app: Any,
    *,
    server_port: int | None = None,
    tunnel_url: str | None = None,
    local_backup_interval_minutes: int | None = None,
    default_clue_threshold: int | None = None,
    autostart_enabled: bool | None = None,
    omniroute_enabled: bool | None = None,
) -> dict[str, Any]:
    db_path = Path(app.state.db_path).resolve()
    settings_path = _settings_file_path(db_path)
    saved = _load_settings_json(settings_path)
    env_updates: dict[str, str] = {}

    if server_port is not None:
        if server_port < 1024 or server_port > 65535:
            raise ValueError("Cổng máy chủ phải nằm trong khoảng 1024 đến 65535.")
        saved["server_port"] = server_port
        os.environ["STORY_BIBLE_PORT"] = str(server_port)
        env_updates["STORY_BIBLE_PORT"] = str(server_port)

    if tunnel_url is not None:
        clean_url = tunnel_url.strip().rstrip("/")
        if clean_url and not clean_url.startswith("https://"):
            raise ValueError("Địa chỉ đường hầm cố định phải bắt đầu bằng https://.")
        saved["tunnel_url"] = clean_url
        os.environ["STORY_BIBLE_TUNNEL_URL"] = clean_url
        env_updates["STORY_BIBLE_TUNNEL_URL"] = clean_url

    if local_backup_interval_minutes is not None:
        if local_backup_interval_minutes < 0 or local_backup_interval_minutes > 10080:
            raise ValueError("Lịch sao lưu cục bộ phải từ 0 đến 10080 phút.")
        saved["local_backup_interval_minutes"] = local_backup_interval_minutes
        os.environ["STORY_BIBLE_BACKUP_INTERVAL_MINUTES"] = str(local_backup_interval_minutes)
        env_updates["STORY_BIBLE_BACKUP_INTERVAL_MINUTES"] = str(local_backup_interval_minutes)

    if default_clue_threshold is not None:
        if default_clue_threshold < 1 or default_clue_threshold > 100:
            raise ValueError("Ngưỡng nhắc manh mối bị quên phải từ 1 đến 100 chương.")
        saved["default_clue_threshold"] = default_clue_threshold

    if omniroute_enabled is not None:
        saved["omniroute_enabled"] = bool(omniroute_enabled)

    if autostart_enabled is not None:
        enabled_val, _ = set_autostart_state(autostart_enabled)
        saved["autostart_enabled"] = enabled_val

    _save_settings_json(settings_path, saved)
    if env_updates:
        _update_local_env_keys(env_updates)
    return get_system_settings(app)


def move_storage_directory(app: Any, new_dir_raw: str, *, confirm_move: bool) -> dict[str, str]:
    if not confirm_move:
        raise ValueError("Cần xác nhận trước khi chuyển thư mục kho truyện.")

    raw_clean = new_dir_raw.strip()
    if not raw_clean:
        raise ValueError("Vui lòng nhập đường dẫn thư mục kho truyện mới.")

    target_dir = Path(raw_clean).expanduser().resolve()
    if not target_dir.is_dir():
        raise FileNotFoundError("Thư mục kho truyện mới chưa tồn tại trên máy.")

    # Kiểm tra quyền ghi thực tế bằng tệp thử nghiệm
    probe = target_dir / ".ssb_write_probe"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        raise PermissionError("Không thể ghi vào thư mục đã chọn.") from exc

    old_db = Path(app.state.db_path).resolve()
    if target_dir == old_db.parent:
        raise ValueError("Thư mục mới trùng với thư mục kho hiện tại.")

    # Tự động sao lưu an toàn trước khi chuyển
    backup_dir = create_backup(old_db)
    new_db = target_dir / old_db.name

    src_conn = sqlite3.connect(old_db)
    dst_conn = sqlite3.connect(new_db)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    old_avatars = old_db.parent / "avatars"
    if old_avatars.is_dir():
        shutil.copytree(old_avatars, target_dir / "avatars", dirs_exist_ok=True)

    for extra_name in ("dropbox_tokens.json", "dropbox_state.json"):
        extra_file = old_db.parent / extra_name
        if extra_file.is_file():
            shutil.copy2(extra_file, target_dir / extra_name)

    app.state.db_path = new_db
    os.environ["STORY_BIBLE_DB_PATH"] = str(new_db)

    settings_path = _settings_file_path(new_db)
    saved = _load_settings_json(settings_path)
    saved["storage_dir"] = str(target_dir)
    saved["db_path"] = str(new_db)
    _save_settings_json(settings_path, saved)
    _update_local_env_keys({"STORY_BIBLE_DB_PATH": str(new_db)})

    return {
        "old_db_path": str(old_db),
        "new_db_path": str(new_db),
        "storage_dir": str(target_dir),
        "backup_dir": str(backup_dir),
    }
