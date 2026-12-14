from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "p1_b.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file, auth_required=False)
    return TestClient(app)


def test_p1_b_ripple_benchmark_candidates_and_story_calendar(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/api/stories/demo-seed").status_code == 200
    story_id = "mau-giang-ho"

    # #78: Truyện mẫu cố tình sai đo kiểm tra luật cứng
    bench = client.post("/api/stories/seed-flawed-benchmark")
    assert bench.status_code == 200
    bdata = bench.json()
    assert bdata["detected_open"] >= 2
    assert bdata["recall_rate"] == 1.0

    # #77: Ảnh hưởng lan truyền khi sửa/xóa dữ kiện
    imp = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "giữ",
                    "object": "mảnh ngọc",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
                    },
                },
                {
                    "subject": "Lâm Phong",
                    "relation": "trao",
                    "object": "mảnh ngọc",
                    "start_chapter": 3,
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 3,
                        "paragraph_position": 1,
                        "quote_text": "Đoạn mở đầu của Chương 3: Mảnh ngọc.",
                    },
                },
            ]
        },
    ).json()
    fact1_id = imp["accepted"][0]["id"]
    fact3_id = imp["accepted"][1]["id"]
    ripple = client.get(f"/api/stories/{story_id}/facts/{fact1_id}/ripple-impact")
    assert ripple.status_code == 200
    rdata = ripple.json()
    assert 2 in rdata["affected_chapters"]
    assert fact3_id in rdata["affected_fact_ids"]
    assert client.delete(f"/api/stories/{story_id}/facts/{fact1_id}").status_code == 200

    # #79: Nhân vật ứng viên chờ xác nhận (không tự vào đồ thị/danh sách khi chưa xác nhận)
    cand = client.post(
        f"/api/stories/{story_id}/character-candidates",
        json={"candidate_name": "Bạch Y Khách", "chapter_number": 2, "quote_text": "Bạch Y Khách bước vào."},
    ).json()
    chars_before = [c["primary_name"] for c in client.get(f"/api/stories/{story_id}/characters").json()["characters"]]
    assert "Bạch Y Khách" not in chars_before
    res_cand = client.post(
        f"/api/stories/{story_id}/character-candidates/{cand['id']}/resolve",
        json={"decision": "confirm"},
    )
    assert res_cand.status_code == 200
    assert res_cand.json()["status"] == "confirmed"
    chars_after = [c["primary_name"] for c in client.get(f"/api/stories/{story_id}/characters").json()["characters"]]
    assert "Bạch Y Khách" in chars_after

    # #81: Ngày trong truyện, tính tuổi, tách hồi tưởng và cảnh báo trùng vị trí / thời gian đi lùi
    client.post(
        f"/api/stories/{story_id}/timeline-events",
        json={
            "chapter_number": 1,
            "story_day": 7300,
            "time_label": "Năm 20 - Sáng",
            "character_name": "Lâm Phong",
            "location_name": "Quán trọ",
            "is_flashback": False,
            "birth_day": 0,
            "quote_text": "Chương 1 tại quán trọ.",
        },
    )
    client.post(
        f"/api/stories/{story_id}/timeline-events",
        json={
            "chapter_number": 2,
            "story_day": 7300,
            "time_label": "Năm 20 - Sáng",
            "character_name": "Lâm Phong",
            "location_name": "Núi Bắc",
            "is_flashback": False,
            "birth_day": 0,
            "quote_text": "Chương 2 tại núi Bắc cùng ngày.",
        },
    )
    client.post(
        f"/api/stories/{story_id}/timeline-events",
        json={
            "chapter_number": 3,
            "story_day": 3650,
            "time_label": "Năm 10 (Hồi tưởng)",
            "character_name": "Lâm Phong",
            "location_name": "Làng cũ",
            "is_flashback": True,
            "birth_day": 0,
            "quote_text": "Hồi tưởng 10 năm trước.",
        },
    )
    tl = client.get(f"/api/stories/{story_id}/timeline-events").json()
    assert len(tl["main_events"]) == 2
    assert len(tl["flashback_events"]) == 1
    assert tl["main_events"][0]["computed_age"] == 20
    assert len(tl["time_alerts"]) == 1
    assert "Trùng vị trí" in tl["time_alerts"][0]
