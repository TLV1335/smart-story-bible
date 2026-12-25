"""Kiểm thử các sửa lỗi an toàn dữ liệu (#1 hoàn tác duyệt, #3 giữ mốc timeline có bằng chứng, #8 chu kỳ sao lưu động)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import _get_backup_interval_minutes, create_app
from app.schemas import TimelineCharacterPlacementRequest
from app.timeline import set_character_placement


def _make_client(tmp_path: Path, monkeypatch) -> tuple[TestClient, Path]:
    monkeypatch.setenv("STORY_BIBLE_AUTH_REQUIRED", "false")
    db_file = tmp_path / "data_safety.sqlite3"
    init_db(db_file)
    return TestClient(create_app(db_path=db_file)), db_file


def test_backup_interval_reads_env_dynamically(monkeypatch) -> None:
    monkeypatch.setenv("STORY_BIBLE_BACKUP_INTERVAL_MINUTES", "0")
    assert _get_backup_interval_minutes() == 0

    monkeypatch.setenv("STORY_BIBLE_BACKUP_INTERVAL_MINUTES", "45")
    assert _get_backup_interval_minutes() == 45

    monkeypatch.setenv("STORY_BIBLE_BACKUP_INTERVAL_MINUTES", "-10")
    assert _get_backup_interval_minutes() == 0

    monkeypatch.setenv("STORY_BIBLE_BACKUP_INTERVAL_MINUTES", "khong-hop-le")
    assert _get_backup_interval_minutes() == 0


def test_review_fact_can_undo_back_to_pending(tmp_path: Path, monkeypatch) -> None:
    client, _ = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Hoàn Tác Duyệt"}).json()["id"]
    md = "# Chương 1: Mở đầu\n\nLan giữ chiếc chìa khóa bạc.\n".encode("utf-8")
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
                    "subject": "Lan",
                    "relation": "giữ vật phẩm",
                    "object": "chìa khóa bạc",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "review_status": "pending",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Lan giữ chiếc chìa khóa bạc.",
                    },
                }
            ]
        },
    )
    assert imp.status_code == 200, imp.text
    fact_id = imp.json()["accepted"][0]["id"]

    # Duyệt nhầm -> approved
    r1 = client.post(
        f"/api/stories/{story_id}/facts/{fact_id}/review",
        json={"decision": "approved", "note": "Bấm nhầm"},
    )
    assert r1.status_code == 200
    assert r1.json()["review_status"] == "approved"

    # Hoàn tác về chờ duyệt -> pending
    r2 = client.post(
        f"/api/stories/{story_id}/facts/{fact_id}/review",
        json={"decision": "pending", "note": "Hoàn tác"},
    )
    assert r2.status_code == 200
    assert r2.json()["review_status"] == "pending"

    # Bỏ nhầm -> rejected -> hoàn tác về pending
    r3 = client.post(
        f"/api/stories/{story_id}/facts/{fact_id}/review",
        json={"decision": "rejected", "note": ""},
    )
    assert r3.status_code == 200
    assert r3.json()["review_status"] == "rejected"

    r4 = client.post(
        f"/api/stories/{story_id}/facts/{fact_id}/review",
        json={"decision": "pending", "note": ""},
    )
    assert r4.status_code == 200
    assert r4.json()["review_status"] == "pending"


def test_timeline_move_preserves_evidenced_auto_location(tmp_path: Path, monkeypatch) -> None:
    client, db_file = _make_client(tmp_path, monkeypatch)
    story_id = client.post("/api/stories", json={"title": "Truyện Giữ Bằng Chứng Timeline"}).json()["id"]
    md = "# Chương 1: Khởi đầu\n\nMinh đứng ở bến tàu cũ.\n".encode("utf-8")
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch1.md", md, "text/markdown"))],
        ).status_code
        == 200
    )

    with get_connection(db_file) as conn:
        chap_id = conn.execute("SELECT id FROM chapters WHERE story_id = ?", (story_id,)).fetchone()["id"]
        para_id = conn.execute("SELECT id FROM paragraphs WHERE story_id = ?", (story_id,)).fetchone()["id"]
        conn.execute(
            "INSERT INTO entities (id, story_id, kind, primary_name) VALUES ('char-minh', ?, 'character', 'Minh')",
            (story_id,),
        )
        conn.execute(
            "INSERT INTO locations (id, story_id, name, level, is_manual) VALUES ('loc-a', ?, 'Bến tàu', 1, 0)",
            (story_id,),
        )
        conn.execute(
            "INSERT INTO locations (id, story_id, name, level, is_manual) VALUES ('loc-b', ?, 'Quán trà', 1, 1)",
            (story_id,),
        )
        conn.execute(
            "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
            "VALUES ('ev-auto-1', ?, ?, ?, 'Minh đứng ở bến tàu cũ.', 'valid')",
            (story_id, chap_id, para_id),
        )
        conn.execute(
            "INSERT INTO character_locations "
            "(id, story_id, character_id, location_id, from_chapter, to_chapter, certainty, review_status, evidence_id, is_manual) "
            "VALUES ('cloc-auto-1', ?, 'char-minh', 'loc-a', 1, NULL, 'confirmed', 'approved', 'ev-auto-1', 0)",
            (story_id,),
        )
        conn.commit()

        set_character_placement(
            conn,
            story_id,
            TimelineCharacterPlacementRequest(character_id="char-minh", location_id="loc-b", chapter_number=1),
        )

        # Bản ghi tự động có bằng chứng vẫn phải còn nguyên trong DB
        auto_row = conn.execute(
            "SELECT id, evidence_id, is_manual FROM character_locations WHERE id = 'cloc-auto-1' AND story_id = ?",
            (story_id,),
        ).fetchone()
        assert auto_row is not None
        assert auto_row["evidence_id"] == "ev-auto-1"
        assert int(auto_row["is_manual"]) == 0

        # Và bản ghi thủ công mới vẫn được tạo tại loc-b
        manual_row = conn.execute(
            "SELECT location_id, is_manual FROM character_locations "
            "WHERE story_id = ? AND character_id = 'char-minh' AND location_id = 'loc-b' AND is_manual = 1",
            (story_id,),
        ).fetchone()
        assert manual_row is not None
