from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("STORY_BIBLE_AUTH_REQUIRED", "false")
    db_file = tmp_path / "chapter_links.sqlite3"
    init_db(db_file)
    return TestClient(create_app(db_path=db_file))


def test_chapter_detail_returns_cross_chapter_linked_facts(tmp_path: Path, monkeypatch) -> None:
    client = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Liên Kết Chương"}).json()["id"]
    other_id = client.post("/api/stories", json={"title": "Truyện Khác"}).json()["id"]

    sample_md = (
        "# Chương 1: Mở đầu\n\n"
        "Lan giữ chiếc chìa khóa đồng ở bến tàu.\n\n"
        "# Chương 2: Biến cố\n\n"
        "Minh thấy dấu trăng khuyết trên chiếc chìa khóa đồng.\n\n"
        "# Chương 3: Khám phá\n\n"
        "Dấu trăng khuyết hóa ra mở được kho cũ.\n"
    ).encode("utf-8")
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("truyen.md", sample_md, "text/markdown"))],
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/stories/{other_id}/chapters/import",
            files=[("files", ("khac.md", sample_md, "text/markdown"))],
        ).status_code
        == 200
    )

    # Nạp 3 dữ kiện: C1 có thread 'key-thread', C2 liên kết qua cùng thread + start/end spanning C1..C3,
    # C3 không có thread nhưng nằm ngoài C1.
    facts_payload = {
        "facts": [
            {
                "subject": "Lan",
                "relation": "giữ chìa khóa đồng",
                "object": "chìa khóa đồng",
                "start_chapter": 1,
                "end_chapter": None,
                "certainty": "confirmed",
                "review_status": "approved",
                "clue_thread_id": "key-thread",
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 1,
                    "quote_text": "Lan giữ chiếc chìa khóa đồng ở bến tàu.",
                },
            },
            {
                "subject": "Minh",
                "relation": "phát hiện dấu trăng khuyết",
                "object": "chìa khóa đồng",
                "start_chapter": 2,
                "end_chapter": None,
                "certainty": "confirmed",
                "review_status": "approved",
                "clue_thread_id": "key-thread",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Minh thấy dấu trăng khuyết trên chiếc chìa khóa đồng.",
                },
            },
            {
                "subject": "Kho cũ",
                "relation": "bị khóa suốt từ chương 1 tới chương 3",
                "object": "",
                "start_chapter": 1,
                "end_chapter": 3,
                "certainty": "confirmed",
                "review_status": "approved",
                "evidence": {
                    "chapter_number": 3,
                    "paragraph_position": 1,
                    "quote_text": "Dấu trăng khuyết hóa ra mở được kho cũ.",
                },
            },
        ]
    }
    imp = client.post(f"/api/stories/{story_id}/facts/import", json=facts_payload)
    assert imp.status_code == 200, imp.text

    # Nạp cùng clue_thread_id vào truyện khác để kiểm tra cách ly story_id
    other_imp = client.post(
        f"/api/stories/{other_id}/facts/import",
        json={"facts": [facts_payload["facts"][1]]},
    )
    assert other_imp.status_code == 200

    chaps = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    ch1_id = chaps[0]["id"]
    ch1_detail = client.get(f"/api/stories/{story_id}/chapters/{ch1_id}").json()

    assert len(ch1_detail["facts"]) == 1
    assert ch1_detail["facts"][0]["subject"] == "Lan"

    linked_subjects = {f["subject"] for f in ch1_detail["linked_facts"]}
    assert "Minh" in linked_subjects  # cùng clue_thread_id
    assert "Kho cũ" in linked_subjects  # start_chapter=1..end_chapter=3 giao với Ch.1
    assert len(ch1_detail["linked_facts"]) == 2  # không lẫn dữ kiện từ truyện khác
