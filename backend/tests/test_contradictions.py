"""Kiểm thử phát hiện mâu thuẫn bằng luật cứng (Thẻ #9)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_story(tmp_path: Path):
    db_path = tmp_path / "test_contradictions.sqlite3"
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
            "Chương 1: Biến cố\n\n"
            "Sư phụ đã chết dưới vách đá. Thanh kiếm gỗ đang ở tại miếu cổ.\n\n"
            "Tô Mộc đã biết bí mật về chiếc ấn vàng.\n\n"
            "Chương 2: Lộ diện\n\n"
            "Thanh kiếm gỗ lại đang ở tại phủ thành chủ cùng lúc đó.\n\n"
            "Lâm Phong nhắc tên Sư phụ trong lúc uống trà.\n\n"
            "Chương 3: Hồi tưởng\n\n"
            "Trong hồi tưởng, Sư phụ có mặt ở sân tập.\n\n"
            "Chương 4: Bất ngờ\n\n"
            "Bí mật về chiếc ấn vàng lần đầu được tiết lộ cho mọi người.\n\n"
            "Sư phụ trực tiếp có mặt tại đại sảnh."
        )
        assert (
            test_client.post(
                "/api/stories/truyen-a/chapters/import",
                files=[("files", ("a.txt", story_text.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        yield test_client


def test_detects_three_hard_rules_ignores_mentions_and_flashbacks(client_with_story):
    test_client = client_with_story

    # Khai nhân vật Tô Mộc để gắn tri thức biết bí mật ở Chương 1
    to_id = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Tô Mộc", "aliases": []},
    ).json()["id"]
    chaps = test_client.get("/api/stories/truyen-a/chapters").json()["chapters"]
    ch1 = test_client.get(f"/api/stories/truyen-a/chapters/{chaps[0]['id']}").json()

    assert (
        test_client.post(
            f"/api/stories/truyen-a/characters/{to_id}/knowledge",
            json={
                "knowledge_content": "chiếc ấn vàng",
                "chapter_id": ch1["id"],
                "paragraph_id": ch1["paragraphs"][1]["id"],
                "quote_text": "Tô Mộc đã biết bí mật về chiếc ấn vàng.",
            },
        ).status_code
        == 200
    )

    # Nạp dữ kiện có cấu trúc
    imp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                # Sư phụ chết ở Chương 1
                {
                    "subject": "Sư phụ",
                    "relation": "đã chết",
                    "object": "",
                    "start_chapter": 1,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Sư phụ đã chết dưới vách đá.",
                    },
                },
                # Chương 2 chỉ nhắc tên -> KHÔNG được cảnh báo
                {
                    "subject": "Sư phụ",
                    "relation": "được nhắc tên",
                    "object": "Lâm Phong",
                    "start_chapter": 2,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 2,
                        "quote_text": "Lâm Phong nhắc tên Sư phụ trong lúc uống trà.",
                    },
                },
                # Chương 3 là hồi tưởng -> KHÔNG được cảnh báo
                {
                    "subject": "Sư phụ",
                    "relation": "có mặt",
                    "object": "sân tập",
                    "start_chapter": 3,
                    "scene_context": "flashback",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 3,
                        "paragraph_position": 1,
                        "quote_text": "Trong hồi tưởng, Sư phụ có mặt ở sân tập.",
                    },
                },
                # Chương 4 có mặt trong mạch truyện chính -> CẢNH BÁO
                {
                    "subject": "Sư phụ",
                    "relation": "có mặt",
                    "object": "đại sảnh",
                    "start_chapter": 4,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 4,
                        "paragraph_position": 2,
                        "quote_text": "Sư phụ trực tiếp có mặt tại đại sảnh.",
                    },
                },
                # Bí mật tiết lộ ở Chương 4 (nhưng Tô Mộc biết từ Chương 1) -> CẢNH BÁO
                {
                    "subject": "Bí mật",
                    "relation": "bí mật được tiết lộ",
                    "object": "chiếc ấn vàng",
                    "start_chapter": 4,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 4,
                        "paragraph_position": 1,
                        "quote_text": "Bí mật về chiếc ấn vàng lần đầu được tiết lộ cho mọi người.",
                    },
                },
                # Vật phẩm ở hai nơi cùng thời điểm (khoảng [1, 2] và [2, 2]) -> CẢNH BÁO
                {
                    "subject": "Thanh kiếm gỗ",
                    "relation": "ở tại",
                    "object": "miếu cổ",
                    "start_chapter": 1,
                    "end_chapter": 2,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Thanh kiếm gỗ đang ở tại miếu cổ.",
                    },
                },
                {
                    "subject": "Thanh kiếm gỗ",
                    "relation": "ở tại",
                    "object": "phủ thành chủ",
                    "start_chapter": 2,
                    "end_chapter": 2,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Thanh kiếm gỗ lại đang ở tại phủ thành chủ cùng lúc đó.",
                    },
                },
            ]
        },
    )
    assert imp.status_code == 200
    assert imp.json()["accepted_count"] == 7

    check_resp = test_client.post("/api/stories/truyen-a/contradictions/check")
    assert check_resp.status_code == 200
    alerts = check_resp.json()["alerts"]

    rule_types = {a["rule_type"] for a in alerts}
    assert rule_types == {
        "dead_character_present",
        "early_secret_knowledge",
        "item_two_places",
    }
    assert len(alerts) == 3

    for alert in alerts:
        assert alert["evidence_a"]["chapter_number"] >= 1
        assert alert["evidence_a"]["quote_text"]
        assert alert["evidence_b"]["chapter_number"] >= 1
        assert alert["evidence_b"]["quote_text"]

    # Bỏ qua hợp lý 1 cảnh báo kèm lý do -> chạy lại không báo lại
    first_alert = alerts[0]
    dismiss_resp = test_client.post(
        f"/api/stories/truyen-a/contradictions/{first_alert['id']}/dismiss",
        json={"reason": "Nhân vật giả chết để qua mặt kẻ địch"},
    )
    assert dismiss_resp.status_code == 200
    assert dismiss_resp.json()["status"] == "dismissed"
    assert dismiss_resp.json()["dismiss_reason"] == "Nhân vật giả chết để qua mặt kẻ địch"

    recheck_alerts = test_client.post("/api/stories/truyen-a/contradictions/check").json()["alerts"]
    open_alerts = [a for a in recheck_alerts if a["status"] == "open"]
    dismissed_alerts = [a for a in recheck_alerts if a["status"] == "dismissed"]
    assert len(open_alerts) == 2
    assert len(dismissed_alerts) == 1
    assert dismissed_alerts[0]["id"] == first_alert["id"]
