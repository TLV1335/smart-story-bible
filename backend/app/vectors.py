"""Vector hóa đoạn truyện hoàn toàn trên máy bằng mô hình nhúng tiếng Việt cục bộ."""

from __future__ import annotations

import json
import math
import os
import sqlite3
from pathlib import Path
from typing import Any

from app.schemas import (
    EmbeddingStatusResponse,
    SemanticHit,
    SemanticSearchResponse,
    VectorIndexResponse,
)

LOCAL_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_SIZE_LABEL = "~220 MB (ONNX 384 chiều, chạy CPU)"
MODEL_LICENSE = "Apache-2.0"
INSTALL_COMMAND = (
    ".venv/bin/python -m pip install -r backend/requirements-embeddings.txt && "
    ".venv/bin/python scripts/setup_local_embeddings.py"
)

_EMBEDDER_CACHE: dict[str, Any] = {}


class EmbeddingNotReadyError(RuntimeError):
    """Ném ra khi chưa cài đặt hoặc chưa tải mô hình nhúng cục bộ."""


def resolve_model_cache_dir() -> Path:
    env_dir = os.environ.get("STORY_BIBLE_MODEL_CACHE_DIR")
    if env_dir:
        return Path(env_dir)
    return Path(__file__).resolve().parents[2] / "private-data" / "models"


def _l2_normalize(vec: list[float]) -> list[float]:
    magnitude = math.sqrt(sum(v * v for v in vec))
    if magnitude <= 0.0:
        return vec
    return [v / magnitude for v in vec]


def _load_local_embedder() -> Any:
    cache_dir = resolve_model_cache_dir()
    cache_key = f"{LOCAL_MODEL_NAME}:{cache_dir}"
    if cache_key in _EMBEDDER_CACHE:
        return _EMBEDDER_CACHE[cache_key]

    try:
        from fastembed import TextEmbedding
    except ImportError as exc:
        raise EmbeddingNotReadyError(
            f"Chưa cài thư viện mô hình nhúng cục bộ. Chạy lệnh một lần: {INSTALL_COMMAND}"
        ) from exc

    if not cache_dir.exists() or not any(cache_dir.iterdir()):
        raise EmbeddingNotReadyError(
            f"Chưa tải mô hình nhúng {LOCAL_MODEL_NAME} về máy. Chạy lệnh một lần: {INSTALL_COMMAND}"
        )

    try:
        embedder = TextEmbedding(
            model_name=LOCAL_MODEL_NAME,
            cache_dir=str(cache_dir),
            local_files_only=True,
        )
    except Exception as exc:
        raise EmbeddingNotReadyError(
            f"Chưa sẵn sàng mô hình nhúng {LOCAL_MODEL_NAME} trên máy. Chạy lệnh một lần: {INSTALL_COMMAND}"
        ) from exc

    _EMBEDDER_CACHE[cache_key] = embedder
    return embedder


def get_embedding_status() -> EmbeddingStatusResponse:
    try:
        _load_local_embedder()
        return EmbeddingStatusResponse(
            ready=True,
            model_name=LOCAL_MODEL_NAME,
            size_label=MODEL_SIZE_LABEL,
            license=MODEL_LICENSE,
            install_command=INSTALL_COMMAND,
            message="Mô hình nhúng cục bộ đã sẵn sàng (chạy ngoại tuyến trên máy).",
        )
    except EmbeddingNotReadyError as exc:
        return EmbeddingStatusResponse(
            ready=False,
            model_name=LOCAL_MODEL_NAME,
            size_label=MODEL_SIZE_LABEL,
            license=MODEL_LICENSE,
            install_command=INSTALL_COMMAND,
            message=str(exc),
        )


def embed_texts_local(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    embedder = _load_local_embedder()
    raw_vecs = list(embedder.embed(texts))
    return [_l2_normalize([float(x) for x in vec]) for vec in raw_vecs]


def embed_text_local(text: str) -> list[float]:
    return embed_texts_local([text])[0]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def _upsert_rows_vectors(conn: sqlite3.Connection, story_id: str, rows: list[sqlite3.Row]) -> int:
    if not rows:
        return 0
    items: list[dict[str, Any]] = [dict(row) for row in rows]
    vectors = embed_texts_local([str(item["content"]) for item in items])
    for item, vec in zip(items, vectors):
        conn.execute(
            """
            INSERT INTO paragraph_vectors (paragraph_id, story_id, chapter_id, model_name, vector_json, updated_at)
            VALUES (?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(paragraph_id) DO UPDATE SET
                chapter_id = excluded.chapter_id,
                model_name = excluded.model_name,
                vector_json = excluded.vector_json,
                updated_at = datetime('now')
            """,
            (item["id"], story_id, item["chapter_id"], LOCAL_MODEL_NAME, json.dumps(vec)),
        )
    return len(items)


def refresh_chapter_vectors(conn: sqlite3.Connection, story_id: str, chapter_id: str) -> None:
    """Xóa vector cũ của chương khi sửa/nạp lại, và tạo lại nếu mô hình đã sẵn sàng."""
    conn.execute("DELETE FROM paragraph_vectors WHERE story_id = ? AND chapter_id = ?", (story_id, chapter_id))
    try:
        _load_local_embedder()
    except EmbeddingNotReadyError:
        return
    rows = conn.execute(
        "SELECT id, chapter_id, content FROM paragraphs WHERE story_id = ? AND chapter_id = ? ORDER BY position ASC",
        (story_id, chapter_id),
    ).fetchall()
    _upsert_rows_vectors(conn, story_id, rows)


def index_story_vectors(conn: sqlite3.Connection, story_id: str) -> VectorIndexResponse:
    rows = conn.execute(
        "SELECT id, chapter_id, content FROM paragraphs WHERE story_id = ? ORDER BY position ASC",
        (story_id,),
    ).fetchall()
    # Kiểm tra mô hình sẵn sàng trước khi ghi
    _load_local_embedder()
    with conn:
        conn.execute("DELETE FROM paragraph_vectors WHERE story_id = ?", (story_id,))
        count = _upsert_rows_vectors(conn, story_id, rows)
    return VectorIndexResponse(
        story_id=story_id,
        indexed_count=count,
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
        if score > 0.15:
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
