from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> tuple[TestClient, Path]:
    db_file = tmp_path / "p2a.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app), db_file


def test_series_handbook_isolates_later_book_spoilers(tmp_path: Path) -> None:
    client, db_file = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    conn = get_connection(db_file)
    try:
        conn.execute(
            "INSERT OR IGNORE INTO stories (id, title, author) VALUES ('tap-2', 'Giang Hồ Tập 2', 'Waku')"
        )
        conn.commit()
    finally:
        conn.close()

    series = client.post(
        "/api/series",
        json={"title": "Bộ Giang Hồ", "description": "Sổ tay dùng chung nhiều tập"},
    ).json()
    series_id = series["id"]

    assert client.post(f"/api/series/{series_id}/books/mau-giang-ho", json={"book_order": 1}).status_code == 200
    assert client.post(f"/api/series/{series_id}/books/tap-2", json={"book_order": 2}).status_code == 200

    ent = client.post(
        f"/api/series/{series_id}/entities",
        json={"canonical_name": "Lâm Phong", "entity_type": "character", "shared_summary": "Nhân vật chính"},
    ).json()
    ent_id = ent["id"]

    assert client.put(
        f"/api/series/{series_id}/entities/{ent_id}/state",
        json={"story_id": "mau-giang-ho", "status_label": "Đệ tử ngoại môn", "notes": "Mới nhập môn"},
    ).status_code == 200
    assert client.put(
        f"/api/series/{series_id}/entities/{ent_id}/state",
        json={"story_id": "tap-2", "status_label": "Chưởng môn", "notes": "Tiết lộ tập 2"},
    ).status_code == 200

    book1_view = client.get(f"/api/series/{series_id}/handbook?story_id=mau-giang-ho").json()
    book1_states = book1_view["entities"][0]["states"]
    assert len(book1_states) == 1
    assert book1_states[0]["status_label"] == "Đệ tử ngoại môn"

    book2_view = client.get(f"/api/series/{series_id}/handbook?story_id=tap-2").json()
    assert len(book2_view["entities"][0]["states"]) == 2


def test_custom_fields_and_genre_templates(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    templates = client.get("/api/stories/mau-giang-ho/custom-fields/templates").json()["items"]
    assert any(t["key"] == "tien-hiep" for t in templates)

    applied = client.post(
        "/api/stories/mau-giang-ho/custom-fields/apply-template",
        json={"template_key": "tien-hiep"},
    ).json()
    assert applied["count"] >= 3

    custom = client.post(
        "/api/stories/mau-giang-ho/custom-fields",
        json={"target_type": "character", "field_label": "Môn phái bí truyền", "field_type": "text"},
    ).json()

    saved = client.put(
        "/api/stories/mau-giang-ho/custom-fields/values",
        json={
            "definition_id": custom["id"],
            "target_type": "character",
            "target_id": "lam-phong",
            "value_text": "Thanh Vân Tông",
        },
    )
    assert saved.status_code == 200

    listing = client.get("/api/stories/mau-giang-ho/custom-fields?target_type=character").json()
    assert any(v["value_text"] == "Thanh Vân Tông" for v in listing["values"])


def test_family_faction_graph_and_manual_relationships(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    c1 = client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Sư Phụ A", "aliases": []}).json()
    c2 = client.post("/api/stories/mau-giang-ho/characters", json={"primary_name": "Đồ Đệ B", "aliases": []}).json()

    rel = client.post(
        "/api/stories/mau-giang-ho/relationships",
        json={
            "source_id": c1["id"],
            "target_id": c2["id"],
            "relation_category": "mentorship",
            "relation_label": "Sư phụ",
            "evidence_quote": "Chương 1: Sư Phụ A nhận Đồ Đệ B làm đệ tử.",
        },
    )
    assert rel.status_code == 200

    graph = client.get("/api/stories/mau-giang-ho/family-faction-graph?category=mentorship").json()
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["label"] == "Sư phụ"
    assert len(graph["factions"]) >= 1


def test_world_calendar_and_moon_phases(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    updated = client.put(
        "/api/stories/mau-giang-ho/calendar",
        json={
            "era_name": "Thái Sơ Lịch",
            "months": ["Tháng Hoa", "Tháng Kiếm", "Tháng Tuyết"],
            "days_per_month": 30,
            "seasons": ["Xuân", "Hạ", "Đông"],
            "moon_cycle_days": 28,
            "moon_phase_names": ["Trăng non", "Trăng tròn"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["era_name"] == "Thái Sơ Lịch"

    evt = client.post(
        "/api/stories/mau-giang-ho/calendar/events",
        json={
            "title": "Lễ Hội Hoa Đăng",
            "event_type": "festival",
            "month_index": 1,
            "day_of_month": 15,
            "year_number": 1,
            "notes": "Đêm rằm lớn nhất năm",
            "recurring": True,
        },
    )
    assert evt.status_code == 200

    cal = client.get("/api/stories/mau-giang-ho/calendar?year_number=1&month_index=1&day_of_month=15").json()
    assert cal["selected_date"]["moon"]["phase_name"] == "Trăng tròn"
    assert any(e["title"] == "Lễ Hội Hoa Đăng" for e in cal["events"])
