#!/usr/bin/env python3
"""Create a backup of the story database in backups/ (outside the Git repository)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.backup import create_backup  # noqa: E402
from app.db import resolve_db_path  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up the Smart Story Bible database")
    parser.add_argument("--db", default=None, help="SQLite file path (default: configured path)")
    parser.add_argument("--out", default=None, help="Backup directory (default: backups/)")
    args = parser.parse_args()

    db_path = resolve_db_path(args.db)
    dest = create_backup(db_path, backup_root=args.out)
    print(f"Backup created at: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
