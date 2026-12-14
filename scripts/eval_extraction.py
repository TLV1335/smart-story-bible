#!/usr/bin/env python3
"""Chạy đo chất lượng rút dữ kiện trên tập mẫu giả lập trong kho."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.evaluation import EvalFact, EvalParagraph, evaluate_extraction  # noqa: E402


def main() -> int:
    fixture_path = ROOT / "tests" / "fixtures" / "golden_facts_sample.json"
    data = json.loads(fixture_path.read_text(encoding="utf-8"))

    paragraphs: list[EvalParagraph] = []
    for ch in data["chapters"]:
        for p in ch["paragraphs"]:
            paragraphs.append(
                EvalParagraph(
                    chapter_number=int(ch["chapter_number"]),
                    paragraph_position=int(p["position"]),
                    content=str(p["content"]),
                )
            )

    golden = [EvalFact(**item) for item in data["golden_facts"]]
    # Mô phỏng 1 tập dự đoán gồm 2 đúng (1 câu trích sai), 1 sai, 1 bỏ sót
    predicted = [
        golden[0],
        EvalFact(
            subject=golden[1].subject,
            relation=golden[1].relation,
            object=golden[1].object,
            chapter_number=golden[1].chapter_number,
            paragraph_position=golden[1].paragraph_position,
            quote_text="Câu trích không khớp trong đoạn văn",
        ),
        EvalFact(
            subject="Lâm Phong",
            relation="đối đầu",
            object="Hạ Vũ",
            chapter_number=2,
            paragraph_position=1,
            quote_text="Hạ Vũ mang mật thư từ Đỉnh Vân Sơn tới báo tin cho Lâm Phong.",
        ),
    ]

    report = evaluate_extraction(paragraphs, golden, predicted)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
