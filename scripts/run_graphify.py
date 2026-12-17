#!/usr/bin/env python3
"""Run Graphify locally (public source AST only, no API key required)."""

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
                print(f"SAFETY ERROR: private file found in manifest: {normalized}", file=sys.stderr)
                return 2

    print("Graphify OK: graphify-out/graph.json (public source code and docs only, no API key used).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
