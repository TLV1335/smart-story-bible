"""Kiểm thử tạo manh mối thủ công từ đoạn văn, xem bằng chứng và đánh dấu đã trả (Thẻ #5)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_clues.sqlite3"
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
            "Chương 1: Đêm mưa\n\n"
            "Lâm Phong nhặt được chiếc chìa khóa đồng dưới bậc thềm.\n\n"
            "Chương 2: Quán trà\n\n"
            "Ông chủ quán nhận ra ký hiệu trên chiếc chìa khóa đồng."
        )
        story_b = (
            "Chương 1: Phố cũ\n\n"
            "Bức thư không người ký nằm trên bàn."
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


def test_create_clue_from_paragraph_and_resolve_isolates_story(client_with_stories):
    test_client = client_with_stories

    # Lấy đoạn 1 chương 1 của Truyện A
    chaps_a = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    chap1_a = test_client.get(f"/api/stories/truyen-a/chapters/{chaps_a[0]['id']}").json()
    para1_a = chap1_a["paragraphs"][0]

    # Lấy đoạn 1 chương 1 của Truyện B
    chaps_b = test_client.get("/api/stories/truyen-b/chapters").json()["chapters"]
    chap1_b = test_client.get(f"/api/stories/truyen-b/chapters/{chaps_b[0]['id']}").json()
    para1_b = chap1_b["paragraphs"][0]

    # Tạo manh mối ở Truyện A
    create_a = test_client.post(
        "/api/stories/truyen-a/clues",
        json={
            "chapter_id": chap1_a["id"],
            "paragraph_id": para1_a["id"],
            "content": "Nguồn gốc chiếc chìa khóa đồng",
            "quote_text": "Lâm Phong nhặt được chiếc chìa khóa đồng dưới bậc thềm.",
        },
    )
    assert create_a.status_code == 200
    clue_a = create_a.json()
    assert clue_a["status"] == "pending"
    assert clue_a["planted_chapter"] == 1
    assert clue_a["paragraph_id"] == para1_a["id"]
    assert clue_a["paragraph_position"] == 1
    assert clue_a["quote_text"] == "Lâm Phong nhặt được chiếc chìa khóa đồng dưới bậc thềm."

    # Tạo manh mối ở Truyện B
    create_b = test_client.post(
        "/api/stories/truyen-b/clues",
        json={
            "chapter_id": chap1_b["id"],
            "paragraph_id": para1_b["id"],
            "content": "Ai gửi bức thư không người ký",
            "quote_text": "Bức thư không người ký nằm trên bàn.",
        },
    )
    assert create_b.status_code == 200

    # Kiểm tra số manh mối chờ và danh sách chờ của Truyện A
    assert test_client.get("/api/stories/truyen-a/overview").json()["pending_clue_count"] == 1
    assert test_client.get("/api/stories/truyen-b/overview").json()["pending_clue_count"] == 1

    pending_a = test_client.get("/api/stories/truyen-a/clues", params={"status": "pending"}).json()
    assert len(pending_a["clues"]) == 1
    assert pending_a["clues"][0]["id"] == clue_a["id"]

    # Đánh dấu đã trả ở chương 2 của Truyện A
    resolved = test_client.post(
        f"/api/stories/truyen-a/clues/{clue_a['id']}/resolve",
        json={"resolved_chapter": 2},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_chapter"] == 2

    # Truyện A không còn manh mối chờ; Truyện B vẫn nguyên 1 manh mối chờ
    pending_a_after = test_client.get("/api/stories/truyen-a/clues", params={"status": "pending"}).json()
    assert pending_a_after["clues"] == []
    assert test_client.get("/api/stories/truyen-a/overview").json()["pending_clue_count"] == 0
    assert test_client.get("/api/stories/truyen-b/overview").json()["pending_clue_count"] == 1


def test_create_clue_rejects_mismatched_quote_or_cross_story_paragraph(client_with_stories):
    test_client = client_with_stories
    chaps_a = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    chap1_a = test_client.get(f"/api/stories/truyen-a/chapters/{chaps_a[0]['id']}").json()
    para1_a = chap1_a["paragraphs"][0]

    bad_quote = test_client.post(
        "/api/stories/truyen-a/clues",
        json={
            "chapter_id": chap1_a["id"],
            "paragraph_id": para1_a["id"],
            "content": "Manh mối bịa",
            "quote_text": "Câu này không hề có trong đoạn.",
        },
    )
    assert bad_quote.status_code == 400

    cross_story = test_client.post(
        "/api/stories/truyen-b/clues",
        json={
            "chapter_id": chap1_a["id"],
            "paragraph_id": para1_a["id"],
            "content": "Manh mối chéo truyện",
            "quote_text": "Lâm Phong nhặt được chiếc chìa khóa đồng dưới bậc thềm.",
        },
    )
    assert cross_story.status_code == 404


def test_explicitly_marked_secret_fact_surfaces_as_hanging_clue_and_supports_postpone(client_with_stories):
    test_client = client_with_stories
    imp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "giữ bí mật",
                    "object": "bí mật lý do giá rẻ",
                    "start_chapter": 1,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "importance_level": "important",
                    "is_clue": True,
                    "clue_content": "Vì sao hợp đồng lại có giá rẻ bất thường?",
                    "world_truth": "Bí mật lý do giá rẻ của hợp đồng",
                    "character_knowledge_note": "Chưa biết",
                    "reader_seen_note": "Độc giả thấy ở chương 1",
                    "reader_seen_chapter": 1,
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Lâm Phong nhặt được chiếc chìa khóa đồng dưới bậc thềm.",
                    },
                }
            ]
        },
    )
    assert imp.status_code == 200

    clues = test_client.get("/api/stories/truyen-a/clues").json()["clues"]
    secret_clue = next((c for c in clues if "giá rẻ" in c["content"].lower()), None)
    assert secret_clue is not None
    assert secret_clue["status"] == "pending"

    postponed = test_client.put(
        f"/api/stories/truyen-a/clues/{secret_clue['id']}/due",
        json={"due_chapter": None, "postpone_reason": "Tạm gác lại"},
    )
    assert postponed.status_code == 200
    assert postponed.json()["postpone_reason"] == "Tạm gác lại"
