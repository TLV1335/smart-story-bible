#!/usr/bin/env python3
"""Validate a four-layer (A/B/C/D) fact JSONL file before importing it.

Usage:
    python scripts/validate_fact_jsonl.py facts.jsonl
    python scripts/validate_fact_jsonl.py facts.jsonl --known-id c1-gia-re --known-id fact-123
    python scripts/validate_fact_jsonl.py facts.jsonl --paragraphs-json paragraphs.json

The report is printed as JSON. Exit code is 1 when the file has errors.
``--paragraphs-json`` expects a list of
``{"chapter_number": 1, "paragraph_position": 1, "content": "..."}`` and
also dry-runs the adapter (evidence paragraph lookup by quote).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.fact_jsonl import adapt_jsonl_to_fact_import, parse_and_validate_jsonl  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="Path to the .jsonl fact file")
    parser.add_argument(
        "--known-id",
        action="append",
        default=[],
        help="Existing fact/clue id or client_key that lien_quan may point to (repeatable)",
    )
    parser.add_argument(
        "--paragraphs-json",
        default="",
        help="Optional JSON file with story paragraphs for adapter dry-run",
    )
    args = parser.parse_args()

    content = Path(args.file).read_text(encoding="utf-8-sig")
    known_ids = [value for raw in args.known_id for value in raw.split(",") if value.strip()]

    if args.paragraphs_json:
        paragraphs = json.loads(Path(args.paragraphs_json).read_text(encoding="utf-8-sig"))
        adapted = adapt_jsonl_to_fact_import(
            content, known_ids=known_ids, paragraphs=paragraphs
        )
        report = {
            "ok": adapted.ok,
            "fact_count": len(adapted.request.facts) if adapted.request else 0,
            "errors": [issue.to_dict() for issue in adapted.errors],
            "warnings": [issue.to_dict() for issue in adapted.warnings],
            "lost_fields": adapted.lost_fields,
            "request": adapted.request.model_dump() if adapted.request else None,
        }
    else:
        result = parse_and_validate_jsonl(content, known_ids=known_ids)
        report = {
            "ok": result.ok,
            "fact_count": len(result.items),
            "errors": [issue.to_dict() for issue in result.errors],
            "warnings": [issue.to_dict() for issue in result.warnings],
            "lost_fields": result.lost_fields,
            "request": None,
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
