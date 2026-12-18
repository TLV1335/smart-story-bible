"""Kiểm thử nhân vật, tên gọi khác, thống kê nhắc tên và đồng xuất hiện (Thẻ #4)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_characters.sqlite3"
    app = create_app(db_path=db_path)
    with TestClient(app) as test_client:
        conn = get_connection(db_path)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-chinh", "Truyện Chính", "Waku"),
                )
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-phu", "Truyện Phụ", "Waku"),
                )
        finally:
            conn.close()

        story_main = (
            "Chương 1: Gặp mặt\n\n"
            "Lâm Phong bước vào quán trà cùng Tô Mộc. Lâm Phong gọi hai chén trà.\n\n"
            "Ngoài cửa, bóng dáng Hắc Y Nhân thoáng qua.\n\n"
            "Chương 2: Nhắc lại\n\n"
            "Người kể chuyện nhắc tới Phong ca năm xưa từng đi qua nơi này.\n\n"
            "Chương 3: Hội ngộ\n\n"
            "Tô Mộc kể cho Tiểu Mộc nghe chuyện về Phong ca ở thành Nam."
        )
        story_other = (
            "Chương 1: Khác truyện\n\n"
            "Lâm Phong và Tô Mộc cũng xuất hiện ở một truyện hoàn toàn khác."
        )

        assert (
            test_client.post(
                "/api/stories/truyen-chinh/chapters/import",
                files=[("files", ("main.txt", story_main.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        assert (
            test_client.post(
                "/api/stories/truyen-phu/chapters/import",
                files=[("files", ("other.txt", story_other.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        yield test_client, db_path


def test_character_mentions_with_aliases_and_co_mentions(client_with_stories):
    test_client, db_path = client_with_stories

    c1 = test_client.post(
        "/api/stories/truyen-chinh/characters",
        json={"primary_name": "Lâm Phong", "aliases": ["Phong ca"]},
    )
    assert c1.status_code == 200
    lam_phong_id = c1.json()["id"]

    c2 = test_client.post(
        "/api/stories/truyen-chinh/characters",
        json={"primary_name": "Tô Mộc", "aliases": ["Tiểu Mộc"]},
    )
    assert c2.status_code == 200
    to_moc_id = c2.json()["id"]

    c3 = test_client.post(
        "/api/stories/truyen-chinh/characters",
        json={"primary_name": "Hắc Y Nhân", "aliases": []},
    )
    assert c3.status_code == 200

    # Tạo cùng tên nhân vật ở truyện khác -> không được cộng lẫn
    c_other = test_client.post(
        "/api/stories/truyen-phu/characters",
        json={"primary_name": "Lâm Phong", "aliases": []},
    )
    assert c_other.status_code == 200

    detail_resp = test_client.get(f"/api/stories/truyen-chinh/characters/{lam_phong_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    # Chương 1: "Lâm Phong" x2; Chương 2 (chỉ dùng tên gọi khác): "Phong ca" x1; Chương 3: "Phong ca" x1
    assert detail["first_chapter"] == 1
    assert detail["last_chapter"] == 3
    assert detail["total_mentions"] == 4
    assert [ch["number"] for ch in detail["chapters"]] == [1, 2, 3]
    assert [ch["mention_count"] for ch in detail["chapters"]] == [2, 1, 1]

    # Đồng xuất hiện với Tô Mộc (đoạn 1 chương 1 + đoạn 1 chương 3 = 2 đoạn chung, 2 chương chung)
    co_names = {item["character_id"]: item for item in detail["co_mentions"]}
    assert to_moc_id in co_names
    assert co_names[to_moc_id]["shared_paragraphs"] == 2
    assert co_names[to_moc_id]["shared_chapters"] == 2

    # Nhắc tên không tự tạo bằng chứng hay xác nhận nhân vật có mặt
    conn = get_connection(db_path)
    try:
        ev_count = conn.execute("SELECT COUNT(*) FROM evidences").fetchone()[0]
        assert ev_count == 0
    finally:
        conn.close()


def test_update_aliases_recalculates_mentions(client_with_stories):
    test_client, _ = client_with_stories
    created = test_client.post(
        "/api/stories/truyen-chinh/characters",
        json={"primary_name": "Lâm Phong", "aliases": []},
    ).json()
    char_id = created["id"]

    before = test_client.get(f"/api/stories/truyen-chinh/characters/{char_id}").json()
    assert before["total_mentions"] == 2
    assert before["last_chapter"] == 1

    updated = test_client.put(
        f"/api/stories/truyen-chinh/characters/{char_id}/aliases",
        json={"aliases": ["Phong ca"]},
    )
    assert updated.status_code == 200

    after = test_client.get(f"/api/stories/truyen-chinh/characters/{char_id}").json()
    assert after["total_mentions"] == 4
    assert after["last_chapter"] == 3


def test_character_detail_unknown_or_wrong_story_returns_404(client_with_stories):
    test_client, _ = client_with_stories
    created = test_client.post(
        "/api/stories/truyen-phu/characters",
        json={"primary_name": "Lâm Phong", "aliases": []},
    ).json()

    resp = test_client.get(f"/api/stories/truyen-chinh/characters/{created['id']}")
    assert resp.status_code == 404


def test_demo_seed_characters_have_nonzero_mentions(client_with_stories):
    test_client, _ = client_with_stories
    assert test_client.post("/api/stories/demo-seed").status_code == 200
    chars = test_client.get("/api/stories/mau-giang-ho/characters").json()["characters"]
    by_name = {c["primary_name"]: c for c in chars}
    assert by_name["Lâm Phong"]["total_mentions"] == 3
    assert by_name["Tô Mộc"]["total_mentions"] == 3


def test_character_backlinks_distinguish_present_vs_mentioned_only(client_with_stories):
    test_client, _ = client_with_stories
    assert test_client.post("/api/stories/demo-seed").status_code == 200
    chars = test_client.get("/api/stories/mau-giang-ho/characters").json()["characters"]
    lam_id = next(c["id"] for c in chars if c["primary_name"] == "Lâm Phong")

    # Nạp 1 dữ kiện cảnh chính ở chương 1 và 1 dữ kiện hồi tưởng ở chương 2
    imp = test_client.post(
        "/api/stories/mau-giang-ho/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "đến",
                    "object": "quán trọ",
                    "start_chapter": 1,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
                    },
                },
                {
                    "subject": "Lâm Phong",
                    "relation": "được nhắc trong",
                    "object": "hồi tưởng",
                    "start_chapter": 2,
                    "scene_context": "flashback",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Đoạn mở đầu của Chương 2: Quán trọ.",
                    },
                },
            ]
        },
    )
    assert imp.status_code == 200

    detail = test_client.get(f"/api/stories/mau-giang-ho/characters/{lam_id}").json()
    backlinks = detail["backlinks"]
    assert len(backlinks) >= 2
    ch1_bl = next(b for b in backlinks if b["chapter_number"] == 1)
    ch2_bl = next(b for b in backlinks if b["chapter_number"] == 2)
    assert ch1_bl["presence_type"] == "present"
    assert ch2_bl["presence_type"] == "mentioned_only"
    assert ch2_bl["location_name"] is None


def test_case_sensitive_single_names_and_compound_name_filtering(client_with_stories) -> None:
    test_client, _ = client_with_stories
    created = test_client.post(
        "/api/stories",
        json={"title": "Truyện kiểm tra tên chuẩn", "author": "Waku"},
    )
    assert created.status_code == 200
    story_id = created.json()["id"]

    imp_ch = test_client.post(
        f"/api/stories/{story_id}/chapters/import",
        files={
            "files": (
                "ch1.txt",
                "Chương 1: Buổi sáng\n\nNgày mai trời sẽ nắng, âm thanh ngoài phố rất ồn ào. Mai bước vào phòng cùng Thanh.".encode("utf-8"),
                "text/plain",
            )
        },
    )
    assert imp_ch.status_code == 200

    # Chặn tạo nhân vật tên cụm
    bad_char = test_client.post(
        f"/api/stories/{story_id}/characters",
        json={"primary_name": "Mai và Thanh", "aliases": []},
    )
    assert bad_char.status_code == 400

    assert test_client.post(f"/api/stories/{story_id}/characters", json={"primary_name": "Mai", "aliases": []}).status_code == 200
    assert test_client.post(f"/api/stories/{story_id}/characters", json={"primary_name": "Thanh", "aliases": []}).status_code == 200
    assert test_client.post(f"/api/stories/{story_id}/characters", json={"primary_name": "Hùng", "aliases": []}).status_code == 200

    chars = test_client.get(f"/api/stories/{story_id}/characters").json()["characters"]
    by_name = {c["primary_name"]: c for c in chars}
    # "ngày mai" và "âm thanh" viết thường KHÔNG được đếm là Mai / Thanh
    assert by_name["Mai"]["total_mentions"] == 1
    assert by_name["Thanh"]["total_mentions"] == 1
    assert by_name["Hùng"]["total_mentions"] == 0
    assert by_name["Hùng"]["is_suspect"] is True

    # Overview không trộn nhân vật 0 lần nhắc vào thống kê
    ov = test_client.get(f"/api/stories/{story_id}/overview").json()
    assert ov["character_count"] == 2


def test_character_identity_summary_uses_meaningful_ab_facts_and_dedupes(client_with_stories):
    test_client, db_path = client_with_stories
    created = test_client.post(
        "/api/stories/truyen-chinh/characters",
        json={"primary_name": "Lâm Phong", "aliases": ["Phong ca"]},
    ).json()
    conn = get_connection(db_path)
    try:
        chapter_id = conn.execute(
            "SELECT id FROM chapters WHERE story_id = 'truyen-chinh' AND number = 1"
        ).fetchone()["id"]
        paragraph_id = conn.execute(
            "SELECT id FROM paragraphs WHERE chapter_id = ? ORDER BY position LIMIT 1",
            (chapter_id,),
        ).fetchone()["id"]
        facts = [
            ("A", "dữ kiện nền", "Lâm Phong là kiếm khách học nghề ở thành Nam và làm thêm tại quán trà."),
            ("B", "biến động", "Lâm Phong cam kết bảo vệ Tô Mộc và không rời thành Nam khi chưa trả hết nợ."),
            ("B", "biến động", "Lâm Phong cam kết bảo vệ Tô Mộc và không rời thành Nam khi chưa trả hết nợ."),
        ]
        with conn:
            for index, (tang, relation, world_truth) in enumerate(facts):
                evidence_id = f"identity-evidence-{index}"
                conn.execute(
                    "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text) VALUES (?, ?, ?, ?, ?)",
                    (evidence_id, "truyen-chinh", chapter_id, paragraph_id, "Lâm Phong bước vào quán trà cùng Tô Mộc."),
                )
                conn.execute(
                    """
                    INSERT INTO facts (
                        id, story_id, subject_name, predicate, object_name, start_chapter,
                        evidence_id, review_status, fact_tier, world_truth, tang
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'approved', 'core', ?, ?)
                    """,
                    (
                        f"identity-fact-{index}", "truyen-chinh", "Lâm Phong", relation,
                        "Tô Mộc", 1, evidence_id, world_truth, tang,
                    ),
                )
    finally:
        conn.close()

    chars = test_client.get("/api/stories/truyen-chinh/characters").json()["characters"]
    summary = next(c for c in chars if c["id"] == created["id"])["identity_summary"]
    assert "kiếm khách học nghề" in summary
    assert summary.count("cam kết bảo vệ") == 1
    assert "biến động" not in summary
