"""Đo chất lượng rút dữ kiện: tỉ lệ đúng, tỉ lệ bỏ sót và tỉ lệ bằng chứng hợp lệ."""

from __future__ import annotations

from dataclasses import dataclass

from .text_processing import normalize_for_match


@dataclass(frozen=True)
class EvalParagraph:
    chapter_number: int
    paragraph_position: int
    content: str


@dataclass(frozen=True)
class EvalFact:
    subject: str
    relation: str
    object: str
    chapter_number: int
    paragraph_position: int
    quote_text: str

    def canonical_key(self) -> tuple[str, str, str, int]:
        return (
            normalize_for_match(self.subject),
            normalize_for_match(self.relation),
            normalize_for_match(self.object),
            int(self.chapter_number),
        )


def is_evidence_valid(
    fact: EvalFact,
    paragraph_map: dict[tuple[int, int], str],
) -> bool:
    para_text = paragraph_map.get((int(fact.chapter_number), int(fact.paragraph_position)))
    if not para_text:
        return False
    norm_quote = normalize_for_match(fact.quote_text)
    if not norm_quote:
        return False
    return norm_quote in normalize_for_match(para_text)


def evaluate_extraction(
    paragraphs: list[EvalParagraph],
    golden_facts: list[EvalFact],
    predicted_facts: list[EvalFact],
) -> dict[str, object]:
    """Đối chiếu danh sách dữ kiện rút được với tập chuẩn và kiểm tra bằng chứng."""
    paragraph_map: dict[tuple[int, int], str] = {
        (int(p.chapter_number), int(p.paragraph_position)): p.content for p in paragraphs
    }

    golden_keys = {f.canonical_key() for f in golden_facts}
    matched_keys: set[tuple[str, str, str, int]] = set()
    wrong_predictions: list[dict[str, object]] = []
    invalid_evidences: list[dict[str, object]] = []
    valid_evidence_count = 0

    for pred in predicted_facts:
        key = pred.canonical_key()
        ev_ok = is_evidence_valid(pred, paragraph_map)
        if ev_ok:
            valid_evidence_count += 1
        else:
            invalid_evidences.append(
                {
                    "subject": pred.subject,
                    "relation": pred.relation,
                    "object": pred.object,
                    "chapter_number": pred.chapter_number,
                    "paragraph_position": pred.paragraph_position,
                    "quote_text": pred.quote_text,
                }
            )

        if key in golden_keys and key not in matched_keys:
            matched_keys.add(key)
        else:
            wrong_predictions.append(
                {
                    "subject": pred.subject,
                    "relation": pred.relation,
                    "object": pred.object,
                    "chapter_number": pred.chapter_number,
                }
            )

    missed_facts = [
        {
            "subject": gf.subject,
            "relation": gf.relation,
            "object": gf.object,
            "chapter_number": gf.chapter_number,
        }
        for gf in golden_facts
        if gf.canonical_key() not in matched_keys
    ]

    true_positives = len(matched_keys)
    predicted_total = len(predicted_facts)
    golden_total = len(golden_facts)
    false_positives = predicted_total - true_positives
    false_negatives = golden_total - true_positives

    precision = (true_positives / predicted_total) if predicted_total > 0 else 0.0
    miss_rate = (false_negatives / golden_total) if golden_total > 0 else 0.0
    recall = (true_positives / golden_total) if golden_total > 0 else 0.0
    valid_evidence_rate = (valid_evidence_count / predicted_total) if predicted_total > 0 else 0.0

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "predicted_total": predicted_total,
        "golden_total": golden_total,
        "valid_evidence_count": valid_evidence_count,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "miss_rate": round(miss_rate, 4),
        "valid_evidence_rate": round(valid_evidence_rate, 4),
        "wrong_predictions": wrong_predictions,
        "missed_facts": missed_facts,
        "invalid_evidences": invalid_evidences,
    }
