"""Kiểm thử chỉnh sửa dòng thời gian toàn bộ, khóa chỉnh tay và hoàn tác (Issue #148)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> tuple[TestClient, Path]:
    db_file = tmp_path / "timeline_edit.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app), db_file


def _seed_story_with_scene_locations(client: TestClient) -> str:
    created = client.post("/api/stories", json={"title": "Truyện Chỉnh Dòng Thời Gian", "author": "Waku"})
    assert created.status_code == 200
    story_id = created.json()["id"]

    imp = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files={
            "files": (
                "chuong.txt",
                (
                    "Chương 1: Mở màn\n\nMinh bước vào quán massage vào buổi tối.\n\n"
                    "Chương 2: Hôm sau\n\nMinh và Lan gặp nhau tại căn hộ."
                ).encode("utf-8"),
                "text/plain",
            )
        },
    )
    assert imp.status_code == 200
    assert client.post(f"/api/stories/{story_id}/characters", json={"primary_name": "Minh", "aliases": []}).status_code == 200
    assert client.post(f"/api/stories/{story_id}/characters", json={"primary_name": "Lan", "aliases": []}).status_code == 200
    return story_id


def test_location_crud_and_character_placement_by_chapter(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        assert client.post("/api/stories/demo-seed").status_code == 200

        # Thêm địa điểm cha + con rồi xóa địa điểm cha -> con không bị lỗi parent_id
        parent = client.post(
            "/api/stories/mau-giang-ho/locations",
            json={"name": "Thành Bắc", "level": "region", "map_x": 30, "map_y": 35, "color": "#2563eb"},
        ).json()
        child = client.post(
            "/api/stories/mau-giang-ho/locations",
            json={"name": "Cổng Thành Bắc", "level": "place", "parent_id": parent["id"], "map_x": 40, "map_y": 45},
        ).json()

        # Di chuyển Lâm Phong vào Cổng Thành Bắc ở chương 2
        put_res = client.put(
            "/api/stories/mau-giang-ho/timeline/character-placement",
            json={"character_id": "m1-e1", "chapter_number": 2, "location_id": child["id"]},
        )
        assert put_res.status_code == 200
        tl2 = put_res.json()
        lam_ch2 = next(c for c in tl2["characters"] if c["character_id"] == "m1-e1")
        assert lam_ch2["current_location_id"] == child["id"]
        assert lam_ch2["current_location_name"] == "Cổng Thành Bắc"

        # Chương 1 vẫn giữ nguyên Quán trọ Thanh Phong
        tl1 = client.get("/api/stories/mau-giang-ho/timeline?chapter=1").json()
        lam_ch1 = next(c for c in tl1["characters"] if c["character_id"] == "m1-e1")
        assert lam_ch1["current_location_name"] == "Quán trọ Thanh Phong"

        # Kéo Lâm Phong ra "Chưa rõ ở đâu" tại chương 2
        clear_res = client.put(
            "/api/stories/mau-giang-ho/timeline/character-placement",
            json={"character_id": "m1-e1", "chapter_number": 2, "location_id": None},
        )
        assert clear_res.status_code == 200
        lam_cleared = next(c for c in clear_res.json()["characters"] if c["character_id"] == "m1-e1")
        assert lam_cleared["current_location_id"] is None

        # Xóa địa điểm cha -> địa điểm con phải có parent_id = None
        del_parent = client.delete(f"/api/stories/mau-giang-ho/locations/{parent['id']}")
        assert del_parent.status_code == 200
        tl_after_del = del_parent.json()
        loc_ids = {loc["id"]: loc for loc in tl_after_del["locations"]}
        assert parent["id"] not in loc_ids
        assert loc_ids[child["id"]]["parent_id"] is None


def test_manual_edits_are_preserved_when_auto_sync_runs(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        story_id = _seed_story_with_scene_locations(client)

        # Lần đầu tải dòng thời gian sẽ tự nhận diện Quán massage (Ch.1) và Căn hộ (Ch.2)
        tl_init = client.get(f"/api/stories/{story_id}/timeline?chapter=2").json()
        locs_by_name = {loc["name"]: loc for loc in tl_init["locations"]}
        assert "Quán massage" in locs_by_name
        assert "Căn hộ" in locs_by_name
        massage_id = locs_by_name["Quán massage"]["id"]
        can_ho_id = locs_by_name["Căn hộ"]["id"]
        chars_by_name = {c["primary_name"]: c for c in tl_init["characters"]}
        minh_id = chars_by_name["Minh"]["character_id"]
        lan_id = chars_by_name["Lan"]["character_id"]

        # 1) Tác giả đổi tên & tọa độ "Quán massage" -> "Spa Hoàng Gia"
        rename_res = client.patch(
            f"/api/stories/{story_id}/locations/{massage_id}",
            json={"name": "Spa Hoàng Gia", "map_x": 72.5, "map_y": 28.0},
        )
        assert rename_res.status_code == 200

        # 2) Tác giả kéo Minh ở Ch.1 ra "Chưa rõ ở đâu"
        assert (
            client.put(
                f"/api/stories/{story_id}/timeline/character-placement",
                json={"character_id": minh_id, "chapter_number": 1, "location_id": None},
            ).status_code
            == 200
        )

        # 3) Tác giả kéo Lan ở Ch.2 vào "Spa Hoàng Gia"
        assert (
            client.put(
                f"/api/stories/{story_id}/timeline/character-placement",
                json={"character_id": lan_id, "chapter_number": 2, "location_id": massage_id},
            ).status_code
            == 200
        )

        # 4) Tác giả xóa "Căn hộ"
        assert client.delete(f"/api/stories/{story_id}/locations/{can_ho_id}").status_code == 200

        # Nạp thêm chương mới chứa từ khóa cũ để kích hoạt tự đồng bộ lại
        assert (
            client.post(
                f"/api/stories/{story_id}/chapters/import",
                files={
                    "files": (
                        "ch3.txt",
                        "Chương 3: Tiếp diễn\n\nMinh đi qua căn hộ cũ và nhắc chuyện quán massage.".encode("utf-8"),
                        "text/plain",
                    )
                },
            ).status_code
            == 200
        )

        # Tải lại Ch.1 và Ch.2 -> mọi chỉnh tay KHÔNG được phép bị ghi đè hoặc nhân bản!
        tl_ch1 = client.get(f"/api/stories/{story_id}/timeline?chapter=1").json()
        loc_names_1 = [loc["name"] for loc in tl_ch1["locations"]]
        assert "Spa Hoàng Gia" in loc_names_1
        assert "Quán massage" not in loc_names_1
        assert "Căn hộ" not in loc_names_1
        spa_loc = next(loc for loc in tl_ch1["locations"] if loc["name"] == "Spa Hoàng Gia")
        assert spa_loc["map_x"] == 72.5
        assert spa_loc["map_y"] == 28.0

        minh_ch1 = next(c for c in tl_ch1["characters"] if c["character_id"] == minh_id)
        assert minh_ch1["current_location_id"] is None

        tl_ch2 = client.get(f"/api/stories/{story_id}/timeline?chapter=2").json()
        lan_ch2 = next(c for c in tl_ch2["characters"] if c["character_id"] == lan_id)
        assert lan_ch2["current_location_id"] == massage_id
        assert lan_ch2["current_location_name"] == "Spa Hoàng Gia"


def test_timeline_undo_restores_location_character_and_profile_persisted(tmp_path: Path) -> None:
    client, db_file = _make_client(tmp_path)
    with client:
        assert client.post("/api/stories/demo-seed").status_code == 200

        # Chưa chỉnh sửa -> undo trả 400
        empty_undo = client.post("/api/stories/mau-giang-ho/timeline/undo")
        assert empty_undo.status_code == 400

        # Bước 1: Đổi tọa độ & tên Quán trọ Thanh Phong
        assert (
            client.patch(
                "/api/stories/mau-giang-ho/locations/m1-loc-inn",
                json={"name": "Tửu Lâu Mới", "map_x": 65.0, "map_y": 75.0},
            ).status_code
            == 200
        )
        # Bước 2: Đổi trạng thái nhân vật Lâm Phong -> dead
        assert (
            client.patch(
                "/api/stories/mau-giang-ho/characters/m1-e1/profile",
                json={"life_status": "dead", "faction": "Hắc Đạo"},
            ).status_code
            == 200
        )
        # Bước 3: Xóa địa điểm Quán trọ Thanh Phong (Tửu Lâu Mới)
        del_res = client.delete("/api/stories/mau-giang-ho/locations/m1-loc-inn")
        assert del_res.status_code == 200
        assert del_res.json()["undo_count"] == 3

    # Mô phỏng tải lại hoàn toàn (tạo app/client mới trên cùng file DB)
    app2 = create_app(db_path=db_file)
    with TestClient(app2) as client2:
        # Hoàn tác bước 3 (khôi phục Tửu Lâu Mới & vị trí ở đó)
        u1 = client2.post("/api/stories/mau-giang-ho/timeline/undo")
        assert u1.status_code == 200
        tl_u1 = u1.json()
        assert tl_u1["undo_count"] == 2
        assert any(loc["id"] == "m1-loc-inn" and loc["name"] == "Tửu Lâu Mới" for loc in tl_u1["locations"])

        # Hoàn tác bước 2 (khôi phục life_status Lâm Phong về alive)
        u2 = client2.post("/api/stories/mau-giang-ho/timeline/undo")
        assert u2.status_code == 200
        lam_u2 = next(c for c in u2.json()["characters"] if c["character_id"] == "m1-e1")
        assert lam_u2["life_status"] == "alive"

        # Hoàn tác bước 1 (khôi phục tên Quán trọ Thanh Phong)
        u3 = client2.post("/api/stories/mau-giang-ho/timeline/undo")
        assert u3.status_code == 200
        assert u3.json()["undo_count"] == 0
        assert any(
            loc["id"] == "m1-loc-inn" and loc["name"] == "Quán trọ Thanh Phong"
            for loc in u3.json()["locations"]
        )
