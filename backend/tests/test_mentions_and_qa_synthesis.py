"""Kiểm thử phát hiện nhân vật chưa có hồ sơ (#5) và tổng hợp hỏi đáp trừu tượng (#7)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path]:
    monkeypatch.setenv("STORY_BIBLE_AUTH_REQUIRED", "false")
    db_file = tmp_path / "mentions_qa.sqlite3"
    init_db(db_file)
    return TestClient(create_app(db_path=db_file)), db_file


def test_unregistered_character_mentions_lists_only_missing_profiles(tmp_path: Path, monkeypatch) -> None:
    client, db_file = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Nhân Vật Nhắc Tên"}).json()["id"]
    md = (
        "# Chương 1: Mở đầu\n\n"
        "Lan gặp Hải và nói chuyện về bức thư.\n\n"
        "# Chương 2: Tiếp diễn\n\n"
        "Hải lại xuất hiện ở bến tàu cùng Minh.\n"
    ).encode("utf-8")
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch.md", md, "text/markdown"))],
        ).status_code
        == 200
    )

    with get_connection(db_file) as conn:
        conn.execute(
            "INSERT INTO entities (id, story_id, kind, primary_name) VALUES ('char-lan', ?, 'character', 'Lan')",
            (story_id,),
        )
        conn.commit()

    imp = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lan",
                    "relation": "gặp",
                    "object": "Hải",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "review_status": "approved",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Lan gặp Hải và nói chuyện về bức thư.",
                    },
                },
                {
                    "subject": "Hải",
                    "relation": "đi cùng",
                    "object": "Minh",
                    "start_chapter": 2,
                    "certainty": "confirmed",
                    "review_status": "approved",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Hải lại xuất hiện ở bến tàu cùng Minh.",
                    },
                },
            ]
        },
    )
    assert imp.status_code == 200, imp.text

    res = client.get(f"/api/stories/{story_id}/characters/unregistered")
    assert res.status_code == 200, res.text
    mentions = res.json()["mentions"]
    names = [m["name"] for m in mentions]
    assert "Lan" not in names  # đã có hồ sơ
    assert "Hải" not in names  # tự tạo hồ sơ khi xuất hiện ở subject
    assert "Minh" in names  # chỉ được nhắc ở object -> chưa có hồ sơ
    minh = next(m for m in mentions if m["name"] == "Minh")
    assert minh["mention_count"] == 1
    assert minh["first_chapter"] == 2
    assert minh["last_chapter"] == 2


def test_abstract_qa_synthesizes_by_subject(tmp_path: Path, monkeypatch) -> None:
    client, _ = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Hỏi Đáp Trừu Tượng"}).json()["id"]
    md = (
        "# Chương 1: Khởi đầu\n\n"
        "Lan giữ bí mật về chiếc chìa khóa đồng.\n\n"
        "# Chương 2: Biến cố\n\n"
        "Minh nắm quyền kiểm soát kho cũ.\n"
    ).encode("utf-8")
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch.md", md, "text/markdown"))],
        ).status_code
        == 200
    )

    imp = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lan",
                    "relation": "biết bí mật",
                    "object": "chìa khóa đồng",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "review_status": "approved",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Lan giữ bí mật về chiếc chìa khóa đồng.",
                    },
                },
                {
                    "subject": "Minh",
                    "relation": "nắm quyền kiểm soát",
                    "object": "kho cũ",
                    "start_chapter": 2,
                    "certainty": "confirmed",
                    "review_status": "approved",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Minh nắm quyền kiểm soát kho cũ.",
                    },
                },
            ]
        },
    )
    assert imp.status_code == 200, imp.text

    res_secret = client.post(
        f"/api/stories/{story_id}/qa",
        json={"question": "Ai biết bí mật về chìa khóa đồng?"},
    )
    assert res_secret.status_code == 200, res_secret.text
    data_secret = res_secret.json()
    assert data_secret["found"] is True
    assert data_secret["retrieval_mode"] == "abstract_hybrid"
    assert "Tổng hợp ai biết gì" in data_secret["conclusion"]
    assert "Lan" in data_secret["conclusion"]

    res_power = client.post(f"/api/stories/{story_id}/qa", json={"question": "Ai nắm quyền ở kho cũ?"})
    assert res_power.status_code == 200, res_power.text
    data_power = res_power.json()
    assert data_power["found"] is True
    assert data_power["retrieval_mode"] == "abstract_hybrid"
    assert "Tổng hợp cán cân/quyền lực" in data_power["conclusion"]
    assert "Minh" in data_power["conclusion"]
