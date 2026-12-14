#!/usr/bin/env python3
"""Tạo bản sao lưu định kỳ kho truyện vào thư mục backups/ (ngoài kho Git)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.backup import create_backup  # noqa: E402
from app.db import resolve_db_path  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Sao lưu kho Smart Story Bible")
    parser.add_argument("--db", default=None, help="Đường dẫn tệp SQLite (mặc định theo cấu hình)")
    parser.add_argument("--out", default=None, help="Thư mục chứa bản sao lưu (mặc định backups/)")
    args = parser.parse_args()

    db_path = resolve_db_path(args.db)
    dest = create_backup(db_path, backup_root=args.out)
    print(f"Đã tạo bản sao lưu tại: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
