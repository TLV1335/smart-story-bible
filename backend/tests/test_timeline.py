from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "timeline.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_timeline_demo_two_arcs_and_chapter_switch(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/api/stories/demo-seed").status_code == 200

    # Mặc định mở phần hiện tại (Phần 2 -> chương 3)
    res_default = client.get("/api/stories/mau-giang-ho/timeline")
    assert res_default.status_code == 200
    data3 = res_default.json()
    assert len(data3["arcs"]) == 2
    assert data3["selected_arc_id"] == "m1-arc2"
    assert data3["selected_chapter"] == 3

    chars3 = {c["primary_name"]: c for c in data3["characters"]}
    assert chars3["Lâm Phong"]["current_location_name"] == "Đỉnh Vân Sơn"
    assert chars3["Lâm Phong"]["previous_location_name"] == "Quán trọ Thanh Phong"
    assert chars3["Lâm Phong"]["quote_text"] == "Đoạn mở đầu của Chương 3: Mảnh ngọc."
    assert chars3["Tô Mộc"]["current_location_name"] == "Quán trọ Thanh Phong"

    # Kéo thanh chương về chương 1 -> Lâm Phong ở Quán trọ Thanh Phong, Tô Mộc chưa rõ ở đâu
    res_ch1 = client.get("/api/stories/mau-giang-ho/timeline?chapter=1")
    assert res_ch1.status_code == 200
    data1 = res_ch1.json()
    chars1 = {c["primary_name"]: c for c in data1["characters"]}
    assert chars1["Lâm Phong"]["current_location_name"] == "Quán trọ Thanh Phong"
    assert chars1["Lâm Phong"]["previous_location_id"] is None
    assert chars1["Tô Mộc"]["current_location_id"] is None


def test_timeline_uncertain_location_needs_review_and_filters_work(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    # Cập nhật trạng thái dead cho Ông Tư ở mau-pho-co (không đặt nhầm vào mau-giang-ho)
    prof_res = client.patch(
        "/api/stories/mau-pho-co/characters/m2-e2/profile",
        json={"life_status": "dead", "faction": "Phố cổ"},
    )
    assert prof_res.status_code == 200

    # Tạo địa điểm mới và thêm mốc chưa chắc cho Minh Anh
    loc_res = client.post(
        "/api/stories/mau-pho-co/locations",
        json={"name": "Tháp đồng hồ", "level": "place", "map_x": 70, "map_y": 25},
    )
    assert loc_res.status_code == 200
    loc_id = loc_res.json()["id"]

    uncertain_res = client.post(
        "/api/stories/mau-pho-co/character-locations",
        json={
            "character_id": "m2-e2",
            "location_id": loc_id,
            "from_chapter": 1,
            "certainty": "uncertain",
            "chapter_id": "m2-c1",
            "paragraph_id": "m2-c1-p1",
            "quote_text": "Đoạn mở đầu của Chương 1: Tiếng chuông đêm.",
        },
    )
    assert uncertain_res.status_code == 200
    entry_id = uncertain_res.json()["id"]
    assert uncertain_res.json()["review_status"] == "pending"

    # Chưa duyệt -> Ông Tư vẫn ở "Chưa rõ ở đâu"
    tl_before = client.get("/api/stories/mau-pho-co/timeline?chapter=1").json()
    ong_tu_before = next(c for c in tl_before["characters"] if c["character_id"] == "m2-e2")
    assert ong_tu_before["current_location_id"] is None
    assert len(tl_before["pending_locations"]) == 1

    # Duyệt -> Ông Tư xuất hiện tại Tháp đồng hồ; lọc status=dead chỉ ra Ông Tư
    assert client.post(
        f"/api/stories/mau-pho-co/character-locations/{entry_id}/review",
        json={"decision": "approved"},
    ).status_code == 200

    tl_dead = client.get("/api/stories/mau-pho-co/timeline?chapter=1&status=dead").json()
    assert len(tl_dead["characters"]) == 1
    assert tl_dead["characters"][0]["primary_name"] == "Ông Tư"
    assert tl_dead["characters"][0]["current_location_name"] == "Tháp đồng hồ"


def test_timeline_rejects_bad_quote_and_cross_story_and_edits_coords(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    bad_quote = client.post(
        "/api/stories/mau-giang-ho/character-locations",
        json={
            "character_id": "m1-e1",
            "location_id": "m1-loc-inn",
            "from_chapter": 1,
            "certainty": "confirmed",
            "chapter_id": "m1-c1",
            "paragraph_id": "m1-c1-p1",
            "quote_text": "Câu không hề có trong đoạn văn",
        },
    )
    assert bad_quote.status_code == 400

    cross_story = client.post(
        "/api/stories/mau-giang-ho/character-locations",
        json={
            "character_id": "m2-e1",
            "location_id": "m1-loc-inn",
            "from_chapter": 1,
            "certainty": "confirmed",
            "chapter_id": "m1-c1",
            "paragraph_id": "m1-c1-p1",
            "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
        },
    )
    assert cross_story.status_code == 400

    patch_loc = client.patch(
        "/api/stories/mau-giang-ho/locations/m1-loc-inn",
        json={"map_x": 42.5, "map_y": 55.0},
    )
    assert patch_loc.status_code == 200
    assert patch_loc.json()["map_x"] == 42.5
    assert patch_loc.json()["map_y"] == 55.0
