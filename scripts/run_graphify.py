#!/usr/bin/env python3
"""Chạy Graphify cục bộ (chỉ AST mã nguồn công khai, không cần API key)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_PREFIXES = ("private-data/", "backups/", ".env")


def main() -> int:
    cmd = [sys.executable, "-m", "graphify", "update", ".", "--no-cluster"]
    result = subprocess.run(cmd, cwd=ROOT, check=False)
    if result.returncode != 0:
        return result.returncode

    manifest_path = ROOT / "graphify-out" / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key in manifest:
            normalized = str(key).replace("\\", "/").lstrip("./")
            if normalized.startswith(FORBIDDEN_PREFIXES) or normalized == ".env":
                print(f"LOI AN TOAN: phat hien tep rieng tu trong manifest: {normalized}", file=sys.stderr)
                return 2

    print("Graphify OK: graphify-out/graph.json (chỉ mã nguồn & tài liệu công khai, không dùng API key).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
