"""Kiểm thử cảnh báo manh mối gieo lâu chưa trả (Thẻ #10)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_forgotten_clues.sqlite3"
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

        chapters_a = "\n\n".join(
            f"Chương {i}: Diễn biến {i}\n\nNội dung chương {i} của truyện A."
            for i in range(1, 11)
        )
        chapters_b = "Chương 1: Mở đầu\n\nNội dung chương 1 của truyện B."

        assert (
            test_client.post(
                "/api/stories/truyen-a/chapters/import",
                files=[("files", ("a.txt", chapters_a.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        assert (
            test_client.post(
                "/api/stories/truyen-b/chapters/import",
                files=[("files", ("b.txt", chapters_b.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        yield test_client


def test_forgotten_clues_respects_threshold_resolution_and_story_isolation(client_with_stories):
    test_client = client_with_stories

    chaps_a = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    ch1_a = test_client.get(f"/api/stories/truyen-a/chapters/{chaps_a[0]['id']}").json()
    ch7_a = test_client.get(f"/api/stories/truyen-a/chapters/{chaps_a[6]['id']}").json()

    # Manh mối ở Ch.1 (tính đến Ch.10 là 9 chương trôi qua) và Ch.7 (3 chương trôi qua)
    clue_old = test_client.post(
        "/api/stories/truyen-a/clues",
        json={
            "chapter_id": ch1_a["id"],
            "paragraph_id": ch1_a["paragraphs"][0]["id"],
            "content": "Bí ẩn chương 1",
            "quote_text": "Nội dung chương 1 của truyện A.",
        },
    ).json()
    test_client.post(
        "/api/stories/truyen-a/clues",
        json={
            "chapter_id": ch7_a["id"],
            "paragraph_id": ch7_a["paragraphs"][0]["id"],
            "content": "Chi tiết mới chương 7",
            "quote_text": "Nội dung chương 7 của truyện A.",
        },
    )

    # Đặt ngưỡng = 5 chương -> chỉ manh mối Ch.1 (9 > 5) bị cảnh báo
    upd = test_client.put(
        "/api/stories/truyen-a/clues/threshold",
        json={"threshold": 5},
    )
    assert upd.status_code == 200
    data = upd.json()
    assert data["threshold"] == 5
    assert data["current_chapter"] == 10
    assert len(data["forgotten_clues"]) == 1
    assert data["forgotten_clues"][0]["id"] == clue_old["id"]
    assert data["forgotten_clues"][0]["chapters_elapsed"] == 9

    # Truyện B không bị ảnh hưởng bởi ngưỡng hoặc manh mối của Truyện A
    b_forgotten = test_client.get("/api/stories/truyen-b/clues/forgotten").json()
    assert b_forgotten["threshold"] == 10
    assert b_forgotten["forgotten_clues"] == []

    # Đánh dấu đã trả ở chương 10 -> rời khỏi danh sách cảnh báo ngay
    test_client.post(
        f"/api/stories/truyen-a/clues/{clue_old['id']}/resolve",
        json={"resolved_chapter": 10},
    )
    after_resolve = test_client.get("/api/stories/truyen-a/clues/forgotten").json()
    assert after_resolve["forgotten_clues"] == []
