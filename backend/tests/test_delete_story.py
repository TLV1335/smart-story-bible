"""Kiểm thử API xóa truyện và cô lập dữ liệu truyện khác (Issue #143)."""

from __future__ import annotations

from pathlib import Path

from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import app as default_app
from app.main import create_app


def _make_client(tmp_path: Path, **kwargs) -> tuple[TestClient, Path]:
    db_path = tmp_path / "test_delete_story.sqlite3"
    init_db(db_path)
    app = create_app(db_path=db_path, **kwargs)
    return TestClient(app), db_path


def _seed_simulated_stories(client: TestClient) -> tuple[str, str]:
    s1 = client.post("/api/stories", json={"title": "Truyện Sẽ Xóa", "author": "Tác giả A"}).json()
    s2 = client.post("/api/stories", json={"title": "Truyện Giữ Lại", "author": "Tác giả B"}).json()
    s1_id = s1["id"]
    s2_id = s2["id"]

    imp1 = client.post(
        f"/api/stories/{s1_id}/chapters/import",
        files=[
            (
                "files",
                (
                    "tap1.txt",
                    (
                        "Chương 1: Khởi đầu\n\nLâm Phong bước vào tửu lâu với thanh kiếm cũ.\n\n"
                        "Chương 2: Bí mật\n\nTô Mộc giấu bức thư trong tay áo."
                    ).encode("utf-8"),
                    "text/plain",
                ),
            )
        ],
    )
    assert imp1.status_code == 200

    imp2 = client.post(
        f"/api/stories/{s2_id}/chapters/import",
        files=[
            (
                "files",
                (
                    "tap2.txt",
                    "Chương 1: Phố cổ\n\nLâm Phong và Minh An gặp nhau dưới mái hiên cũ.".encode("utf-8"),
                    "text/plain",
                ),
            )
        ],
    )
    assert imp2.status_code == 200

    # Nạp dữ kiện, nhân vật, manh mối cho cả hai truyện
    for sid, quote, ch_num in [
        (s1_id, "Lâm Phong bước vào tửu lâu với thanh kiếm cũ.", 1),
        (s2_id, "Lâm Phong và Minh An gặp nhau dưới mái hiên cũ.", 1),
    ]:
        facts_res = client.post(
            f"/api/stories/{sid}/facts/import",
            json={
                "facts": [
                    {
                        "subject": "Lâm Phong",
                        "relation": "xuất hiện tại",
                        "object": "bối cảnh đầu",
                        "start_chapter": ch_num,
                        "certainty": "confirmed",
                        "evidence": {
                            "chapter_number": ch_num,
                            "paragraph_position": 1,
                            "quote_text": quote,
                        },
                    }
                ],
                "only_first_5_chapters": False,
            },
        )
        assert facts_res.status_code == 200
        assert facts_res.json()["accepted_count"] == 1

    c1_id = client.get(f"/api/stories/{s1_id}/chapters").json()["chapters"][0]["id"]
    p1_id = client.get(f"/api/stories/{s1_id}/chapters/{c1_id}").json()["paragraphs"][0]["id"]
    clue1 = client.post(
        f"/api/stories/{s1_id}/clues",
        json={
            "chapter_id": c1_id,
            "paragraph_id": p1_id,
            "content": "Thanh kiếm cũ có khắc ký hiệu lạ",
            "quote_text": "Lâm Phong bước vào tửu lâu với thanh kiếm cũ.",
        },
    )
    assert clue1.status_code == 200

    c2_id = client.get(f"/api/stories/{s2_id}/chapters").json()["chapters"][0]["id"]
    p2_id = client.get(f"/api/stories/{s2_id}/chapters/{c2_id}").json()["paragraphs"][0]["id"]
    clue2 = client.post(
        f"/api/stories/{s2_id}/clues",
        json={
            "chapter_id": c2_id,
            "paragraph_id": p2_id,
            "content": "Cuộc hẹn dưới mái hiên cũ",
            "quote_text": "Lâm Phong và Minh An gặp nhau dưới mái hiên cũ.",
        },
    )
    assert clue2.status_code == 200

    return s1_id, s2_id


def test_list_stories_includes_chapter_count(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        s1_id, s2_id = _seed_simulated_stories(client)
        stories = client.get("/api/stories").json()["stories"]
        by_id = {s["id"]: s for s in stories}
        assert by_id[s1_id]["chapter_count"] == 2
        assert by_id[s2_id]["chapter_count"] == 1


def test_delete_story_removes_all_related_data_and_preserves_other_stories(tmp_path: Path) -> None:
    client, db_path = _make_client(tmp_path)
    with client:
        s1_id, s2_id = _seed_simulated_stories(client)

        # Tạo thêm tệp ảnh đại diện mô phỏng cho truyện sẽ xóa và truyện giữ lại
        avatar_dir_1 = tmp_path / "avatars" / s1_id
        avatar_dir_1.mkdir(parents=True, exist_ok=True)
        (avatar_dir_1 / "char1.png").write_bytes(b"fake-png")
        avatar_dir_2 = tmp_path / "avatars" / s2_id
        avatar_dir_2.mkdir(parents=True, exist_ok=True)
        (avatar_dir_2 / "char2.png").write_bytes(b"fake-png-2")

        res = client.delete(f"/api/stories/{s1_id}")
        assert res.status_code == 200
        payload = res.json()
        assert payload == {
            "deleted": True,
            "story_id": s1_id,
            "title": "Truyện Sẽ Xóa",
            "deleted_chapter_count": 2,
        }

        # Truyện đã xóa không còn trong danh sách và trả 404 khi truy vấn lại
        stories = client.get("/api/stories").json()["stories"]
        assert [s["id"] for s in stories] == [s2_id]
        assert client.get(f"/api/stories/{s1_id}/overview").status_code == 404

        # Dữ liệu phụ thuộc của truyện bị xóa phải sạch hoàn toàn (kể cả FTS5 và thư mục avatar)
        conn = get_connection(db_path)
        try:
            assert conn.execute("SELECT COUNT(*) FROM chapters WHERE story_id = ?", (s1_id,)).fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM paragraphs WHERE story_id = ?", (s1_id,)).fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM entities WHERE story_id = ?", (s1_id,)).fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM evidences WHERE story_id = ?", (s1_id,)).fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM facts WHERE story_id = ?", (s1_id,)).fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM clues WHERE story_id = ?", (s1_id,)).fetchone()[0] == 0
            fts_cnt = conn.execute("SELECT COUNT(*) FROM paragraphs_fts WHERE story_id = ?", (s1_id,)).fetchone()[0]
            assert fts_cnt == 0
        finally:
            conn.close()
        assert not avatar_dir_1.exists()

        # Truyện còn lại giữ nguyên chương, dữ kiện, manh mối, tìm kiếm FTS5 và avatar
        ov2 = client.get(f"/api/stories/{s2_id}/overview")
        assert ov2.status_code == 200
        assert ov2.json()["chapter_count"] == 1
        assert ov2.json()["pending_clue_count"] == 1
        search2 = client.get(f"/api/stories/{s2_id}/search", params={"q": "mái hiên"})
        assert search2.status_code == 200
        assert len(search2.json()["results"]) == 1
        assert (avatar_dir_2 / "char2.png").is_file()


def test_delete_unknown_story_returns_404(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        res = client.delete("/api/stories/khong-ton-tai")
        assert res.status_code == 404
        assert res.json()["detail"] == "Không tìm thấy truyện được chọn."


def test_delete_story_requires_auth_when_enabled(tmp_path: Path) -> None:
    from app.auth import hash_password

    client, _ = _make_client(
        tmp_path,
        auth_password_hash=hash_password("matkhau-test-123"),
        auth_secret="bi-mat-test-abc",
        auth_username="tacgia",
        auth_required=True,
    )
    with client:
        # Chưa đăng nhập -> 401
        assert client.delete("/api/stories/bat-ky").status_code == 401
        login_res = client.post(
            "/api/auth/login",
            json={"username": "tacgia", "password": "matkhau-test-123"},
        )
        assert login_res.status_code == 200
        created = client.post("/api/stories", json={"title": "Truyện có khóa"}).json()
        del_res = client.delete(f"/api/stories/{created['id']}")
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True


def test_cors_allows_delete_method() -> None:
    cors_middlewares = [m for m in default_app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_middlewares) == 1
    assert "DELETE" in cors_middlewares[0].kwargs.get("allow_methods", [])
