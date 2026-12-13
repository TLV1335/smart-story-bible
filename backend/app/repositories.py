"""Truy vấn dữ liệu theo story_id từ SQLite."""

from __future__ import annotations

import sqlite3

from app.schemas import StoryOverview, StorySummary


def list_stories(conn: sqlite3.Connection) -> list[StorySummary]:
    rows = conn.execute(
        "SELECT id, title, author FROM stories ORDER BY created_at ASC, id ASC"
    ).fetchall()
    return [StorySummary(id=row["id"], title=row["title"], author=row["author"]) for row in rows]


def get_story_overview(conn: sqlite3.Connection, story_id: str) -> StoryOverview | None:
    story = conn.execute(
        "SELECT id, title FROM stories WHERE id = ?",
        (story_id,),
    ).fetchone()
    if story is None:
        return None

    chapter_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM chapters WHERE story_id = ?",
        (story_id,),
    ).fetchone()["cnt"]

    character_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM entities WHERE story_id = ? AND kind = 'character'",
        (story_id,),
    ).fetchone()["cnt"]

    pending_clue_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM clues WHERE story_id = ? AND status = 'pending'",
        (story_id,),
    ).fetchone()["cnt"]

    return StoryOverview(
        story_id=story["id"],
        title=story["title"],
        chapter_count=int(chapter_count),
        character_count=int(character_count),
        pending_clue_count=int(pending_clue_count),
    )


def seed_demo_stories(conn: sqlite3.Connection) -> list[StorySummary]:
    """Tạo 2 truyện mẫu giả lập với số liệu khác nhau nếu chưa có."""
    demo_data = [
        (
            "mau-giang-ho",
            "Truyện mẫu 1 — Giang hồ ký",
            "Dữ liệu mẫu",
            [("m1-c1", 1, "Chương 1: Đêm mưa"), ("m1-c2", 2, "Chương 2: Quán trọ"), ("m1-c3", 3, "Chương 3: Mảnh ngọc")],
            [("m1-e1", "character", "Lâm Phong"), ("m1-e2", "character", "Tô Mộc")],
            [("m1-cl1", "Mảnh ngọc vỡ ở quán trọ", "pending"), ("m1-cl2", "Mật thư đã giải", "resolved")],
        ),
        (
            "mau-pho-co",
            "Truyện mẫu 2 — Phố cổ",
            "Dữ liệu mẫu",
            [("m2-c1", 1, "Chương 1: Tiếng chuông đêm")],
            [
                ("m2-e1", "character", "Minh Anh"),
                ("m2-e2", "character", "Ông Tư"),
                ("m2-e3", "character", "Bác sĩ Hải"),
                ("m2-e4", "character", "Cô Lan"),
            ],
            [
                ("m2-cl1", "Chiếc chìa khóa đồng không rõ chủ", "pending"),
                ("m2-cl2", "Bức ảnh cũ thiếu góc phải", "pending"),
                ("m2-cl3", "Con số viết sau đồng hồ", "pending"),
            ],
        ),
    ]

    with conn:
        for story_id, title, author, chapters, entities, clues in demo_data:
            conn.execute(
                "INSERT OR IGNORE INTO stories (id, title, author) VALUES (?, ?, ?)",
                (story_id, title, author),
            )
            for chap_id, num, chap_title in chapters:
                conn.execute(
                    "INSERT OR IGNORE INTO chapters (id, story_id, number, title) VALUES (?, ?, ?, ?)",
                    (chap_id, story_id, num, chap_title),
                )
            for ent_id, kind, name in entities:
                conn.execute(
                    "INSERT OR IGNORE INTO entities (id, story_id, kind, primary_name) VALUES (?, ?, ?, ?)",
                    (ent_id, story_id, kind, name),
                )
            for clue_id, content, status in clues:
                conn.execute(
                    "INSERT OR IGNORE INTO clues (id, story_id, content, status) VALUES (?, ?, ?, ?)",
                    (clue_id, story_id, content, status),
                )

    return list_stories(conn)
