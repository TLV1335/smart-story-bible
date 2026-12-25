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
    "ai nắm",
    "ai biết",
    "biết gì",
    "bí mật",
    "chi phối",
    "ảnh hưởng",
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
          AND COALESCE(origin, '') IN ('manual', 'explicit_fact')
          AND evidence_status = 'valid' AND TRIM(quote_text) != ''
          AND EXISTS (SELECT 1 FROM paragraphs p WHERE p.id = clues.paragraph_id AND p.story_id = clues.story_id)
          AND (source_fact_id IS NULL OR EXISTS (
              SELECT 1 FROM facts f JOIN evidences e ON e.id = f.evidence_id
              WHERE f.id = clues.source_fact_id AND f.story_id = clues.story_id AND e.status = 'valid'
          ))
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
        WHERE k.story_id = ? AND e.status = 'valid'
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


MIN_CITATION_SCORE = 3.5
MAX_STRONG_CITATIONS = 3


def _facts_has_column(conn: sqlite3.Connection, column_name: str) -> bool:
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    return column_name in cols


def _evidence_type_select_expr(conn: sqlite3.Connection) -> str:
    if _facts_has_column(conn, "evidence_type"):
        return "COALESCE(f.evidence_type, 'narrator') AS evidence_type"
    return "CASE WHEN f.certainty = 'inferred' THEN 'ai_inferred' ELSE 'narrator' END AS evidence_type"


def _fact_tier_select_expr(conn: sqlite3.Connection) -> str:
    if _facts_has_column(conn, "fact_tier"):
        return "COALESCE(f.fact_tier, 'core') AS fact_tier"
    return "'core' AS fact_tier"


def _keyword_match_count(haystack: str, keywords: list[str]) -> int:
    return sum(1 for kw in keywords if kw in haystack)


def _passes_keyword_coverage(matched: int, total_keywords: int) -> bool:
    if total_keywords == 0:
        return True
    if total_keywords <= 2:
        return matched == total_keywords
    required = max(2, (total_keywords * 3 + 4) // 5)
    return matched >= required


def _query_fact_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str]
) -> list[tuple[float, QaCitation]]:
    ev_expr = _evidence_type_select_expr(conn)
    tier_expr = _fact_tier_select_expr(conn)
    rows = conn.execute(
        f"""
        SELECT
            f.id,
            f.subject_name,
            f.predicate,
            f.object_name,
            f.start_chapter,
            f.certainty,
            {ev_expr},
            {tier_expr},
            e.chapter_id,
            c.number AS chapter_number,
            e.paragraph_id,
            p.position AS paragraph_position,
            e.quote_text
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND f.review_status = 'approved' AND e.status = 'valid'
        ORDER BY f.start_chapter ASC
        """,
        (story_id,),
    ).fetchall()
    scored: list[tuple[float, QaCitation]] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        haystack = _norm_lower(
            f"{data['subject_name']} {data['predicate']} {data['object_name']} {data['quote_text']}"
        )
        matched = _keyword_match_count(haystack, keywords)
        if not _passes_keyword_coverage(matched, len(keywords)):
            continue
        tier = str(data.get("fact_tier") or "core")
        tier_bonus = 2.5 if tier == "milestone" else (2.0 if tier == "core" else -2.5)
        cert_bonus = 1.0 if data.get("certainty") == "confirmed" else -0.5
        score = matched * 3.0 + tier_bonus + cert_bonus
        if score < MIN_CITATION_SCORE:
            continue
        obj_part = f" — {data['object_name']}" if data["object_name"] else ""
        scored.append(
            (
                score,
                QaCitation(
                    source_type="fact",
                    summary=f"{data['subject_name']} — {data['predicate']}{obj_part} (Ch. {data['chapter_number']})",
                    chapter_id=data["chapter_id"],
                    chapter_number=int(data["chapter_number"]),
                    paragraph_id=data["paragraph_id"],
                    paragraph_position=data["paragraph_position"],
                    quote_text=data["quote_text"],
                    evidence_type=str(data.get("evidence_type") or "narrator"),
                ),
            )
        )
    return scored


def _query_abstract_profile_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str], lower_q: str, is_abstract: bool
) -> tuple[list[tuple[float, QaCitation]], list[SourceManifestEntry], list[str]]:
    """Truy hồi tầng trừu tượng từ hồ sơ quan hệ, tuyến truyện, trạng thái chương và đoạn gốc."""
    scored_citations: list[tuple[float, QaCitation]] = []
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
        kw_hits = _keyword_match_count(hay, keywords)
        if not is_abstract and not _passes_keyword_coverage(kw_hits, len(keywords)):
            continue
        if keywords and kw_hits == 0 and not (is_abstract and ("quan hệ" in lower_q or "quyền" in lower_q)):
            continue
        for name in [*pair_parts, str(ed["direction_source"] or ""), str(ed["direction_target"] or "")]:
            normed = _norm_lower(name)
            if normed:
                matched_edge_names.add(normed)
        if ed["is_directed"] and ed["direction_source"] and ed["direction_target"]:
            inferences.append(
                f"Ghi chú quan hệ trong hồ sơ: {ed['direction_source']} → {ed['direction_target']} có nhãn “{ed['short_label']}” (chưa đối chiếu câu gốc)."
            )
        else:
            inferences.append(f"Ghi chú quan hệ trong hồ sơ {pair_label}: {ed['short_label']} (chưa đối chiếu câu gốc).")

    # 2. Dữ kiện quan hệ / thỏa thuận / quyền lực trong kho
    ev_expr = _evidence_type_select_expr(conn)
    tier_expr = _fact_tier_select_expr(conn)
    rel_rows = conn.execute(
        f"""
        SELECT f.id, f.subject_name, f.predicate, f.object_name, f.start_chapter,
               {ev_expr}, {tier_expr},
               e.chapter_id, c.number AS chapter_number, e.paragraph_id,
               p.position AS paragraph_position, e.quote_text
        FROM facts f
        JOIN evidences e ON e.id = f.evidence_id
        JOIN chapters c ON c.id = e.chapter_id
        LEFT JOIN paragraphs p ON p.id = e.paragraph_id
        WHERE f.story_id = ? AND f.review_status = 'approved' AND e.status = 'valid'
        ORDER BY f.start_chapter ASC
        """,
        (story_id,),
    ).fetchall()
    power_terms = ("quyền", "luật", "thỏa thuận", "nô lệ", "chủ nhân", "ra lệnh", "chi phối", "phụ thuộc", "bạn gái", "đồng minh", "kẻ thù")
    for rr in rel_rows:
        rd = dict(rr)
        hay = _norm_lower(f"{rd['subject_name']} {rd['predicate']} {rd['object_name']} {rd['quote_text']}")
        kw_hits = _keyword_match_count(hay, keywords)
        if not is_abstract and not _passes_keyword_coverage(kw_hits, len(keywords)):
            continue
        is_rel_match = any(t in hay for t in power_terms) and (is_abstract or kw_hits > 0)
        is_edge_match = (
            _norm_lower(str(rd["subject_name"] or "")) in matched_edge_names
            or _norm_lower(str(rd["object_name"] or "")) in matched_edge_names
        )
        tier = str(rd.get("fact_tier") or "core")
        if tier == "detail" and kw_hits == 0:
            continue
        score = (
            kw_hits * 3.0
            + (4.0 if is_edge_match else 0.0)
            + (1.5 if is_rel_match else 0.0)
            + (-2.5 if tier == "detail" else 1.0)
        )
        if score < MIN_CITATION_SCORE:
            continue
        obj_part = f" — {rd['object_name']}" if rd["object_name"] else ""
        ev_type = str(rd.get("evidence_type") or "narrator")
        cit = QaCitation(
            source_type="relationship_profile",
            summary=f"{rd['subject_name']} — {rd['predicate']}{obj_part} (Ch. {rd['chapter_number']})",
            chapter_id=str(rd["chapter_id"]),
            chapter_number=int(rd["chapter_number"]),
            paragraph_id=rd["paragraph_id"],
            paragraph_position=rd["paragraph_position"],
            quote_text=str(rd["quote_text"]),
            evidence_type=ev_type,
        )
        scored_citations.append((score, cit))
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
        kw_hits = _keyword_match_count(hay, keywords)
        if not is_abstract and not _passes_keyword_coverage(kw_hits, len(keywords)):
            continue
        if keywords and kw_hits == 0 and not (is_abstract and ("tuyến" in lower_q or "diễn biến" in lower_q or "quyền" in lower_q)):
            continue
        inferences.append(
            f"Ghi chú tuyến “{td['thread_name']}” (Ch. {td['chapter_number']}): {td['summary']} "
            "(chưa đối chiếu câu gốc)."
        )

    return scored_citations, manifest, inferences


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


def _synthesize_abstract_conclusion(
    lower_q: str,
    citations: list[QaCitation],
    inferences: list[str],
) -> str:
    """Tổng hợp câu trả lời theo chủ thể cho câu hỏi trừu tượng, bám chặt căn cứ."""
    groups: dict[str, list[QaCitation]] = {}
    for cit in citations:
        raw_head = cit.summary.split("—")[0].split(":")[0].strip()
        actor = raw_head if 1 <= len(raw_head) <= 40 else "Khác"
        groups.setdefault(actor, []).append(cit)

    ranked = sorted(groups.items(), key=lambda item: (-len(item[1]), min(c.chapter_number for c in item[1])))
    parts: list[str] = []
    for actor, items in ranked[:4]:
        chaps = sorted({c.chapter_number for c in items})
        chap_label = f"Ch.{chaps[0]}" if len(chaps) == 1 else f"Ch.{chaps[0]}–{chaps[-1]}"
        sample = items[0].summary.strip().rstrip(".")
        parts.append(f"{actor} ({len(items)} căn cứ, {chap_label}: {sample})")

    if any(k in lower_q for k in ("ai biết", "biết gì", "bí mật")):
        heading = "Tổng hợp ai biết gì"
    elif any(k in lower_q for k in ("nắm quyền", "quyền lực", "ai nắm", "chi phối", "cán cân")):
        heading = "Tổng hợp cán cân/quyền lực"
    else:
        heading = "Tổng hợp theo chủ thể"

    conclusion = f"{heading} từ {len(citations)} căn cứ mạnh: {'; '.join(parts)}."
    if inferences:
        conclusion += f" Ghi chú suy luận: {inferences[0].strip().rstrip('.')}."
    return conclusion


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
                answer="Chưa có manh mối đang chờ với câu gốc hợp lệ để đối chiếu.",
                citations=[],
                conclusion="Chưa đủ bằng chứng hợp lệ để trả lời về manh mối đang chờ.",
                missing_data=["Hãy kiểm tra các manh mối đang chờ và câu gốc của chúng."],
            )
        summary_lines = "; ".join(c.summary for c in citations)
        manifest = _build_manifest_from_citations(citations)
        return QaAnswerResponse(
            story_id=story_id,
            question=cleaned,
            found=True,
            answer=f"Có {len(citations)} kết quả: {summary_lines}.",
            citations=citations[:MAX_STRONG_CITATIONS],
            conclusion=f"Có {len(citations)} manh mối đang treo trong truyện.",
            evidence_summary=[f"Ch. {c.chapter_number}: {c.summary}" for c in citations[:MAX_STRONG_CITATIONS]],
            inferences=[],
            missing_data=[],
            source_manifest=manifest,
            retrieval_mode="specific",
        )

    is_abstract = any(trig in lower_q for trig in ABSTRACT_TRIGGERS)
    keywords = _extract_keywords(cleaned)
    know_cits = _query_knowledge_citations(conn, story_id, keywords)
    scored_pool: list[tuple[float, QaCitation]] = [
        (len(keywords) * 3.5 + 3.0 if keywords else 4.0, kc) for kc in know_cits
    ] + _query_fact_citations(conn, story_id, keywords)

    abstract_scored: list[tuple[float, QaCitation]] = []
    abstract_manifest: list[SourceManifestEntry] = []
    inferences: list[str] = []
    if is_abstract or not scored_pool:
        abstract_scored, abstract_manifest, inferences = _query_abstract_profile_citations(
            conn, story_id, keywords, lower_q, is_abstract
        )
        scored_pool.extend(abstract_scored)

    if not scored_pool:
        for fts_cit in _query_fts_citations(conn, story_id, keywords):
            hay = _norm_lower(fts_cit.quote_text)
            matched = _keyword_match_count(hay, keywords)
            if _passes_keyword_coverage(matched, len(keywords)):
                score = matched * 3.0 + (1.5 if len(keywords) >= 2 else 1.0)
                if score >= MIN_CITATION_SCORE:
                    scored_pool.append((score, fts_cit))

    scored_pool.sort(key=lambda item: (-item[0], item[1].chapter_number))
    citations: list[QaCitation] = []
    seen_quotes: set[str] = set()
    for _, cit in scored_pool:
        q_key = cit.quote_text.strip()
        if q_key in seen_quotes:
            continue
        seen_quotes.add(q_key)
        citations.append(cit)
        if len(citations) >= MAX_STRONG_CITATIONS:
            break

    if not citations:
        return QaAnswerResponse(
            story_id=story_id,
            question=cleaned,
            found=False,
            answer="Không có dữ liệu trong truyện đang chọn cho câu hỏi này.",
            citations=[],
            conclusion="Chưa có dữ kiện đủ căn cứ trong truyện cho câu hỏi này.",
            evidence_summary=[],
            inferences=inferences,
            missing_data=["Chưa có câu gốc hợp lệ để đối chiếu câu hỏi; các ghi chú chỉ là thông tin tham khảo."],
            source_manifest=[],
            retrieval_mode="abstract_hybrid" if is_abstract else "specific",
        )

    manifest = _build_manifest_from_citations(citations, abstract_manifest)
    ev_summary = [
        f"Ch. {c.chapter_number}"
        + (f", đoạn {c.paragraph_position}" if c.paragraph_position else "")
        + f" [{c.evidence_type}]: {c.summary}"
        for c in citations[:MAX_STRONG_CITATIONS]
    ]
    conclusion = (
        _synthesize_abstract_conclusion(lower_q, citations, inferences)
        if is_abstract
        else f"Tìm thấy {len(citations)} căn cứ mạnh: {'; '.join(c.summary for c in citations[:MAX_STRONG_CITATIONS])}."
    )

    missing: list[str] = []
    if is_abstract and not inferences:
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
