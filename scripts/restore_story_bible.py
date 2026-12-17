#!/usr/bin/env python3
"""Restore a backup into a separate directory (without overwriting the running database)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.backup import restore_backup_to_isolated_dir  # noqa: E402
from app.db import resolve_db_path  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore a backup into a separate directory")
    parser.add_argument("backup_dir", help="Backup directory (for example backups/backup-...)")
    parser.add_argument("target_dir", help="Separate target directory for checking the restore")
    args = parser.parse_args()

    restored_db = restore_backup_to_isolated_dir(
        args.backup_dir,
        args.target_dir,
        active_db_path=resolve_db_path(None),
    )
    print(f"Restored safely at: {restored_db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
