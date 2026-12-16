"""Kiểm thử hỏi đáp trên dữ kiện đã lưu kèm trích dẫn chương và câu gốc (Thẻ #11)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_qa.sqlite3"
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
            "Lâm Phong đọc mật thư và biết kho báu ở núi Bắc.\n\n"
            "Lâm Phong nhặt chiếc chìa khóa đồng dưới bậc thềm.\n\n"
            "Chương 2: Hội ngộ\n\n"
            "Lâm Phong và Tô Mộc gặp nhau tại quán trà."
        )
        story_b = (
            "Chương 1: Bí mật riêng\n\n"
            "Chỉ Truyện B mới có mật mã cửa sắt."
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

        lam_id = test_client.post(
            "/api/stories/truyen-a/characters",
            json={"primary_name": "Lâm Phong", "aliases": ["Phong ca"]},
        ).json()["id"]
        chaps_a = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
        ch1_a = test_client.get(f"/api/stories/truyen-a/chapters/{chaps_a[0]['id']}").json()

        test_client.post(
            f"/api/stories/truyen-a/characters/{lam_id}/knowledge",
            json={
                "knowledge_content": "kho báu ở núi Bắc",
                "chapter_id": ch1_a["id"],
                "paragraph_id": ch1_a["paragraphs"][0]["id"],
                "quote_text": "Lâm Phong đọc mật thư và biết kho báu ở núi Bắc.",
            },
        )
        test_client.post(
            "/api/stories/truyen-a/clues",
            json={
                "chapter_id": ch1_a["id"],
                "paragraph_id": ch1_a["paragraphs"][1]["id"],
                "content": "Nguồn gốc chiếc chìa khóa đồng",
                "quote_text": "Lâm Phong nhặt chiếc chìa khóa đồng dưới bậc thềm.",
            },
        )
        test_client.post(
            "/api/stories/truyen-a/facts/import",
            json={
                "facts": [
                    {
                        "subject": "Lâm Phong",
                        "relation": "gặp gỡ",
                        "object": "Tô Mộc",
                        "start_chapter": 2,
                        "scene_context": "main",
                        "certainty": "confirmed",
                        "evidence": {
                            "chapter_number": 2,
                            "paragraph_position": 1,
                            "quote_text": "Lâm Phong và Tô Mộc gặp nhau tại quán trà.",
                        },
                    }
                ]
            },
        )
        yield test_client


def test_qa_answers_with_citations_and_reports_no_data_for_missing_or_other_story(
    client_with_stories,
):
    test_client = client_with_stories

    # 1. Hỏi ai biết kho báu ở núi Bắc -> trả lời đúng kèm chương 1 và câu gốc
    r1 = test_client.post(
        "/api/stories/truyen-a/qa",
        json={"question": "Ai biết kho báu ở núi Bắc?"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["found"] is True
    assert "Lâm Phong" in d1["answer"]
    assert len(d1["citations"]) >= 1
    assert d1["citations"][0]["chapter_number"] == 1
    assert "kho báu ở núi Bắc" in d1["citations"][0]["quote_text"]

    # 2. Hỏi manh mối đang chờ -> trả lời đúng kèm chương 1 và câu gốc
    r2 = test_client.post(
        "/api/stories/truyen-a/qa",
        json={"question": "Manh mối nào đang chờ?"},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["found"] is True
    assert "chìa khóa đồng" in d2["answer"]
    assert d2["citations"][0]["chapter_number"] == 1

    # 3. Hỏi thông tin chỉ có ở Truyện B -> Truyện A phải báo không có dữ liệu
    r3 = test_client.post(
        "/api/stories/truyen-a/qa",
        json={"question": "Ai biết mật mã cửa sắt?"},
    )
    assert r3.status_code == 200
    d3 = r3.json()
    assert d3["found"] is False
    assert d3["citations"] == []
    assert "không có dữ liệu" in d3["answer"].lower()


def test_abstract_qa_source_manifest_and_thread_reports(client_with_stories):
    test_client = client_with_stories

    # Thiết lập nhãn quan hệ có hướng & tuyến truyện để kiểm tra truy hồi trừu tượng
    assert (
        test_client.put(
            "/api/stories/truyen-a/network/edge-override",
            json={
                "source_name": "Lâm Phong",
                "target_name": "Tô Mộc",
                "short_label": "chủ nhân / đồng minh",
                "is_directed": True,
                "direction_source": "Lâm Phong",
                "direction_target": "Tô Mộc",
            },
        ).status_code
        == 200
    )
    th = test_client.post(
        "/api/stories/truyen-a/threads",
        json={"name": "Tuyến giao ước", "color": "#2563eb"},
    )
    assert th.status_code == 200
    thread_id = th.json()["id"]
    assert (
        test_client.post(
            f"/api/stories/truyen-a/threads/{thread_id}/entries",
            json={"chapter_number": 2, "summary": "Lâm Phong nắm thế chủ động trong cuộc gặp"},
        ).status_code
        == 200
    )

    abs_res = test_client.post(
        "/api/stories/truyen-a/qa",
        json={"question": "Ai đang nắm quyền trong quan hệ này?"},
    )
    assert abs_res.status_code == 200
    body = abs_res.json()
    assert body["found"] is True
    assert body["retrieval_mode"] == "abstract_hybrid"
    assert body["conclusion"]
    assert len(body["inferences"]) >= 1
    assert len(body["source_manifest"]) >= 1
    assert len(body["evidence_summary"]) >= 1

    rep_res = test_client.get("/api/stories/truyen-a/thread-reports")
    assert rep_res.status_code == 200
    reports = rep_res.json()["reports"]
    assert any(r["scope_kind"] == "thread" and "Tuyến giao ước" in r["title"] for r in reports)


def test_qa_drops_below_threshold_limits_strong_citations_and_reports_insufficient(client_with_stories):
    test_client = client_with_stories

    # Nạp thêm 5 đoạn + dữ kiện mạnh & yếu giả lập để kiểm tra ngưỡng và giới hạn <= 3 căn cứ mạnh
    extra_md = "\n\n".join(
        [
            f"Chương {n}: Diễn biến {n}\n\n"
            + (
                "Lâm Phong và Tô Mộc lập huyết thệ tại Cổng Nam trong đêm trăng."
                if n in (3, 4, 5)
                else "Lâm Phong đứng gần cổng gỗ nghe tiếng gió nhẹ ở ngoài sân."
            )
            for n in range(3, 9)
        ]
    )
    assert (
        test_client.post(
            "/api/stories/truyen-a/chapters/import",
            files=[("files", ("extra.txt", extra_md.encode("utf-8"), "text/plain"))],
        ).status_code
        == 200
    )

    facts_batch = [
        {
            "subject": "Lâm Phong",
            "relation": "lập huyết thệ",
            "object": "Tô Mộc",
            "start_chapter": n,
            "certainty": "confirmed",
            "fact_tier": "milestone",
            "evidence": {
                "chapter_number": n,
                "paragraph_position": 1,
                "quote_text": "Lâm Phong và Tô Mộc lập huyết thệ tại Cổng Nam trong đêm trăng.",
            },
        }
        for n in (3, 4, 5)
    ] + [
        {
            "subject": "Lâm Phong",
            "relation": "đứng gần cổng gỗ",
            "object": "",
            "start_chapter": n,
            "certainty": "confirmed",
            "fact_tier": "detail",
            "evidence": {
                "chapter_number": n,
                "paragraph_position": 1,
                "quote_text": "Lâm Phong đứng gần cổng gỗ nghe tiếng gió nhẹ ở ngoài sân.",
            },
        }
        for n in (6, 7, 8)
    ]
    assert (
        test_client.post(
            "/api/stories/truyen-a/facts/import",
            json={"facts": facts_batch},
        ).status_code
        == 200
    )

    # Câu cụ thể có nhiều dữ kiện khớp mạnh: trả kết luận trước và tối đa 3 căn cứ mạnh, không kèm chi tiết yếu
    strong_res = test_client.post(
        "/api/stories/truyen-a/qa",
        json={"question": "Lâm Phong lập huyết thệ với Tô Mộc tại Cổng Nam khi nào?"},
    ).json()
    assert strong_res["found"] is True
    assert strong_res["conclusion"]
    assert 1 <= len(strong_res["citations"]) <= 3
    assert all("huyết thệ" in c["quote_text"] for c in strong_res["citations"])

    # Câu không đủ căn cứ (chỉ trùng từ rời hoặc chi tiết dưới ngưỡng) -> báo chưa có dữ kiện
    weak_res = test_client.post(
        "/api/stories/truyen-a/qa",
        json={"question": "Lâm Phong nhận mật lệnh ở đảo Nam khi nào?"},
    ).json()
    assert weak_res["found"] is False
    assert weak_res["citations"] == []
    assert "chưa có dữ kiện" in weak_res["conclusion"].lower()
