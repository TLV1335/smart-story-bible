"""Kiểm thử tri thức của nhân vật theo chương và bằng chứng (Thẻ #8)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_story(tmp_path: Path):
    db_path = tmp_path / "test_knowledge.sqlite3"
    app = create_app(db_path=db_path)
    with TestClient(app) as test_client:
        conn = get_connection(db_path)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-a", "Truyện A", "Waku"),
                )
        finally:
            conn.close()

        story_text = (
            "Chương 1: Khởi đầu\n\n"
            "Lâm Phong và Tô Mộc cùng đứng trước cổng thành. Lâm Phong đọc mật thư và biết kho báu ở núi Bắc.\n\n"
            "Chương 2: Tiết lộ\n\n"
            "Đến tận lúc này Tô Mộc mới nghe kể lại chuyện kho báu ở núi Bắc."
        )
        assert (
            test_client.post(
                "/api/stories/truyen-a/chapters/import",
                files=[("files", ("a.txt", story_text.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        yield test_client


def test_knowledge_isolates_per_character_even_when_co_mentioned(client_with_story):
    test_client = client_with_story

    lam_id = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Lâm Phong", "aliases": []},
    ).json()["id"]
    to_id = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Tô Mộc", "aliases": []},
    ).json()["id"]

    chaps = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    ch1 = test_client.get(f"/api/stories/truyen-a/chapters/{chaps[0]['id']}").json()
    ch2 = test_client.get(f"/api/stories/truyen-a/chapters/{chaps[1]['id']}").json()

    # Chương 1 nhắc cả Lâm Phong và Tô Mộc, nhưng chỉ Lâm Phong biết bí mật ở Chương 1
    k1 = test_client.post(
        f"/api/stories/truyen-a/characters/{lam_id}/knowledge",
        json={
            "knowledge_content": "Kho báu nằm ở núi Bắc",
            "chapter_id": ch1["id"],
            "paragraph_id": ch1["paragraphs"][0]["id"],
            "quote_text": "Lâm Phong đọc mật thư và biết kho báu ở núi Bắc.",
        },
    )
    assert k1.status_code == 200
    assert k1.json()["known_from_chapter"] == 1

    # Tô Mộc chưa biết ở Chương 1 dù cùng được nhắc tên
    to_detail_before = test_client.get(f"/api/stories/truyen-a/characters/{to_id}").json()
    assert to_detail_before["knowledge"] == []

    # Chương 2 mới ghi nhận Tô Mộc biết cùng bí mật đó
    k2 = test_client.post(
        f"/api/stories/truyen-a/characters/{to_id}/knowledge",
        json={
            "knowledge_content": "Kho báu nằm ở núi Bắc",
            "chapter_id": ch2["id"],
            "paragraph_id": ch2["paragraphs"][0]["id"],
            "quote_text": "Đến tận lúc này Tô Mộc mới nghe kể lại chuyện kho báu ở núi Bắc.",
        },
    )
    assert k2.status_code == 200
    assert k2.json()["known_from_chapter"] == 2

    lam_detail = test_client.get(f"/api/stories/truyen-a/characters/{lam_id}").json()
    to_detail = test_client.get(f"/api/stories/truyen-a/characters/{to_id}").json()

    assert len(lam_detail["knowledge"]) == 1
    assert lam_detail["knowledge"][0]["known_from_chapter"] == 1
    assert lam_detail["knowledge"][0]["chapter_id"] == ch1["id"]
    assert lam_detail["knowledge"][0]["paragraph_id"] == ch1["paragraphs"][0]["id"]

    assert len(to_detail["knowledge"]) == 1
    assert to_detail["knowledge"][0]["known_from_chapter"] == 2
    assert to_detail["knowledge"][0]["chapter_id"] == ch2["id"]
    assert to_detail["knowledge"][0]["paragraph_id"] == ch2["paragraphs"][0]["id"]


def test_knowledge_rejects_invalid_quote_and_unknown_character(client_with_story):
    test_client = client_with_story
    lam_id = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Lâm Phong", "aliases": []},
    ).json()["id"]
    chaps = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    ch1 = test_client.get(f"/api/stories/truyen-a/chapters/{chaps[0]['id']}").json()

    bad_quote = test_client.post(
        f"/api/stories/truyen-a/characters/{lam_id}/knowledge",
        json={
            "knowledge_content": "Bí mật bịa",
            "chapter_id": ch1["id"],
            "paragraph_id": ch1["paragraphs"][0]["id"],
            "quote_text": "Câu không hề tồn tại trong đoạn.",
        },
    )
    assert bad_quote.status_code == 400

    unknown_char = test_client.post(
        "/api/stories/truyen-a/characters/khong-ton-tai/knowledge",
        json={
            "knowledge_content": "Kho báu nằm ở núi Bắc",
            "chapter_id": ch1["id"],
            "paragraph_id": ch1["paragraphs"][0]["id"],
            "quote_text": "Lâm Phong đọc mật thư và biết kho báu ở núi Bắc.",
        },
    )
    assert unknown_char.status_code == 404


def test_three_knowledge_layers_and_foreshadowing_gaps(client_with_story):
    test_client = client_with_story
    test_client.post("/api/stories/truyen-a/characters", json={"primary_name": "Lâm Phong", "aliases": []})
    imp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "giữ",
                    "object": "mật thư",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "world_truth": "Mật thư là bẫy của kẻ thù",
                    "character_knowledge_note": "Lâm Phong tưởng đó là bản đồ kho báu thật",
                    "reader_seen_note": "Độc giả thấy dấu ấn kẻ thù trên phong bì",
                    "reader_seen_chapter": 2,
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Lâm Phong đọc mật thư và biết kho báu ở núi Bắc.",
                    },
                }
            ],
            "only_first_5_chapters": False,
        },
    )
    assert imp.status_code == 200
    fact = imp.json()["accepted"][0]
    assert fact["has_foreshadowing_gap"] is True

    gaps = test_client.get("/api/stories/truyen-a/foreshadowing-gaps").json()
    assert gaps["total_gaps"] == 1
    assert gaps["items"][0]["world_truth"] == "Mật thư là bẫy của kẻ thù"

    # Khi cập nhật đồng bộ cả 3 lớp cùng mốc chương 1 -> hết treo phục bút
    upd = test_client.put(
        f"/api/stories/truyen-a/facts/{fact['id']}/layers",
        json={
            "world_truth": "Mật thư là bẫy",
            "character_knowledge_note": "Mật thư là bẫy",
            "reader_seen_note": "Mật thư là bẫy",
            "reader_seen_chapter": 1,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["has_foreshadowing_gap"] is False
    assert test_client.get("/api/stories/truyen-a/foreshadowing-gaps").json()["total_gaps"] == 0
