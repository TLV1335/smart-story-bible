"""Kiểm tra mâu thuẫn bằng luật cứng trên dữ kiện có cấu trúc và tri thức nhân vật."""

from __future__ import annotations

import hashlib
import sqlite3
import uuid
from typing import Any

from app.schemas import ContradictionAlertItem, EvidenceRef
from app.text_processing import normalize_for_match

DEATH_PREDICATES = {"đã chết", "chết", "tử trận", "hy sinh", "qua đời", "dead"}
PRESENCE_PREDICATES = {"có mặt", "xuất hiện", "trực tiếp có mặt", "present"}
REVEAL_PREDICATES = {"bí mật được tiết lộ", "tiết lộ bí mật", "secret_revealed"}
KNOW_PREDICATES = {"biết bí mật", "biết", "knows"}
LOCATION_PREDICATES = {"ở tại", "ở", "nằm tại", "thuộc về", "located_at", "held_by"}
MAIN_CONTEXTS = {"main", "chính truyện"}


def _norm_key(value: str) -> str:
    return normalize_for_match(value).lower()


def _is_main_context(scene_context: str, chapter_scene_type: str) -> bool:
    return _norm_key(scene_context) in MAIN_CONTEXTS and _norm_key(chapter_scene_type) in MAIN_CONTEXTS


def _make_fingerprint(rule_type: str, subject: str, ev_a_id: str, ev_b_id: str) -> str:
    ordered = sorted([ev_a_id, ev_b_id])
    raw = f"{rule_type}|{_norm_key(subject)}|{ordered[0]}|{ordered[1]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _load_approved_facts(conn: sqlite3.Connection, story_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            f.id,
            f.subject_name,
            f.predicate,
            f.object_name,
            f.start_chapter,
            COALESCE(f.end_chapter, f.start_chapter) AS end_chapter,
            f.scene_context,
            f.evidence_id,
            c.scene_type AS chapter_scene_type
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        WHERE f.story_id = ? AND f.review_status = 'approved'
        ORDER BY f.start_chapter ASC, f.created_at ASC
        """,
        (story_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _load_knowledge_rows(conn: sqlite3.Connection, story_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            k.id,
            k.character_id,
            en.primary_name AS character_name,
            k.knowledge_content,
            k.known_from_chapter,
            k.evidence_id,
            c.scene_type AS chapter_scene_type
        FROM character_knowledge k
        JOIN entities en ON en.id = k.character_id
        JOIN evidences e ON e.id = k.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        WHERE k.story_id = ?
        ORDER BY k.known_from_chapter ASC
        """,
        (story_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _find_dead_character_candidates(
    facts: list[dict[str, Any]],
) -> list[tuple[str, str, str, str, str]]:
    """Trả về danh sách (fingerprint, rule_type, title, ev_a_id, ev_b_id)."""
    deaths: dict[str, list[dict[str, Any]]] = {}
    presences: dict[str, list[dict[str, Any]]] = {}

    for f in facts:
        if not _is_main_context(f["scene_context"], f["chapter_scene_type"]):
            continue
        pred = _norm_key(f["predicate"])
        subj = _norm_key(f["subject_name"])
        if pred in DEATH_PREDICATES:
            deaths.setdefault(subj, []).append(f)
        elif pred in PRESENCE_PREDICATES:
            presences.setdefault(subj, []).append(f)

    results: list[tuple[str, str, str, str, str]] = []
    for subj, death_list in deaths.items():
        first_death = min(death_list, key=lambda item: int(item["start_chapter"]))
        death_chap = int(first_death["start_chapter"])
        for pres in presences.get(subj, []):
            pres_chap = int(pres["start_chapter"])
            if pres_chap > death_chap:
                fp = _make_fingerprint(
                    "dead_character_present",
                    subj,
                    first_death["evidence_id"],
                    pres["evidence_id"],
                )
                title = (
                    f"{pres['subject_name']} đã chết ở chương {death_chap} "
                    f"nhưng lại có mặt ở chương {pres_chap}"
                )
                results.append(
                    (
                        fp,
                        "dead_character_present",
                        title,
                        first_death["evidence_id"],
                        pres["evidence_id"],
                    )
                )
    return results


def _find_early_secret_candidates(
    facts: list[dict[str, Any]],
    knowledge_rows: list[dict[str, Any]],
) -> list[tuple[str, str, str, str, str]]:
    reveals = [
        f
        for f in facts
        if _is_main_context(f["scene_context"], f["chapter_scene_type"])
        and _norm_key(f["predicate"]) in REVEAL_PREDICATES
        and f["object_name"].strip()
    ]
    if not reveals:
        return []

    results: list[tuple[str, str, str, str, str]] = []
    for rev in reveals:
        secret_key = _norm_key(rev["object_name"])
        rev_chap = int(rev["start_chapter"])

        for kn in knowledge_rows:
            if _norm_key(kn["chapter_scene_type"]) not in MAIN_CONTEXTS:
                continue
            known_chap = int(kn["known_from_chapter"])
            if known_chap < rev_chap and secret_key in _norm_key(kn["knowledge_content"]):
                fp = _make_fingerprint(
                    "early_secret_knowledge",
                    f"{kn['character_name']}|{secret_key}",
                    kn["evidence_id"],
                    rev["evidence_id"],
                )
                title = (
                    f"{kn['character_name']} biết bí mật “{rev['object_name']}” từ chương {known_chap} "
                    f"(trước khi tiết lộ ở chương {rev_chap})"
                )
                results.append(
                    (
                        fp,
                        "early_secret_knowledge",
                        title,
                        kn["evidence_id"],
                        rev["evidence_id"],
                    )
                )

        for f in facts:
            if not _is_main_context(f["scene_context"], f["chapter_scene_type"]):
                continue
            if _norm_key(f["predicate"]) not in KNOW_PREDICATES:
                continue
            known_chap = int(f["start_chapter"])
            if known_chap < rev_chap and secret_key in _norm_key(f["object_name"]):
                fp = _make_fingerprint(
                    "early_secret_knowledge",
                    f"{f['subject_name']}|{secret_key}",
                    f["evidence_id"],
                    rev["evidence_id"],
                )
                title = (
                    f"{f['subject_name']} biết bí mật “{rev['object_name']}” từ chương {known_chap} "
                    f"(trước khi tiết lộ ở chương {rev_chap})"
                )
                results.append(
                    (
                        fp,
                        "early_secret_knowledge",
                        title,
                        f["evidence_id"],
                        rev["evidence_id"],
                    )
                )

    return results


def _find_item_two_places_candidates(
    facts: list[dict[str, Any]],
) -> list[tuple[str, str, str, str, str]]:
    by_item: dict[str, list[dict[str, Any]]] = {}
    for f in facts:
        if not _is_main_context(f["scene_context"], f["chapter_scene_type"]):
            continue
        if _norm_key(f["predicate"]) in LOCATION_PREDICATES and f["object_name"].strip():
            by_item.setdefault(_norm_key(f["subject_name"]), []).append(f)

    results: list[tuple[str, str, str, str, str]] = []
    for item_key, locs in by_item.items():
        for idx, left in enumerate(locs):
            l_start, l_end = int(left["start_chapter"]), int(left["end_chapter"])
            for right in locs[idx + 1 :]:
                r_start, r_end = int(right["start_chapter"]), int(right["end_chapter"])
                if _norm_key(left["object_name"]) == _norm_key(right["object_name"]):
                    continue
                if max(l_start, r_start) <= min(l_end, r_end):
                    fp = _make_fingerprint(
                        "item_two_places",
                        item_key,
                        left["evidence_id"],
                        right["evidence_id"],
                    )
                    title = (
                        f"“{left['subject_name']}” xuất hiện ở hai nơi cùng lúc: "
                        f"{left['object_name']} (Ch. {l_start}) và {right['object_name']} (Ch. {r_start})"
                    )
                    results.append(
                        (
                            fp,
                            "item_two_places",
                            title,
                            left["evidence_id"],
                            right["evidence_id"],
                        )
                    )
    return results


def run_contradiction_checks(conn: sqlite3.Connection, story_id: str) -> list[ContradictionAlertItem]:
    facts = _load_approved_facts(conn, story_id)
    knowledge_rows = _load_knowledge_rows(conn, story_id)

    candidates = (
        _find_dead_character_candidates(facts)
        + _find_early_secret_candidates(facts, knowledge_rows)
        + _find_item_two_places_candidates(facts)
    )

    with conn:
        for fp, rule_type, title, ev_a_id, ev_b_id in candidates:
            conn.execute(
                """
                INSERT OR IGNORE INTO contradiction_alerts (
                    id, story_id, fingerprint, rule_type, title, evidence_a_id, evidence_b_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), story_id, fp, rule_type, title, ev_a_id, ev_b_id),
            )

    return list_contradictions(conn, story_id)


def _fetch_evidence_ref(conn: sqlite3.Connection, evidence_id: str) -> EvidenceRef:
    row = conn.execute(
        """
        SELECT
            e.id,
            e.chapter_id,
            c.number AS chapter_number,
            e.paragraph_id,
            p.position AS paragraph_position,
            e.quote_text
        FROM evidences e
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE e.id = ?
        """,
        (evidence_id,),
    ).fetchone()
    assert row is not None
    data: dict[str, Any] = dict(row)
    return EvidenceRef(
        id=data["id"],
        chapter_id=data["chapter_id"],
        chapter_number=int(data["chapter_number"]),
        paragraph_id=data["paragraph_id"],
        paragraph_position=data["paragraph_position"],
        quote_text=data["quote_text"],
    )


def list_contradictions(conn: sqlite3.Connection, story_id: str) -> list[ContradictionAlertItem]:
    rows = conn.execute(
        """
        SELECT id, story_id, rule_type, title, evidence_a_id, evidence_b_id, status, dismiss_reason
        FROM contradiction_alerts
        WHERE story_id = ?
        ORDER BY CASE WHEN status = 'open' THEN 0 ELSE 1 END, updated_at DESC, id ASC
        """,
        (story_id,),
    ).fetchall()
    alerts: list[ContradictionAlertItem] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        alerts.append(
            ContradictionAlertItem(
                id=data["id"],
                story_id=data["story_id"],
                rule_type=data["rule_type"],
                title=data["title"],
                status=data["status"],
                dismiss_reason=data["dismiss_reason"],
                evidence_a=_fetch_evidence_ref(conn, data["evidence_a_id"]),
                evidence_b=_fetch_evidence_ref(conn, data["evidence_b_id"]),
            )
        )
    return alerts


def dismiss_contradiction(
    conn: sqlite3.Connection,
    story_id: str,
    alert_id: str,
    reason: str,
) -> ContradictionAlertItem | None:
    clean_reason = reason.strip()
    if not clean_reason:
        raise ValueError("Vui lòng nhập lý do bỏ qua cảnh báo.")

    existing = conn.execute(
        "SELECT id FROM contradiction_alerts WHERE id = ? AND story_id = ?",
        (alert_id, story_id),
    ).fetchone()
    if existing is None:
        return None

    with conn:
        conn.execute(
            """
            UPDATE contradiction_alerts
            SET status = 'dismissed', dismiss_reason = ?, updated_at = datetime('now')
            WHERE id = ? AND story_id = ?
            """,
            (clean_reason, alert_id, story_id),
        )

    alerts = list_contradictions(conn, story_id)
    return next((a for a in alerts if a.id == alert_id), None)
