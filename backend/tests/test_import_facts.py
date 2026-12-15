"""Kiểm thử nạp dữ kiện JSON từ Muse kèm kiểm chứng bằng chứng và duyệt 5 chương đầu (Thẻ #6)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_stories(tmp_path: Path):
    db_path = tmp_path / "test_facts.sqlite3"
    app = create_app(db_path=db_path)
    with TestClient(app) as test_client:
        conn = get_connection(db_path)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-a", "Truyện A", "Waku"),
                )
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-b", "Truyện B", "Waku"),
                )
        finally:
            conn.close()

        story_a = (
            "Chương 1: Đêm mưa\n\n"
            "Ngoài sân gió thổi mạnh.\n\n"
            "Lâm Phong nói: “Mảnh ngọc vỡ này là của sư phụ…” rồi cất vào túi.\n\n"
            "Chương 2: Quán trà\n\n"
            "Tô Mộc đưa cho Lâm Phong một phong thư."
        )
        story_b = (
            "Chương 1: Truyện khác\n\n"
            "Câu này chỉ tồn tại ở Truyện B."
        )
        assert (
            test_client.post(
                "/api/stories/truyen-a/chapters/import",
                files=[("files", ("a.txt", story_a.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        assert (
            test_client.post(
                "/api/stories/truyen-b/chapters/import",
                files=[("files", ("b.txt", story_b.encode("utf-8"), "text/plain"))],
            ).status_code
            == 200
        )
        yield test_client


def test_import_facts_accepts_normalized_substring_and_shows_on_character_page(client_with_stories):
    test_client = client_with_stories

    char_resp = test_client.post(
        "/api/stories/truyen-a/characters",
        json={"primary_name": "Lâm Phong", "aliases": ["Phong ca"]},
    )
    assert char_resp.status_code == 200
    char_id = char_resp.json()["id"]

    # Bản trích dùng NFD/ngoặc thẳng/3 chấm thường, trong khi văn bản gốc dùng ngoặc cong và "…"
    nfd_quote = "Lâm Phong nói: \"Mảnh ngọc vỡ này là của sư phụ...\""
    payload = {
        "only_first_5_chapters": False,
        "facts": [
            {
                "subject": "Lâm Phong",
                "relation": "cất giữ",
                "object": "mảnh ngọc vỡ",
                "start_chapter": 1,
                "scene_context": "main",
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 2,
                    "quote_text": nfd_quote,
                },
            }
        ],
    }

    resp = test_client.post("/api/stories/truyen-a/facts/import", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted_count"] == 1
    assert data["rejected_count"] == 0

    detail = test_client.get(f"/api/stories/truyen-a/characters/{char_id}").json()
    assert len(detail["facts"]) == 1
    fact = detail["facts"][0]
    assert fact["subject"] == "Lâm Phong"
    assert fact["relation"] == "cất giữ"
    assert fact["object"] == "mảnh ngọc vỡ"
    assert fact["chapter_number"] == 1
    assert fact["paragraph_position"] == 2
    assert fact["quote_text"] == nfd_quote


def test_import_facts_rejects_quote_in_wrong_paragraph_or_wrong_story(client_with_stories):
    test_client = client_with_stories

    payload = {
        "only_first_5_chapters": False,
        "facts": [
            {
                "subject": "Lâm Phong",
                "relation": "nói",
                "object": "sư phụ",
                "start_chapter": 1,
                "evidence": {
                    "chapter_number": 1,
                    # Câu này nằm ở đoạn 2 chứ không phải đoạn 1
                    "paragraph_position": 1,
                    "quote_text": "cất vào túi.",
                },
            },
            {
                "subject": "Lâm Phong",
                "relation": "ở",
                "object": "Truyện B",
                "start_chapter": 1,
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 1,
                    "quote_text": "Câu này chỉ tồn tại ở Truyện B.",
                },
            },
        ],
    }

    resp = test_client.post("/api/stories/truyen-a/facts/import", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["accepted_count"] == 0
    assert data["rejected_count"] == 2
    assert len(data["rejected"]) == 2


def test_import_facts_supports_100_chapters_first_5_preview_then_full(client_with_stories):
    test_client = client_with_stories

    # Nạp bộ mẫu 100 chương vào Truyện A
    parts = [
        f"Chương {i}: Tiêu đề {i}\n\nNhân vật chính xuất hiện ở chương {i}."
        for i in range(1, 101)
    ]
    import_resp = test_client.post(
        "/api/stories/truyen-a/chapters/import",
        files=[("files", ("100.txt", "\n\n".join(parts).encode("utf-8"), "text/plain"))],
    )
    assert import_resp.status_code == 200

    facts_payload = [
        {
            "subject": "Nhân vật chính",
            "relation": "xuất hiện",
            "object": f"chương {i}",
            "start_chapter": i,
            "evidence": {
                "chapter_number": i,
                "paragraph_position": 1,
                "quote_text": f"Nhân vật chính xuất hiện ở chương {i}.",
            },
        }
        for i in range(1, 11)
    ]

    # Bước 1: Duyệt thử 5 chương đầu
    sample_resp = test_client.post(
        "/api/stories/truyen-a/facts/import-file",
        data={"only_first_5_chapters": "true"},
        files=[
            (
                "file",
                (
                    "facts.json",
                    json.dumps({"facts": facts_payload}).encode("utf-8"),
                    "application/json",
                ),
            )
        ],
    )
    assert sample_resp.status_code == 200
    sample_data = sample_resp.json()
    assert sample_data["accepted_count"] == 5
    assert sample_data["deferred_count"] == 5

    # Bước 2: Tác giả duyệt xong -> nạp toàn bộ phần còn lại
    full_resp = test_client.post(
        "/api/stories/truyen-a/facts/import-file",
        data={"only_first_5_chapters": "false"},
        files=[
            (
                "file",
                (
                    "facts.json",
                    json.dumps({"facts": facts_payload}).encode("utf-8"),
                    "application/json",
                ),
            )
        ],
    )
    assert full_resp.status_code == 200
    full_data = full_resp.json()
    # 5 dữ kiện đầu đã có nên bỏ qua trùng (hoặc báo rõ), 5 dữ kiện sau được thêm mới
    assert full_data["accepted_count"] == 5
    assert full_data["deferred_count"] == 0


def test_replace_existing_facts_cleans_compound_characters_and_deduplicates(client_with_stories):
    test_client = client_with_stories
    db_path = test_client.app.state.db_path

    # Chèn sẵn một nhân vật cụm ghép giả lập trong kho để kiểm tra cơ chế dọn sạch
    import sqlite3

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, 'character', ?)",
            ("char-cum-gia-lap", "truyen-a", "Lâm Phong và Thanh"),
        )

    # Nạp bộ dữ kiện cũ ban đầu
    old_resp = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "nhặt được",
                    "object": "chìa khóa đồng",
                    "start_chapter": 1,
                    "scene_context": "main",
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 2,
                        "quote_text": "cất vào túi.",
                    },
                }
            ]
        },
    )
    assert old_resp.status_code == 200
    assert old_resp.json()["accepted_count"] == 1

    # Nếu tệp thay thế không có dữ kiện hợp lệ nào -> KHÔNG xóa dữ kiện cũ
    bad_replace = test_client.post(
        "/api/stories/truyen-a/facts/import",
        json={
            "replace_existing": True,
            "facts": [
                {
                    "subject": "Lâm Phong",
                    "relation": "giả",
                    "object": "không khớp",
                    "start_chapter": 1,
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Câu trích bịa không có trong chương.",
                    },
                }
            ],
        },
    )
    assert bad_replace.status_code == 200
    assert bad_replace.json()["replaced_count"] == 0
    assert len(test_client.get("/api/stories/truyen-a/facts/review-queue?status=approved").json()["facts"]) == 1

    # Nạp thay thế bằng bộ dữ kiện sạch (kèm 1 mục trùng ngay trong tệp để kiểm tra gộp trùng)
    clean_item = {
        "subject": "Lâm Phong",
        "relation": "cầm",
        "object": "chìa khóa đồng cổ",
        "start_chapter": 1,
        "scene_context": "main",
        "certainty": "confirmed",
        "evidence": {
            "chapter_number": 1,
            "paragraph_position": 2,
            "quote_text": "cất vào túi.",
        },
    }
    clean_resp = test_client.post(
        "/api/stories/truyen-a/facts/import-file",
        data={"only_first_5_chapters": "false", "replace_existing": "true"},
        files=[
            (
                "file",
                (
                    "clean_facts.json",
                    json.dumps({"facts": [clean_item, clean_item]}).encode("utf-8"),
                    "application/json",
                ),
            )
        ],
    )
    assert clean_resp.status_code == 200
    body = clean_resp.json()
    assert body["replaced_count"] == 1
    assert body["removed_compound_entities"] == 1
    assert body["accepted_count"] == 1
    assert body["skipped_count"] == 1

    chars = test_client.get("/api/stories/truyen-a/characters").json()["characters"]
    assert all("Lâm Phong và Thanh" != c["primary_name"] for c in chars)
