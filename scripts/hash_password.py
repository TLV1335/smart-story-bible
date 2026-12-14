#!/usr/bin/env python3
"""Tạo chuỗi băm mật khẩu PBKDF2-SHA256 để dán vào biến môi trường STORY_BIBLE_PASSWORD_HASH."""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.auth import hash_password  # noqa: E402


def main() -> int:
    pw = getpass.getpass("Nhập mật khẩu tác giả: ")
    if len(pw) < 8:
        print("Mật khẩu nên có ít nhất 8 ký tự.", file=sys.stderr)
        return 1
    print(f"STORY_BIBLE_PASSWORD_HASH={hash_password(pw)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
