"""Kiểm thử API tổng quan và tách biệt dữ liệu theo story_id (Thẻ #1)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "test_story_bible.sqlite3"
    app = create_app(db_path=db_path)
    with TestClient(app) as test_client:
        yield test_client, db_path


def _seed_two_stories(db_path: Path) -> None:
    conn = get_connection(db_path)
    try:
        with conn:
            conn.execute(
                "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                ("truyen-1", "Truyện mẫu 1 — Giang hồ ký", "Waku"),
            )
            conn.execute(
                "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                ("truyen-2", "Truyện mẫu 2 — Phố cổ", "Waku"),
            )
            # Truyện 1: 3 chương, 2 nhân vật, 1 manh mối đang chờ (1 manh mối đã trả)
            for idx in range(1, 4):
                conn.execute(
                    "INSERT INTO chapters (id, story_id, number, title) VALUES (?, ?, ?, ?)",
                    (f"c1-{idx}", "truyen-1", idx, f"Chương {idx}"),
                )
            conn.execute(
                "INSERT INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, ?, ?)",
                ("e1-1", "truyen-1", "character", "Lâm Phong"),
            )
            conn.execute(
                "INSERT INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, ?, ?)",
                ("e1-2", "truyen-1", "character", "Tô Mộc"),
            )
            # Địa điểm không được tính vào số nhân vật
            conn.execute(
                "INSERT INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, ?, ?)",
                ("e1-loc", "truyen-1", "location", "Thành Nam"),
            )
            conn.execute(
                "INSERT INTO clues (id, story_id, content, status, origin, clue_key) VALUES (?, ?, ?, ?, ?, ?)",
                ("cl1-1", "truyen-1", "Mảnh ngọc vỡ ở chương 1", "pending", "manual", "manual:cl1-1"),
            )
            conn.execute(
                "INSERT INTO clues (id, story_id, content, status, origin, clue_key) VALUES (?, ?, ?, ?, ?, ?)",
                ("cl1-2", "truyen-1", "Bức thư mật đã giải", "resolved", "manual", "manual:cl1-2"),
            )

            # Truyện 2: 1 chương, 4 nhân vật, 3 manh mối đang chờ
            conn.execute(
                "INSERT INTO chapters (id, story_id, number, title) VALUES (?, ?, ?, ?)",
                ("c2-1", "truyen-2", 1, "Chương 1"),
            )
            for idx in range(1, 5):
                conn.execute(
                    "INSERT INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, ?, ?)",
                    (f"e2-{idx}", "truyen-2", "character", f"Nhân vật {idx}"),
                )
            for idx in range(1, 4):
                conn.execute(
                    "INSERT INTO clues (id, story_id, content, status, origin, clue_key) VALUES (?, ?, ?, ?, ?, ?)",
                    (f"cl2-{idx}", "truyen-2", f"Manh mối {idx}", "pending", "manual", f"manual:cl2-{idx}"),
                )
    finally:
        conn.close()


def test_health_endpoint_ok(client):
    test_client, _ = client
    resp = test_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


def test_empty_stories_returns_empty_list(client):
    test_client, _ = client
    resp = test_client.get("/api/stories")
    assert resp.status_code == 200
    assert resp.json() == {"stories": []}


def test_overview_isolates_counts_by_story_id(client):
    test_client, db_path = client
    _seed_two_stories(db_path)

    stories_resp = test_client.get("/api/stories")
    assert stories_resp.status_code == 200
    stories = stories_resp.json()["stories"]
    assert [s["id"] for s in stories] == ["truyen-1", "truyen-2"]

    ov1 = test_client.get("/api/stories/truyen-1/overview")
    assert ov1.status_code == 200
    assert ov1.json() == {
        "story_id": "truyen-1",
        "title": "Truyện mẫu 1 — Giang hồ ký",
        "chapter_count": 3,
        "character_count": 2,
        "pending_clue_count": 1,
    }

    ov2 = test_client.get("/api/stories/truyen-2/overview")
    assert ov2.status_code == 200
    assert ov2.json() == {
        "story_id": "truyen-2",
        "title": "Truyện mẫu 2 — Phố cổ",
        "chapter_count": 1,
        "character_count": 4,
        "pending_clue_count": 3,
    }


def test_overview_unknown_story_returns_404(client):
    test_client, _ = client
    resp = test_client.get("/api/stories/khong-ton-tai/overview")
    assert resp.status_code == 404


def test_demo_seed_creates_two_distinct_stories_without_duplicating(client):
    test_client, _ = client
    first = test_client.post("/api/stories/demo-seed")
    assert first.status_code == 200
    second = test_client.post("/api/stories/demo-seed")
    assert second.status_code == 200

    stories = test_client.get("/api/stories").json()["stories"]
    assert len(stories) == 2

    ov_a = test_client.get(f"/api/stories/{stories[0]['id']}/overview").json()
    ov_b = test_client.get(f"/api/stories/{stories[1]['id']}/overview").json()
    assert (ov_a["chapter_count"], ov_a["character_count"], ov_a["pending_clue_count"]) != (
        ov_b["chapter_count"],
        ov_b["character_count"],
        ov_b["pending_clue_count"],
    )


def test_init_db_supports_fts5(tmp_path: Path):
    db_path = tmp_path / "fts.sqlite3"
    init_db(db_path)
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='paragraphs_fts'"
        ).fetchall()
        assert len(rows) == 1
    finally:
        conn.close()
