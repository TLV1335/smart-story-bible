"""Hỏi đáp tiếng Việt trên dữ kiện đã lưu và SQLite FTS5, không cần AI."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from app.schemas import QaAnswerResponse, QaCitation, SourceManifestEntry
from app.text_processing import normalize_for_match

ABSTRACT_TRIGGERS: tuple[str, ...] = (
    "nắm quyền",
    "quyền lực",
    "cán cân",
    "lệch",
    "quan hệ",
    "tuyến",
    "xu hướng",
    "diễn biến",
    "vì sao",
    "tại sao",
    "ai đang",
    "tổng quan",
)

STOP_TOKENS = {
    "ai",
    "gì",
    "nào",
    "đâu",
    "sao",
    "khi",
    "ở",
    "của",
    "và",
    "về",
    "là",
    "có",
    "không",
    "đã",
    "đang",
    "chờ",
    "trả",
    "chưa",
    "biết",
    "những",
    "gặp",
    "nhau",
    "từ",
    "chương",
    "nói",
    "câu",
    "hỏi",
    "bí",
    "mật",
}


def _norm_lower(text: str) -> str:
    return normalize_for_match(text).lower()


def _extract_keywords(question: str) -> list[str]:
    cleaned = re.sub(r"[^\w\s]", " ", _norm_lower(question))
    words = [w for w in cleaned.split() if len(w) >= 2 and w not in STOP_TOKENS]
    # Giữ thứ tự và loại trùng
    seen: set[str] = set()
    unique: list[str] = []
    for w in words:
        if w not in seen:
            seen.add(w)
            unique.append(w)
    return unique


def _query_pending_clues(conn: sqlite3.Connection, story_id: str) -> list[QaCitation]:
    rows = conn.execute(
        """
        SELECT id, content, planted_chapter, chapter_id, paragraph_id, paragraph_position, quote_text
        FROM clues
        WHERE story_id = ? AND status = 'pending'
        ORDER BY COALESCE(planted_chapter, 0) ASC, id ASC
        """,
        (story_id,),
    ).fetchall()
    citations: list[QaCitation] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        citations.append(
            QaCitation(
                source_type="clue",
                summary=f"Manh mối đang chờ: {data['content']}",
                chapter_id=data["chapter_id"] or "",
                chapter_number=int(data["planted_chapter"] or 0),
                paragraph_id=data["paragraph_id"],
                paragraph_position=data["paragraph_position"],
                quote_text=data["quote_text"] or data["content"],
            )
        )
    return citations


def _query_knowledge_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str]
) -> list[QaCitation]:
    rows = conn.execute(
        """
        SELECT
            en.primary_name AS character_name,
            k.knowledge_content,
            k.known_from_chapter,
            e.chapter_id,
            e.paragraph_id,
            p.position AS paragraph_position,
            e.quote_text
        FROM character_knowledge k
        JOIN entities en ON en.id = k.character_id
        JOIN evidences e ON e.id = k.evidence_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE k.story_id = ?
        ORDER BY k.known_from_chapter ASC
        """,
        (story_id,),
    ).fetchall()
    citations: list[QaCitation] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        haystack = _norm_lower(f"{data['character_name']} {data['knowledge_content']} {data['quote_text']}")
        if keywords and not all(kw in haystack for kw in keywords):
            continue
        citations.append(
            QaCitation(
                source_type="knowledge",
                summary=(
                    f"{data['character_name']} biết “{data['knowledge_content']}” "
                    f"từ chương {data['known_from_chapter']}"
                ),
                chapter_id=data["chapter_id"],
                chapter_number=int(data["known_from_chapter"]),
                paragraph_id=data["paragraph_id"],
                paragraph_position=data["paragraph_position"],
                quote_text=data["quote_text"],
            )
        )
    return citations


def _evidence_type_select_expr(conn: sqlite3.Connection) -> str:
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    if "evidence_type" in cols:
        return "COALESCE(f.evidence_type, 'narrator') AS evidence_type"
    return "CASE WHEN f.certainty = 'inferred' THEN 'ai_inferred' ELSE 'narrator' END AS evidence_type"


def _query_fact_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str]
) -> list[QaCitation]:
    ev_expr = _evidence_type_select_expr(conn)
    rows = conn.execute(
        f"""
        SELECT
            f.id,
            f.subject_name,
            f.predicate,
            f.object_name,
            f.start_chapter,
            {ev_expr},
            e.chapter_id,
            c.number AS chapter_number,
            e.paragraph_id,
            p.position AS paragraph_position,
            e.quote_text
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND f.review_status = 'approved'
        ORDER BY f.start_chapter ASC
        """,
        (story_id,),
    ).fetchall()
    citations: list[QaCitation] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        haystack = _norm_lower(
            f"{data['subject_name']} {data['predicate']} {data['object_name']} {data['quote_text']}"
        )
        if keywords and not all(kw in haystack for kw in keywords):
            continue
        obj_part = f" — {data['object_name']}" if data["object_name"] else ""
        citations.append(
            QaCitation(
                source_type="fact",
                summary=f"{data['subject_name']} — {data['predicate']}{obj_part} (Ch. {data['chapter_number']})",
                chapter_id=data["chapter_id"],
                chapter_number=int(data["chapter_number"]),
                paragraph_id=data["paragraph_id"],
                paragraph_position=data["paragraph_position"],
                quote_text=data["quote_text"],
                evidence_type=str(data.get("evidence_type") or "narrator"),
            )
        )
    return citations


def _query_abstract_profile_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str], lower_q: str
) -> tuple[list[QaCitation], list[SourceManifestEntry], list[str]]:
    """Truy hồi tầng trừu tượng từ hồ sơ quan hệ, tuyến truyện, trạng thái chương và đoạn gốc."""
    citations: list[QaCitation] = []
    manifest: list[SourceManifestEntry] = []
    inferences: list[str] = []

    # 1. Hồ sơ quan hệ & chiều hướng quyền lực (network_edge_overrides + facts liên quan)
    edge_rows = conn.execute(
        """
        SELECT edge_key, short_label, is_directed, direction_source, direction_target
        FROM network_edge_overrides
        WHERE story_id = ?
        """,
        (story_id,),
    ).fetchall()
    matched_edge_names: set[str] = set()
    for er in edge_rows:
        ed = dict(er)
        pair_parts = [part.strip() for part in str(ed["edge_key"]).split("|||") if part.strip()]
        pair_label = " — ".join(pair_parts)
        hay = _norm_lower(f"{pair_label} {ed['short_label']} {ed['direction_source']} {ed['direction_target']}")
        if keywords and not any(kw in hay for kw in keywords) and "quan hệ" not in lower_q and "quyền" not in lower_q:
            continue
        for name in [*pair_parts, str(ed["direction_source"] or ""), str(ed["direction_target"] or "")]:
            normed = _norm_lower(name)
            if normed:
                matched_edge_names.add(normed)
        if ed["is_directed"] and ed["direction_source"] and ed["direction_target"]:
            inferences.append(
                f"Quan hệ {ed['direction_source']} → {ed['direction_target']} có nhãn “{ed['short_label']}” (cán cân lệch rõ về phía dẫn dắt)."
            )
        else:
            inferences.append(f"Hồ sơ quan hệ {pair_label}: {ed['short_label']}.")

    # 2. Dữ kiện quan hệ / thỏa thuận / quyền lực trong kho
    ev_expr = _evidence_type_select_expr(conn)
    rel_rows = conn.execute(
        f"""
        SELECT f.id, f.subject_name, f.predicate, f.object_name, f.start_chapter,
               {ev_expr},
               e.chapter_id, c.number AS chapter_number, e.paragraph_id,
               p.position AS paragraph_position, e.quote_text
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND f.review_status = 'approved'
        ORDER BY f.start_chapter ASC
        """,
        (story_id,),
    ).fetchall()
    power_terms = ("quyền", "luật", "thỏa thuận", "nô lệ", "chủ nhân", "ra lệnh", "chi phối", "phụ thuộc", "bạn gái", "đồng minh", "kẻ thù")
    for rr in rel_rows:
        rd = dict(rr)
        hay = _norm_lower(f"{rd['subject_name']} {rd['predicate']} {rd['object_name']} {rd['quote_text']}")
        is_rel_match = any(t in hay for t in power_terms)
        is_kw_match = bool(keywords) and any(kw in hay for kw in keywords)
        is_edge_match = (
            _norm_lower(str(rd["subject_name"] or "")) in matched_edge_names
            or _norm_lower(str(rd["object_name"] or "")) in matched_edge_names
        )
        if not (is_rel_match or is_kw_match or is_edge_match):
            continue
        obj_part = f" — {rd['object_name']}" if rd["object_name"] else ""
        ev_type = str(rd.get("evidence_type") or "narrator")
        citations.append(
            QaCitation(
                source_type="relationship_profile",
                summary=f"{rd['subject_name']} — {rd['predicate']}{obj_part} (Ch. {rd['chapter_number']})",
                chapter_id=str(rd["chapter_id"]),
                chapter_number=int(rd["chapter_number"]),
                paragraph_id=rd["paragraph_id"],
                paragraph_position=rd["paragraph_position"],
                quote_text=str(rd["quote_text"]),
                evidence_type=ev_type,
            )
        )
        manifest.append(
            SourceManifestEntry(
                source_kind="fact",
                source_id=str(rd["id"]),
                chapter_number=int(rd["chapter_number"]),
                paragraph_position=rd["paragraph_position"],
                evidence_type=ev_type,
                quote_text=str(rd["quote_text"]),
            )
        )

    # 3. Các mốc tuyến truyện (thread_entries + story_threads)
    thread_rows = conn.execute(
        """
        SELECT te.id, st.name AS thread_name, te.chapter_number, te.summary
        FROM thread_entries te
        JOIN story_threads st ON st.id = te.thread_id
        WHERE te.story_id = ?
        ORDER BY te.chapter_number ASC
        """,
        (story_id,),
    ).fetchall()
    for tr in thread_rows:
        td = dict(tr)
        hay = _norm_lower(f"{td['thread_name']} {td['summary']}")
        if keywords and not any(kw in hay for kw in keywords) and "tuyến" not in lower_q and "diễn biến" not in lower_q:
            continue
        inferences.append(f"Tuyến “{td['thread_name']}” (Ch. {td['chapter_number']}): {td['summary']}")
        manifest.append(
            SourceManifestEntry(
                source_kind="thread",
                source_id=str(td["id"]),
                chapter_number=int(td["chapter_number"]),
                paragraph_position=None,
                evidence_type="narrator",
                quote_text=str(td["summary"]),
            )
        )

    return citations, manifest, inferences


def _query_fts_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str]
) -> list[QaCitation]:
    if not keywords:
        return []
    fts_terms = " AND ".join(f'"{kw.replace(chr(34), "")}"' for kw in keywords)
    rows = conn.execute(
        """
        SELECT
            c.id AS chapter_id,
            c.number AS chapter_number,
            c.title AS chapter_title,
            p.id AS paragraph_id,
            p.position AS paragraph_position,
            p.content AS content
        FROM paragraphs_fts
        JOIN paragraphs p ON p.id = paragraphs_fts.paragraph_id
        JOIN chapters c ON c.id = p.chapter_id
        WHERE paragraphs_fts MATCH ? AND p.story_id = ? AND c.story_id = ?
        ORDER BY c.number ASC, p.position ASC
        LIMIT 5
        """,
        (fts_terms, story_id, story_id),
    ).fetchall()
    citations: list[QaCitation] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        citations.append(
            QaCitation(
                source_type="paragraph",
                summary=f"Đoạn gốc tại {data['chapter_title']}, đoạn {data['paragraph_position']}",
                chapter_id=data["chapter_id"],
                chapter_number=int(data["chapter_number"]),
                paragraph_id=data["paragraph_id"],
                paragraph_position=int(data["paragraph_position"]),
                quote_text=data["content"],
            )
        )
    return citations


def get_qa_suggestions(conn: sqlite3.Connection, story_id: str) -> list[str]:
    suggestions = ["Manh mối nào đang chờ?"]
    char_rows = conn.execute(
        "SELECT primary_name FROM entities WHERE story_id = ? AND kind = 'character' ORDER BY primary_name ASC LIMIT 2",
        (story_id,),
    ).fetchall()
    names = [dict(r)["primary_name"] for r in char_rows]
    if names:
        suggestions.append(f"{names[0]} biết gì?")
    if len(names) >= 2:
        suggestions.append(f"{names[0]} và {names[1]} gặp nhau khi nào?")
    return suggestions


def _build_manifest_from_citations(
    citations: list[QaCitation], extra_manifest: list[SourceManifestEntry] | None = None
) -> list[SourceManifestEntry]:
    entries: list[SourceManifestEntry] = list(extra_manifest or [])
    seen = {(e.source_kind, e.chapter_number, e.quote_text[:80]) for e in entries}
    for idx, cit in enumerate(citations, start=1):
        key = (cit.source_type, cit.chapter_number, cit.quote_text[:80])
        if key in seen:
            continue
        seen.add(key)
        entries.append(
            SourceManifestEntry(
                source_kind=cit.source_type,
                source_id=cit.paragraph_id or f"{cit.source_type}-{idx}",
                chapter_number=cit.chapter_number,
                paragraph_position=cit.paragraph_position,
                evidence_type=cit.evidence_type,
                quote_text=cit.quote_text,
            )
        )
    return entries


def answer_question(conn: sqlite3.Connection, story_id: str, question: str) -> QaAnswerResponse:
    cleaned = question.strip()
    if not cleaned:
        return QaAnswerResponse(
            story_id=story_id,
            question=question,
            found=False,
            answer="Vui lòng nhập câu hỏi.",
            citations=[],
            conclusion="Vui lòng nhập câu hỏi.",
            missing_data=["Chưa có câu hỏi đầu vào."],
        )

    lower_q = _norm_lower(cleaned)
    if "manh mối" in lower_q and ("chờ" in lower_q or "chưa trả" in lower_q or "nào" in lower_q):
        citations = _query_pending_clues(conn, story_id)
        if not citations:
            return QaAnswerResponse(
                story_id=story_id,
                question=cleaned,
                found=False,
                answer="Không có dữ liệu về manh mối đang chờ trong truyện đang chọn.",
                citations=[],
                conclusion="Hiện chưa ghi nhận manh mối nào đang chờ.",
                missing_data=["Chưa có manh mối đang treo trong kho."],
            )
        summary_lines = "; ".join(c.summary for c in citations)
        manifest = _build_manifest_from_citations(citations)
        return QaAnswerResponse(
            story_id=story_id,
            question=cleaned,
            found=True,
            answer=f"Có {len(citations)} kết quả: {summary_lines}.",
            citations=citations,
            conclusion=f"Có {len(citations)} manh mối đang treo trong truyện.",
            evidence_summary=[f"Ch. {c.chapter_number}: {c.summary}" for c in citations[:5]],
            inferences=[],
            missing_data=[],
            source_manifest=manifest,
            retrieval_mode="specific",
        )

    is_abstract = any(trig in lower_q for trig in ABSTRACT_TRIGGERS)
    keywords = _extract_keywords(cleaned)
    specific_citations = (
        _query_knowledge_citations(conn, story_id, keywords)
        + _query_fact_citations(conn, story_id, keywords)
    )
    abstract_citations: list[QaCitation] = []
    abstract_manifest: list[SourceManifestEntry] = []
    inferences: list[str] = []
    if is_abstract or not specific_citations:
        abstract_citations, abstract_manifest, inferences = _query_abstract_profile_citations(
            conn, story_id, keywords, lower_q
        )

    citations = specific_citations + [
        ac for ac in abstract_citations if all(sc.quote_text != ac.quote_text for sc in specific_citations)
    ]
    if not citations:
        citations = _query_fts_citations(conn, story_id, keywords)

    if not citations and not inferences:
        return QaAnswerResponse(
            story_id=story_id,
            question=cleaned,
            found=False,
            answer="Không có dữ liệu trong truyện đang chọn cho câu hỏi này.",
            citations=[],
            conclusion="Chưa có dữ kiện được kiểm chứng trong truyện cho câu hỏi này.",
            evidence_summary=[],
            inferences=[],
            missing_data=["Chưa có đoạn văn, dữ kiện hay hồ sơ quan hệ nào khớp câu hỏi."],
            source_manifest=[],
            retrieval_mode="abstract_hybrid" if is_abstract else "specific",
        )

    manifest = _build_manifest_from_citations(citations, abstract_manifest)
    ev_summary = [
        f"Ch. {c.chapter_number}"
        + (f", đoạn {c.paragraph_position}" if c.paragraph_position else "")
        + f" [{c.evidence_type}]: {c.summary}"
        for c in citations[:6]
    ]
    if is_abstract and inferences:
        conclusion = inferences[0]
    elif citations:
        conclusion = f"Tìm thấy {len(citations)} căn cứ đối chiếu: {'; '.join(c.summary for c in citations[:3])}."
    else:
        conclusion = inferences[0]

    missing: list[str] = []
    if not citations:
        missing.append("Chưa có câu trích trực tiếp; chỉ có ghi chú tổng hợp tuyến.")
    elif is_abstract and not inferences:
        missing.append("Chưa có hồ sơ tóm tắt cán cân quan hệ; chỉ dựa trên dữ kiện rời.")

    return QaAnswerResponse(
        story_id=story_id,
        question=cleaned,
        found=True,
        answer=conclusion if is_abstract else f"Tìm thấy {len(citations)} dữ kiện đối chiếu: {'; '.join(c.summary for c in citations[:5])}.",
        citations=citations,
        conclusion=conclusion,
        evidence_summary=ev_summary,
        inferences=inferences,
        missing_data=missing,
        source_manifest=manifest,
        retrieval_mode="abstract_hybrid" if is_abstract else "specific",
    )
