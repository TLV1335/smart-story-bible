import json
from pathlib import Path

from app.evaluation import EvalFact, EvalParagraph, evaluate_extraction

ROOT = Path(__file__).resolve().parent.parent.parent


def test_extraction_evaluation_counts_and_rates_match_manual_check() -> None:
    fixture = json.loads((ROOT / "tests" / "fixtures" / "golden_facts_sample.json").read_text(encoding="utf-8"))
    paragraphs = [
        EvalParagraph(
            chapter_number=int(ch["chapter_number"]),
            paragraph_position=int(p["position"]),
            content=str(p["content"]),
        )
        for ch in fixture["chapters"]
        for p in ch["paragraphs"]
    ]
    golden = [EvalFact(**item) for item in fixture["golden_facts"]]
    assert len(golden) == 3

    # Dự đoán gồm:
    # 1) Đúng dữ kiện + bằng chứng hợp lệ (golden[0])
    # 2) Đúng dữ kiện + câu trích sai (golden[1] với quote_text sai)
    # 3) Sai dữ kiện + bằng chứng hợp lệ (trích câu có thật nhưng sai quan hệ)
    # Bỏ sót: golden[2]
    predicted = [
        golden[0],
        EvalFact(
            subject=golden[1].subject,
            relation=golden[1].relation,
            object=golden[1].object,
            chapter_number=golden[1].chapter_number,
            paragraph_position=golden[1].paragraph_position,
            quote_text="Câu này không có trong đoạn 2",
        ),
        EvalFact(
            subject="Lâm Phong",
            relation="gây chiến",
            object="Hạ Vũ",
            chapter_number=2,
            paragraph_position=1,
            quote_text="Hạ Vũ mang mật thư từ Đỉnh Vân Sơn tới báo tin cho Lâm Phong.",
        ),
    ]

    report = evaluate_extraction(paragraphs, golden, predicted)
    assert report["true_positives"] == 2
    assert report["false_positives"] == 1
    assert report["false_negatives"] == 1
    assert report["predicted_total"] == 3
    assert report["golden_total"] == 3
    assert report["valid_evidence_count"] == 2
    assert report["precision"] == round(2 / 3, 4)
    assert report["miss_rate"] == round(1 / 3, 4)
    assert report["recall"] == round(2 / 3, 4)
    assert report["valid_evidence_rate"] == round(2 / 3, 4)
    assert len(report["wrong_predictions"]) == 1
    assert len(report["missed_facts"]) == 1
    assert len(report["invalid_evidences"]) == 1
