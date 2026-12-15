from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "network.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_network_identifies_central_character_and_most_changed_pair(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    # Thêm 2 nhân vật phụ cho mau-giang-ho
    assert client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Hạ Vũ", "aliases": []}).status_code == 200
    assert client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Lão Tam", "aliases": []}).status_code == 200

    # Nạp dữ kiện quan hệ có bằng chứng từ đoạn văn mẫu
    facts_payload = {
        "facts": [
            {
                "subject": "Lâm Phong",
                "relation": "bạn đồng hành",
                "object": "Tô Mộc",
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
                "relation": "kẻ thù",
                "object": "Tô Mộc",
                "start_chapter": 2,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 2: Quán trọ.",
                },
            },
            {
                "subject": "Lâm Phong",
                "relation": "đồng minh",
                "object": "Tô Mộc",
                "start_chapter": 3,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 3,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 3: Mảnh ngọc.",
                },
            },
            {
                "subject": "Lâm Phong",
                "relation": "sư huynh",
                "object": "Hạ Vũ",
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
                "relation": "nghi ngờ",
                "object": "Lão Tam",
                "start_chapter": 2,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 2: Quán trọ.",
                },
            },
            # Dữ kiện chưa chắc -> pending -> không đưa vào mạng cho tới khi duyệt
            {
                "subject": "Hạ Vũ",
                "relation": "em họ",
                "object": "Lão Tam",
                "start_chapter": 2,
                "certainty": "uncertain",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 2: Quán trọ.",
                },
            },
        ],
        "only_first_5_chapters": False,
    }
    imp = client.post("/api/stories/mau-giang-ho/facts/import", json=facts_payload)
    assert imp.status_code == 200
    assert imp.json()["accepted_count"] == 6

    res = client.get("/api/stories/mau-giang-ho/network")
    assert res.status_code == 200
    data = res.json()
    assert data["central_character"] == "Lâm Phong"
    assert data["most_changed_pair"] == "Lâm Phong — Tô Mộc"
    top_edge = data["edges"][0]
    assert top_edge["change_count"] == 2
    assert top_edge["latest_relation"] == "đồng minh"
    assert len(data["edges"]) == 3  # Hạ Vũ - Lão Tam (uncertain) không bị tính

    # Truyện khác (mau-pho-co) không bị trộn dữ liệu
    res_other = client.get("/api/stories/mau-pho-co/network")
    assert res_other.status_code == 200
    assert res_other.json()["central_character"] is None
    assert res_other.json()["edges"] == []


def test_network_direction_and_complex_short_label(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")
    assert client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Hạ Vũ", "aliases": []}).status_code == 200

    facts_payload = {
        "facts": [
            {
                "subject": "Lâm Phong",
                "relation": "thích",
                "object": "Tô Mộc",
                "start_chapter": 1,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
                },
            },
            {
                "subject": "Tô Mộc",
                "relation": "ghét",
                "object": "Lâm Phong",
                "start_chapter": 2,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 2: Quán trọ.",
                },
            },
            {
                "subject": "Hạ Vũ",
                "relation": "nghi ngờ",
                "object": "Lâm Phong",
                "start_chapter": 1,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
                },
            },
        ],
        "only_first_5_chapters": False,
    }
    imp = client.post("/api/stories/mau-giang-ho/facts/import", json=facts_payload)
    assert imp.status_code == 200

    res = client.get("/api/stories/mau-giang-ho/network")
    assert res.status_code == 200
    edges = res.json()["edges"]
    complex_edge = next(e for e in edges if {e["source_name"], e["target_name"]} == {"Lâm Phong", "Tô Mộc"})
    assert complex_edge["is_directed"] is False
    assert complex_edge["short_label"] == "thích/ghét"
    assert len(complex_edge["steps"]) == 2
    assert complex_edge["steps"][0]["subject_name"] == "Lâm Phong"

    one_way_edge = next(e for e in edges if {e["source_name"], e["target_name"]} == {"Hạ Vũ", "Lâm Phong"})
    assert one_way_edge["is_directed"] is True
    assert one_way_edge["direction_source"] == "Hạ Vũ"
    assert one_way_edge["direction_target"] == "Lâm Phong"
    assert one_way_edge["short_label"] == "nghi ngờ"


def test_network_and_character_detail_rewind_at_chapter(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")
    client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Hạ Vũ", "aliases": []})

    facts_payload = {
        "facts": [
            {
                "subject": "Lâm Phong",
                "relation": "bạn đồng hành",
                "object": "Tô Mộc",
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
                "relation": "kẻ thù",
                "object": "Tô Mộc",
                "start_chapter": 2,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 2: Quán trọ.",
                },
            },
            {
                "subject": "Lâm Phong",
                "relation": "sư huynh",
                "object": "Hạ Vũ",
                "start_chapter": 3,
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 3,
                    "paragraph_position": 1,
                    "quote_text": "Đoạn mở đầu của Chương 3: Mảnh ngọc.",
                },
            },
        ],
        "only_first_5_chapters": False,
    }
    assert client.post("/api/stories/mau-giang-ho/facts/import", json=facts_payload).status_code == 200

    # Tại mốc Chương 1: Lâm Phong - Tô Mộc mới là bạn đồng hành, chưa có Hạ Vũ
    net1 = client.get("/api/stories/mau-giang-ho/network", params={"at_chapter": 1}).json()
    assert len(net1["edges"]) == 1
    assert net1["edges"][0]["latest_relation"] == "bạn đồng hành"

    # Tại mốc Chương 3: có đủ 2 cặp và quan hệ Lâm Phong - Tô Mộc đã đổi thành kẻ thù
    net3 = client.get("/api/stories/mau-giang-ho/network", params={"at_chapter": 3}).json()
    assert len(net3["edges"]) == 2
    pair_lm = next(e for e in net3["edges"] if {e["source_name"], e["target_name"]} == {"Lâm Phong", "Tô Mộc"})
    assert pair_lm["latest_relation"] == "kẻ thù"

    # Hồ sơ nhân vật Lâm Phong tại mốc Chương 1 chỉ thấy dữ kiện <= chương 1
    chars = client.get("/api/stories/mau-giang-ho/characters").json()["characters"]
    lam_phong_id = next(c["id"] for c in chars if c["primary_name"] == "Lâm Phong")
    detail1 = client.get(f"/api/stories/mau-giang-ho/characters/{lam_phong_id}", params={"at_chapter": 1}).json()
    assert len(detail1["facts"]) == 1
    assert detail1["facts"][0]["relation"] == "bạn đồng hành"


def test_network_positions_edge_overrides_and_action_label_cleanup(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")
    client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Linh", "aliases": []})
    client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Hoàng Anh", "aliases": []})

    chapter_text = (
        "Chương 4: Luật lệ\n\n"
        "Hoàng Anh đặt luật gọi tới Linh là nô lệ trước mặt mọi người, nhưng thực chất coi cô như bạn gái."
    )
    assert (
        client.post(
            "/api/stories/mau-giang-ho/chapters/import",
            files=[("files", ("c4.txt", chapter_text.encode("utf-8"), "text/plain"))],
        ).status_code
        == 200
    )

    imp = client.post(
        "/api/stories/mau-giang-ho/facts/import",
        json={
            "facts": [
                {
                    "subject": "Hoàng Anh",
                    "relation": "đặt luật gọi tới",
                    "object": "Linh",
                    "start_chapter": 4,
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 4,
                        "paragraph_position": 1,
                        "quote_text": "Hoàng Anh đặt luật gọi tới Linh là nô lệ trước mặt mọi người, nhưng thực chất coi cô như bạn gái.",
                    },
                }
            ],
            "only_first_5_chapters": False,
        },
    )
    assert imp.status_code == 200

    net = client.get("/api/stories/mau-giang-ho/network").json()
    edge = next(e for e in net["edges"] if {e["source_name"], e["target_name"]} == {"Hoàng Anh", "Linh"})
    assert edge["short_label"] == "nô lệ / bạn gái"

    # Lưu vị trí kéo nút
    pos_res = client.put(
        "/api/stories/mau-giang-ho/network/positions",
        json={"positions": [{"node_name": "Linh", "x": 320.5, "y": 190.0}]},
    )
    assert pos_res.status_code == 200

    # Sửa nhãn & chiều quan hệ
    ov_res = client.put(
        "/api/stories/mau-giang-ho/network/edge-override",
        json={
            "source_name": "Hoàng Anh",
            "target_name": "Linh",
            "short_label": "chủ nhân / bạn gái",
            "is_directed": True,
            "direction_source": "Linh",
            "direction_target": "Hoàng Anh",
        },
    )
    assert ov_res.status_code == 200

    reloaded = client.get("/api/stories/mau-giang-ho/network").json()
    linh_node = next(n for n in reloaded["nodes"] if n["name"] == "Linh")
    assert linh_node["x"] == 320.5
    assert linh_node["y"] == 190.0

    reloaded_edge = next(e for e in reloaded["edges"] if {e["source_name"], e["target_name"]} == {"Hoàng Anh", "Linh"})
    assert reloaded_edge["short_label"] == "chủ nhân / bạn gái"
    assert reloaded_edge["is_directed"] is True
    assert reloaded_edge["direction_source"] == "Linh"
    assert reloaded_edge["direction_target"] == "Hoàng Anh"


def test_network_excludes_detail_events_and_hides_background_characters_by_default(tmp_path: Path) -> None:
    db_file = tmp_path / "net_filter.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    client = TestClient(app)
    client.post("/api/stories/demo-seed")

    chaps = client.get("/api/stories/mau-giang-ho/chapters").json()["chapters"]
    detail = client.get(f"/api/stories/mau-giang-ho/chapters/{chaps[0]['id']}").json()
    quote = detail["paragraphs"][0]["content"]

    assert client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Nhân viên nam", "aliases": []}).status_code == 200
    imp = client.post(
        "/api/stories/mau-giang-ho/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "đồng minh",
                    "object": "Tô Mộc",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "evidence_type": "dialogue",
                    "evidence": {"chapter_number": 1, "paragraph_position": 1, "quote_text": quote},
                },
                {
                    "subject": "Lâm Phong",
                    "relation": "mặc",
                    "object": "Tô Mộc",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "fact_tier": "detail",
                    "evidence_type": "action",
                    "evidence": {"chapter_number": 1, "paragraph_position": 1, "quote_text": quote},
                },
                {
                    "subject": "Nhân viên nam",
                    "relation": "phục vụ",
                    "object": "Lâm Phong",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "evidence": {"chapter_number": 1, "paragraph_position": 1, "quote_text": quote},
                },
            ]
        },
    )
    assert imp.status_code == 200
    accepted = imp.json()["accepted"]
    assert accepted[0]["evidence_type"] == "dialogue"
    assert accepted[1]["fact_tier"] == "detail"

    net_default = client.get("/api/stories/mau-giang-ho/network").json()
    assert all(n["name"] != "Nhân viên nam" for n in net_default["nodes"])
    edge_lm = next(e for e in net_default["edges"] if {e["source_name"], e["target_name"]} == {"Lâm Phong", "Tô Mộc"})
    assert all(s["relation"] != "mặc" for s in edge_lm["steps"])

    net_with_bg = client.get("/api/stories/mau-giang-ho/network?include_background=true").json()
    assert any(n["name"] == "Nhân viên nam" for n in net_with_bg["nodes"])
