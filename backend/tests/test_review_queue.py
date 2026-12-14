"""Kiểm thử hàng chờ duyệt dữ kiện mơ hồ (Thẻ #7)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_review_queue.sqlite3"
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
            "Chương 1: Bóng tối\n\n"
            "Có lẽ Hắc Y Nhân chính là sư huynh năm xưa.\n\n"
            "Lâm Phong giữ chặt thanh kiếm gỗ."
        )
        story_b = (
            "Chương 1: Khác truyện\n\n"
            "Người lạ mặt có thể là thám tử."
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


def test_uncertain_facts_enter_review_queue_and_persist_approve_or_reject(client_with_stories):
    test_client = client_with_stories

    char_id = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Hắc Y Nhân", "aliases": []},
    ).json()["id"]

    # Nạp 2 dữ kiện chưa chắc chắn (hợp lệ bằng chứng) + 1 dữ kiện sai bằng chứng
    imp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                {
                    "subject": "Hắc Y Nhân",
                    "relation": "nghi là",
                    "object": "sư huynh năm xưa",
                    "start_chapter": 1,
                    "certainty": "uncertain",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Có lẽ Hắc Y Nhân chính là sư huynh năm xưa.",
                    },
                },
                {
                    "subject": "Hắc Y Nhân",
                    "relation": "suy đoán ở",
                    "object": "quán trọ",
                    "start_chapter": 1,
                    "certainty": "inferred",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 2,
                        "quote_text": "Lâm Phong giữ chặt thanh kiếm gỗ.",
                    },
                },
                {
                    "subject": "Hắc Y Nhân",
                    "relation": "bịa",
                    "object": "không có",
                    "start_chapter": 1,
                    "certainty": "uncertain",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Câu không tồn tại trong văn bản.",
                    },
                },
            ]
        },
    )
    assert imp.status_code == 200
    assert imp.json()["accepted_count"] == 2
    assert imp.json()["rejected_count"] == 1

    # Nạp 1 dữ kiện chưa chắc chắn vào Truyện B để kiểm tra cô lập
    test_client.post(
        "/api/stories/truyen-b/facts/import",
        json={
            "facts": [
                {
                    "subject": "Người lạ mặt",
                    "relation": "có thể là",
                    "object": "thám tử",
                    "start_chapter": 1,
                    "certainty": "uncertain",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Người lạ mặt có thể là thám tử.",
                    },
                }
            ]
        },
    )

    queue_a = test_client.get(
        "/api/stories/truyen-a/facts/review-queue", params={"status": "pending"}
    ).json()["facts"]
    assert len(queue_a) == 2
    assert queue_a[0]["chapter_number"] == 1
    assert queue_a[0]["paragraph_position"] == 1
    assert queue_a[0]["quote_text"] == "Có lẽ Hắc Y Nhân chính là sư huynh năm xưa."

    # Chưa duyệt -> trang nhân vật chưa hiện 2 dữ kiện mơ hồ này
    char_before = test_client.get(f"/api/stories/truyen-a/characters/{char_id}").json()
    assert char_before["facts"] == []

    # Duyệt mục 1, bỏ mục 2
    f1_id = queue_a[0]["id"]
    f2_id = queue_a[1]["id"]
    r1 = test_client.post(
        f"/api/stories/truyen-a/facts/{f1_id}/review",
        json={"decision": "approved", "note": "Khớp mạch truyện"},
    )
    assert r1.status_code == 200
    assert r1.json()["review_status"] == "approved"
    assert r1.json()["review_note"] == "Khớp mạch truyện"

    r2 = test_client.post(
        f"/api/stories/truyen-a/facts/{f2_id}/review",
        json={"decision": "rejected", "note": "Bằng chứng không nói tới Hắc Y Nhân"},
    )
    assert r2.status_code == 200
    assert r2.json()["review_status"] == "rejected"

    # Hàng chờ Truyện A đã trống; Truyện B vẫn còn nguyên 1 mục
    assert (
        test_client.get(
            "/api/stories/truyen-a/facts/review-queue", params={"status": "pending"}
        ).json()["facts"]
        == []
    )
    assert (
        len(
            test_client.get(
                "/api/stories/truyen-b/facts/review-queue", params={"status": "pending"}
            ).json()["facts"]
        )
        == 1
    )

    # Mở lại vẫn thấy đúng quyết định đã ghi, và mục đã duyệt hiện trên trang nhân vật
    approved = test_client.get(
        "/api/stories/truyen-a/facts/review-queue", params={"status": "approved"}
    ).json()["facts"]
    rejected = test_client.get(
        "/api/stories/truyen-a/facts/review-queue", params={"status": "rejected"}
    ).json()["facts"]
    assert [f["id"] for f in approved] == [f1_id]
    assert [f["id"] for f in rejected] == [f2_id]

    char_after = test_client.get(f"/api/stories/truyen-a/characters/{char_id}").json()
    assert [f["id"] for f in char_after["facts"]] == [f1_id]


def test_review_cross_story_fact_returns_404(client_with_stories):
    test_client = client_with_stories
    imp = test_client.post(
        "/api/stories/truyen-b/facts/import",
        json={
            "facts": [
                {
                    "subject": "Người lạ mặt",
                    "relation": "có thể là",
                    "object": "thám tử",
                    "start_chapter": 1,
                    "certainty": "uncertain",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Người lạ mặt có thể là thám tử.",
                    },
                }
            ]
        },
    ).json()
    fact_b_id = imp["accepted"][0]["id"]

    resp = test_client.post(
        f"/api/stories/truyen-a/facts/{fact_b_id}/review",
        json={"decision": "approved", "note": ""},
    )
    assert resp.status_code == 404


def test_inline_fact_update_and_one_click_alias_merge(client_with_stories):
    test_client = client_with_stories
    c1 = test_client.post("/api/stories/truyen-a/characters", json={"primary_name": "Lâm Phong", "aliases": []}).json()
    c2 = test_client.post("/api/stories/truyen-a/characters", json={"primary_name": "Hắc Y Nhân", "aliases": []}).json()
    assert c1["id"] != c2["id"]

    imp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                {
                    "subject": "Hắc Y Nhân",
                    "relation": "nghi ngờ",
                    "object": "gián điệp",
                    "start_chapter": 1,
                    "certainty": "uncertain",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Có lẽ Hắc Y Nhân chính là sư huynh năm xưa.",
                    },
                }
            ]
        },
    ).json()
    fact_id = imp["accepted"][0]["id"]

    upd = test_client.put(
        f"/api/stories/truyen-a/facts/{fact_id}",
        json={
            "subject": "Lâm Phong",
            "relation": "biết",
            "object": "mật mã cũ",
            "certainty": "confirmed",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["subject"] == "Lâm Phong"
    assert upd.json()["certainty"] == "confirmed"

    merged = test_client.post(
        "/api/stories/truyen-a/characters/merge-alias",
        json={"alias_name": "Hắc Y Nhân", "target_character_id": c1["id"]},
    )
    assert merged.status_code == 200
    assert merged.json()["merged_alias"] == "Hắc Y Nhân"
    chars = test_client.get("/api/stories/truyen-a/characters").json()["characters"]
    assert len(chars) == 1
    assert "Hắc Y Nhân" in chars[0]["aliases"]
