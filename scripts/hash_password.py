#!/usr/bin/env python3
"""Create a PBKDF2-SHA256 password hash for STORY_BIBLE_PASSWORD_HASH."""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.auth import hash_password  # noqa: E402


def main() -> int:
    pw = getpass.getpass("Enter author password: ")
    if len(pw) < 8:
        print("Password should be at least 8 characters.", file=sys.stderr)
        return 1
    print(f"STORY_BIBLE_PASSWORD_HASH={hash_password(pw)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
