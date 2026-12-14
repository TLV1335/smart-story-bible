"""Kiểm thử vector hóa đoạn truyện trên máy và tìm kiếm theo ý nghĩa (Thẻ #12)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_vectors.sqlite3"
    app = create_app(db_path=db_path)
    with TestClient(app) as test_client:
        conn = get_connection(db_path)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-a", "Truyện A", "Waku"),
                )
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-b", "Truyện B", "Waku"),
                )
        finally:
            conn.close()

        story_a = (
            "Chương 1: Khởi đầu\n\n"
            "Mặt trời vừa lên, chim hót líu lo trên cành cây trước sân.\n\n"
            "Chương 2: Biến cố\n\n"
            "Sư phụ ngã xuống giữa vòng vây, không còn chút hơi thở."
        )
        story_b = (
            "Chương 1: Truyện khác\n\n"
            "Lính canh tắt thở ngay trước cổng thành của truyện khác."
        )
        assert (
            test_client.post(
                "/api/stories/truyen-a/chapters/import",
                files=[("files", ("a.txt", story_a.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        assert (
            test_client.post(
                "/api/stories/truyen-b/chapters/import",
                files=[("files", ("b.txt", story_b.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        yield test_client


def test_local_vector_index_and_semantic_search_without_keyword_overlap(client_with_stories):
    test_client = client_with_stories

    idx_a = test_client.post("/api/stories/truyen-a/vectors/index")
    assert idx_a.status_code == 200
    assert idx_a.json()["indexed_count"] == 2
    assert idx_a.json()["offline"] is True

    idx_b = test_client.post("/api/stories/truyen-b/vectors/index")
    assert idx_b.status_code == 200
    assert idx_b.json()["indexed_count"] == 1

    # Câu hỏi không trùng từ khóa ("đã chết", "tử trận") với đoạn "ngã xuống... không còn chút hơi thở"
    search_resp = test_client.get(
        "/api/stories/truyen-a/semantic-search",
        params={"q": "ai đã chết"},
    )
    assert search_resp.status_code == 200
    data = search_resp.json()
    assert data["story_id"] == "truyen-a"
    assert len(data["results"]) >= 1
    top_hit = data["results"][0]
    assert top_hit["chapter_number"] == 2
    assert "hơi thở" in top_hit["content"]
    assert top_hit["score"] > 0

    # Mở đúng đoạn gốc của Truyện A, không lẫn Truyện B
    chap = test_client.get(f"/api/stories/truyen-a/chapters/{top_hit['chapter_id']}").json()
    assert any(p["id"] == top_hit["paragraph_id"] for p in chap["paragraphs"])
