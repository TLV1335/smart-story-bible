"""Hỏi đáp tiếng Việt trên dữ kiện đã lưu và SQLite FTS5, không cần AI."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from app.schemas import QaAnswerResponse, QaCitation
from app.text_processing import normalize_for_match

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


def _query_fact_citations(
    conn: sqlite3.Connection, story_id: str, keywords: list[str]
) -> list[QaCitation]:
    rows = conn.execute(
        """
        SELECT
            f.subject_name,
            f.predicate,
            f.object_name,
            f.start_chapter,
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
            )
        )
    return citations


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


def answer_question(conn: sqlite3.Connection, story_id: str, question: str) -> QaAnswerResponse:
    cleaned = question.strip()
    if not cleaned:
        return QaAnswerResponse(
            story_id=story_id,
            question=question,
            found=False,
            answer="Vui lòng nhập câu hỏi.",
            citations=[],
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
            )
        summary_lines = "; ".join(c.summary for c in citations)
        return QaAnswerResponse(
            story_id=story_id,
            question=cleaned,
            found=True,
            answer=f"Có {len(citations)} kết quả: {summary_lines}.",
            citations=citations,
        )

    keywords = _extract_keywords(cleaned)
    citations = (
        _query_knowledge_citations(conn, story_id, keywords)
        + _query_fact_citations(conn, story_id, keywords)
    )
    if not citations:
        citations = _query_fts_citations(conn, story_id, keywords)

    if not citations:
        return QaAnswerResponse(
            story_id=story_id,
            question=cleaned,
            found=False,
            answer="Không có dữ liệu trong truyện đang chọn cho câu hỏi này.",
            citations=[],
        )

    summary_lines = "; ".join(c.summary for c in citations[:5])
    return QaAnswerResponse(
        story_id=story_id,
        question=cleaned,
        found=True,
        answer=f"Tìm thấy {len(citations)} dữ kiện đối chiếu: {summary_lines}.",
        citations=citations,
    )
