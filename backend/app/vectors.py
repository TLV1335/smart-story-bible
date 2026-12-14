"""Vector hóa đoạn truyện hoàn toàn trên máy và tìm kiếm theo ý nghĩa."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from typing import Any

from app.schemas import SemanticHit, SemanticSearchResponse, VectorIndexResponse
from app.text_processing import normalize_for_match

LOCAL_MODEL_NAME = "local-vi-concept-v1"
HASH_DIM = 96

CONCEPT_GROUPS: tuple[tuple[str, ...], ...] = (
    ("chết", "tử trận", "qua đời", "tắt thở", "hơi thở", "ngã xuống", "hy sinh", "mất mạng"),
    ("bí mật", "che giấu", "ẩn giấu", "tiết lộ", "mật thư", "không ai biết", "giấu kín"),
    ("kiếm", "đao", "vũ khí", "binh khí", "thanh kiếm", "cung tên", "dao găm"),
    ("vàng", "bạc", "ngân lượng", "tiền", "kho báu", "tài sản", "châu báu"),
    ("gặp mặt", "gặp gỡ", "hội ngộ", "chạm mặt", "tương phùng", "hẹn gặp"),
    ("bị thương", "chảy máu", "trọng thương", "vết thương", "đau đớn", "trúng độc"),
    ("đêm", "tối", "khuya", "trăng", "nửa đêm", "bóng đêm", "màn đêm"),
    ("rời đi", "lên đường", "bỏ chạy", "trốn", "xuất phát", "khởi hành"),
    ("phản bội", "bán đứng", "đâm sau lưng", "lừa dối", "gián điệp", "nội gián"),
    ("quán trọ", "tửu lâu", "miếu cổ", "phủ thành chủ", "sân tập", "cổng thành"),
)


def embed_text_local(text: str) -> list[float]:
    """Tạo vector nhúng chuẩn hóa L2 chạy thuần trên CPU, không gọi mạng."""
    norm = normalize_for_match(text).lower()
    vec = [0.0] * (HASH_DIM + len(CONCEPT_GROUPS))

    # Kênh 1: character 3-gram ổn định bằng SHA-256 (không phụ thuộc PYTHONHASHSEED)
    compact = re.sub(r"\s+", " ", norm)
    for idx in range(max(0, len(compact) - 2)):
        gram = compact[idx : idx + 3]
        bucket = int.from_bytes(hashlib.sha256(gram.encode("utf-8")).digest()[:2], "big") % HASH_DIM
        vec[bucket] += 1.0

    # Kênh 2: không gian khái niệm đồng nghĩa tiếng Việt (trọng số cao hơn để bắt nghĩa tương đồng)
    for c_idx, synonyms in enumerate(CONCEPT_GROUPS):
        hits = sum(1 for phrase in synonyms if phrase in norm)
        if hits > 0:
            vec[HASH_DIM + c_idx] = 3.0 * min(hits, 3)

    magnitude = math.sqrt(sum(v * v for v in vec))
    if magnitude == 0.0:
        return vec
    return [v / magnitude for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def index_story_vectors(conn: sqlite3.Connection, story_id: str) -> VectorIndexResponse:
    rows = conn.execute(
        "SELECT id, content FROM paragraphs WHERE story_id = ? ORDER BY position ASC",
        (story_id,),
    ).fetchall()
    with conn:
        for row in rows:
            data: dict[str, Any] = dict(row)
            vec_json = json.dumps(embed_text_local(data["content"]))
            conn.execute(
                """
                INSERT INTO paragraph_vectors (paragraph_id, story_id, model_name, vector_json, updated_at)
                VALUES (?, ?, ?, ?, datetime('now'))
                ON CONFLICT(paragraph_id) DO UPDATE SET
                    model_name = excluded.model_name,
                    vector_json = excluded.vector_json,
                    updated_at = datetime('now')
                """,
                (data["id"], story_id, LOCAL_MODEL_NAME, vec_json),
            )
    return VectorIndexResponse(
        story_id=story_id,
        indexed_count=len(rows),
        model_name=LOCAL_MODEL_NAME,
        offline=True,
    )


def semantic_search_story(
    conn: sqlite3.Connection,
    story_id: str,
    query: str,
    limit: int = 10,
) -> SemanticSearchResponse:
    cleaned = query.strip()
    if not cleaned:
        return SemanticSearchResponse(
            story_id=story_id, query=query, model_name=LOCAL_MODEL_NAME, results=[]
        )

    query_vec = embed_text_local(cleaned)
    rows = conn.execute(
        """
        SELECT
            v.paragraph_id,
            v.vector_json,
            c.id AS chapter_id,
            c.number AS chapter_number,
            c.title AS chapter_title,
            p.position AS paragraph_position,
            p.content AS content
        FROM paragraph_vectors v
        JOIN paragraphs p ON p.id = v.paragraph_id
        JOIN chapters c ON c.id = p.chapter_id
        WHERE v.story_id = ? AND p.story_id = ? AND c.story_id = ?
        """,
        (story_id, story_id, story_id),
    ).fetchall()

    scored: list[tuple[float, dict[str, Any]]] = []
    for row in rows:
        data: dict[str, Any] = dict(row)
        vec = json.loads(data["vector_json"])
        score = cosine_similarity(query_vec, vec)
        if score > 0.05:
            scored.append((score, data))

    scored.sort(key=lambda item: (-item[0], int(item[1]["chapter_number"]), int(item[1]["paragraph_position"])))
    hits = [
        SemanticHit(
            chapter_id=item["chapter_id"],
            chapter_number=int(item["chapter_number"]),
            chapter_title=item["chapter_title"],
            paragraph_id=item["paragraph_id"],
            paragraph_position=int(item["paragraph_position"]),
            content=item["content"],
            score=round(score, 4),
        )
        for score, item in scored[:limit]
    ]
    return SemanticSearchResponse(
        story_id=story_id,
        query=cleaned,
        model_name=LOCAL_MODEL_NAME,
        results=hits,
    )
