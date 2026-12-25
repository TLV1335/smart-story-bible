"""Kiểm thử trả trường tang='C' trên manh mối (#6) và sửa tầng/câu hỏi dữ kiện đã duyệt (#2)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("STORY_BIBLE_AUTH_REQUIRED", "false")
    db_file = tmp_path / "layer_c.sqlite3"
    init_db(db_file)
    return TestClient(create_app(db_path=db_file))


def test_clues_include_source_fact_tang_c(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Câu Hỏi Mở Tầng C"}).json()["id"]
    md = "# Chương 1: Khởi đầu\n\nChiếc khóa đồng có khắc dấu lạ mà chưa ai hiểu.\n".encode("utf-8")
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch1.md", md, "text/markdown"))],
        ).status_code
        == 200
    )

    imp = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Khóa đồng",
                    "relation": "có khắc dấu lạ",
                    "object": "",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "review_status": "approved",
                    "tang": "C",
                    "is_clue": True,
                    "clue_content": "Dấu lạ trên khóa đồng có ý nghĩa gì?",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Chiếc khóa đồng có khắc dấu lạ mà chưa ai hiểu.",
                    },
                }
            ]
        },
    )
    assert imp.status_code == 200, imp.text

    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    assert len(clues) == 1
    assert clues[0]["tang"] == "C"
    assert clues[0]["status"] == "pending"


def test_inline_edit_approved_fact_updates_tang_and_syncs_clues(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Sửa Dữ Kiện Đã Duyệt"}).json()["id"]
    md = "# Chương 1: Mở đầu\n\nMinh giấu bức thư sau kệ sách.\n".encode("utf-8")
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch1.md", md, "text/markdown"))],
        ).status_code
        == 200
    )

    imp = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Minh",
                    "relation": "giấu bức thư",
                    "object": "kệ sách",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "review_status": "approved",
                    "tang": "A",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Minh giấu bức thư sau kệ sách.",
                    },
                }
            ]
        },
    )
    assert imp.status_code == 200, imp.text
    fact_id = imp.json()["accepted"][0]["id"]
    assert client.get(f"/api/stories/{story_id}/clues").json()["clues"] == []

    # Sửa dữ kiện đã duyệt thành tầng C kèm câu hỏi mở -> manh mối tầng C xuất hiện ngay
    upd = client.put(
        f"/api/stories/{story_id}/facts/{fact_id}",
        json={
            "subject": "Minh",
            "relation": "giấu bức thư",
            "object": "kệ sách",
            "certainty": "confirmed",
            "tang": "C",
            "clue_content": "Vì sao Minh phải giấu bức thư sau kệ sách?",
        },
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["tang"] == "C"

    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    assert len(clues) == 1
    assert clues[0]["tang"] == "C"
    assert "giấu bức thư" in clues[0]["content"]
