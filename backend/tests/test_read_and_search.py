"""Kiểm thử đọc chương gốc và tìm kiếm toàn truyện bằng SQLite FTS5 (Thẻ #3)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_two_stories(tmp_path: Path):
    db_path = tmp_path / "test_search.sqlite3"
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
            "Chương 1: Đêm đầu\n\n"
            "Ngoài sân gió thổi mạnh qua mái hiên.\n\n"
            "Lâm Phong nhặt mảnh ngọc vỡ dưới chân cột.\n\n"
            "Chương 2: Sáng hôm sau\n\n"
            "Tô Mộc hỏi về nguồn gốc mảnh ngọc vỡ ấy.\n\n"
            "Không ai trong quán trọ nhận ra dấu vết."
        )
        story_b = (
            "Chương 1: Phố vắng\n\n"
            "Trong tủ kính cũng có một mảnh ngọc vỡ tương tự."
        )

        r_a = test_client.post(
            "/api/stories/truyen-a/chapters/import",
            files=[("files", ("a.txt", story_a.encode("utf-8"), "text/plain"))],
        )
        r_b = test_client.post(
            "/api/stories/truyen-b/chapters/import",
            files=[("files", ("b.txt", story_b.encode("utf-8"), "text/plain"))],
        )
        assert r_a.status_code == 200
        assert r_b.status_code == 200
        yield test_client


def test_search_finds_phrase_across_chapters_and_isolates_story(client_with_two_stories):
    test_client = client_with_two_stories

    resp_a = test_client.get("/api/stories/truyen-a/search", params={"q": "mảnh ngọc vỡ"})
    assert resp_a.status_code == 200
    data_a = resp_a.json()
    assert data_a["story_id"] == "truyen-a"
    assert data_a["total_matches"] == 2
    assert [hit["chapter_number"] for hit in data_a["results"]] == [1, 2]
    assert all("mảnh ngọc vỡ" in hit["content"] for hit in data_a["results"])

    resp_b = test_client.get("/api/stories/truyen-b/search", params={"q": "mảnh ngọc vỡ"})
    assert resp_b.status_code == 200
    data_b = resp_b.json()
    assert data_b["story_id"] == "truyen-b"
    assert data_b["total_matches"] == 1
    assert data_b["results"][0]["chapter_number"] == 1


def test_read_chapter_detail_returns_exact_paragraphs_matching_search_hit(client_with_two_stories):
    test_client = client_with_two_stories

    search_resp = test_client.get("/api/stories/truyen-a/search", params={"q": "mảnh ngọc vỡ"})
    assert search_resp.status_code == 200
    first_hit = search_resp.json()["results"][0]

    chap_resp = test_client.get(
        f"/api/stories/truyen-a/chapters/{first_hit['chapter_id']}"
    )
    assert chap_resp.status_code == 200
    chap = chap_resp.json()
    assert chap["number"] == 1
    assert chap["title"] == "Chương 1: Đêm đầu"
    matching = [p for p in chap["paragraphs"] if p["id"] == first_hit["paragraph_id"]]
    assert len(matching) == 1
    assert matching[0]["content"] == "Lâm Phong nhặt mảnh ngọc vỡ dưới chân cột."
    assert matching[0]["position"] == first_hit["paragraph_position"]


def test_search_handles_special_punctuation_and_empty_query(client_with_two_stories):
    test_client = client_with_two_stories

    empty_resp = test_client.get("/api/stories/truyen-a/search", params={"q": "   "})
    assert empty_resp.status_code == 200
    assert empty_resp.json()["total_matches"] == 0

    punct_resp = test_client.get(
        "/api/stories/truyen-a/search", params={"q": 'chân cột.'}
    )
    assert punct_resp.status_code == 200
    assert punct_resp.json()["total_matches"] == 1


def test_read_chapter_from_other_story_returns_404(client_with_two_stories):
    test_client = client_with_two_stories
    chapters_b = test_client.get("/api/stories/truyen-b/chapters").json()["chapters"]
    chap_b_id = chapters_b[0]["id"]

    resp = test_client.get(f"/api/stories/truyen-a/chapters/{chap_b_id}")
    assert resp.status_code == 404


def test_chapter_entity_links_and_profile_at_chapter(client_with_two_stories):
    test_client = client_with_two_stories
    char_res = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Lâm Phong", "aliases": ["Phong ca"]},
    )
    assert char_res.status_code == 200
    char_id = char_res.json()["id"]

    # Nạp 2 dữ kiện: 1 ở chương 1, 1 ở chương 2
    imp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "nhặt",
                    "object": "mảnh ngọc vỡ",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 2,
                        "quote_text": "Lâm Phong nhặt mảnh ngọc vỡ dưới chân cột.",
                    },
                },
                {
                    "subject": "Tô Mộc",
                    "relation": "hỏi về",
                    "object": "Lâm Phong",
                    "start_chapter": 2,
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Tô Mộc hỏi về nguồn gốc mảnh ngọc vỡ ấy.",
                    },
                },
            ],
            "only_first_5_chapters": False,
        },
    )
    assert imp.status_code == 200
    assert imp.json()["accepted_count"] == 2

    chapters_a = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    chap1 = test_client.get(f"/api/stories/truyen-a/chapters/{chapters_a[0]['id']}").json()
    assert any(
        link["entity_id"] == char_id and "Phong ca" in link["aliases"]
        for link in chap1["entity_links"]
    )

    # Hồ sơ tại chương 1 chỉ thấy dữ kiện <= chương 1
    prof1 = test_client.get(
        f"/api/stories/truyen-a/entities/{char_id}/profile",
        params={"at_chapter": 1},
    )
    assert prof1.status_code == 200
    p1 = prof1.json()
    assert p1["at_chapter"] == 1
    assert len(p1["recent_facts"]) == 1
    assert p1["latest_quote"] == "Lâm Phong nhặt mảnh ngọc vỡ dưới chân cột."
    assert p1["latest_quote_chapter"] == 1
