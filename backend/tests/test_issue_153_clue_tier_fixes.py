"""Kiểm thử Issue #153 bằng dữ liệu giả lập: tiêu đề, phân cấp, manh mối, địa điểm."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import create_app
from app.repositories import list_clues
from app.text_processing import chapter_subtitle, normalize_chapter_title


def _client_with_story(tmp_path: Path) -> tuple[TestClient, str]:
    db_file = tmp_path / "issue153.sqlite3"
    init_db(db_file)
    client = TestClient(create_app(db_path=db_file))
    created = client.post(
        "/api/stories", json={"title": "Truyện giả lập phân cấp", "author": "Tác giả mẫu"}
    )
    assert created.status_code == 200
    story_id = created.json()["id"]
    text = (
        "# Chương 1: Chương 1: Gặp gỡ\n\n"
        "Minh gặp Lan tại quán cà phê ven hồ.\n\n"
        "Lan có quê ở nơi xa thành phố và làm thêm buổi tối.\n\n"
        "Minh giữ bí mật lý do chiếc khóa được bán rẻ bất thường.\n\n"
        "# Chương 2: Thỏa thuận\n\n"
        "Minh hứa sẽ quay lại vào ngày mai.\n\n"
        "Lan muốn biết ý định thật của Minh.\n\n"
        "# Chương 12: Dấu vết\n\n"
        "Khi xắn tay áo, Minh lộ hình xăm cánh tay hình vòng tròn.\n\n"
        "# Chương 15: Dấu vết thứ hai\n\n"
        "Lan cũng có hình xăm cánh tay hình vòng tròn ở cùng vị trí.\n"
    )
    imported = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files=[("files", ("truyen-gia-lap.md", text.encode("utf-8"), "text/markdown"))],
    )
    assert imported.status_code == 200
    return client, story_id


def test_chapter_title_never_duplicates_prefix(tmp_path: Path) -> None:
    assert normalize_chapter_title(1, "Chương 1: Chương 1: Gặp gỡ") == "Chương 1: Gặp gỡ"
    assert chapter_subtitle(1, "Chương 1: Gặp gỡ") == "Gặp gỡ"

    client, story_id = _client_with_story(tmp_path)
    chapters = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    assert chapters[0]["title"] == "Chương 1: Gặp gỡ"
    detail = client.get(f"/api/stories/{story_id}/chapters/{chapters[0]['id']}").json()
    assert detail["title"] == "Chương 1: Gặp gỡ"
    tree = client.get(f"/api/stories/{story_id}/chapter-tree").json()
    tree_titles = [ch["title"] for group in tree["groups"] for ch in group["chapters"]]
    assert "Chương 1: Gặp gỡ" in tree_titles
    assert all("Chương 1: Chương 1" not in title for title in tree_titles)


def test_only_marked_facts_become_clues_and_counts_match(tmp_path: Path) -> None:
    client, story_id = _client_with_story(tmp_path)
    payload = {
        "facts": [
            {
                "subject": "Lan",
                "relation": "có quê",
                "object": "nơi xa thành phố",
                "importance_level": "normal",
                "world_truth": "Lan có quê ở nơi xa thành phố",
                "character_knowledge_note": "Chưa biết",
                "reader_seen_chapter": 1,
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 2,
                    "quote_text": "Lan có quê ở nơi xa thành phố và làm thêm buổi tối.",
                },
            },
            {
                "subject": "Minh",
                "relation": "hứa",
                "object": "quay lại vào ngày mai",
                "importance_level": "normal",
                "world_truth": "Lời hứa quay lại của Minh",
                "evidence": {
                    "chapter_number": 2,
                    "paragraph_position": 1,
                    "quote_text": "Minh hứa sẽ quay lại vào ngày mai.",
                },
            },
            {
                "subject": "Minh",
                "relation": "giữ bí mật",
                "object": "lý do chiếc khóa được bán rẻ bất thường",
                "importance_level": "important",
                "is_clue": True,
                "clue_content": "Vì sao chiếc khóa được bán rẻ bất thường?",
                "world_truth": "Bí mật lý do chiếc khóa được bán rẻ",
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": 3,
                    "quote_text": "Minh giữ bí mật lý do chiếc khóa được bán rẻ bất thường.",
                },
            },
        ]
    }
    imported = client.post(f"/api/stories/{story_id}/facts/import", json=payload)
    assert imported.status_code == 200
    assert imported.json()["accepted_count"] == 3
    facts = imported.json()["accepted"]
    assert facts[0]["importance_level"] == "normal"
    assert facts[0]["fact_tier"] == "detail"
    assert facts[2]["importance_level"] == "important"
    assert facts[2]["is_clue"] is True

    overview = client.get(f"/api/stories/{story_id}/overview").json()
    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    pending = [clue for clue in clues if clue["status"] == "pending"]
    assert overview["pending_clue_count"] == len(pending) == 1
    assert pending[0]["content"] == "Vì sao chiếc khóa được bán rẻ bất thường?"
    assert pending[0]["source_fact_id"] == facts[2]["id"]
    assert pending[0]["is_explicit"] is True

    # Nạp lại cùng dữ kiện thường nhưng đánh dấu manh mối: không trùng dữ kiện,
    # chỉ cập nhật phân cấp để dữ liệu đã nạp không phải xóa nạp lại.
    remark = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    **payload["facts"][0],
                    "importance_level": "important",
                    "is_clue": True,
                    "clue_content": "Quê xa của Lan có liên quan gì tới câu chuyện?",
                }
            ]
        },
    )
    assert remark.status_code == 200
    assert remark.json()["accepted_count"] == 0
    assert remark.json()["skipped_count"] == 1
    assert client.get(f"/api/stories/{story_id}/overview").json()["pending_clue_count"] == 2

    # Bỏ đánh dấu qua API phân cấp thì manh mối treo sinh từ dữ kiện biến mất.
    unmarked = client.put(
        f"/api/stories/{story_id}/facts/{facts[0]['id']}/classification",
        json={"is_clue": False, "importance_level": "normal"},
    )
    assert unmarked.status_code == 200
    assert unmarked.json()["is_clue"] is False
    assert client.get(f"/api/stories/{story_id}/overview").json()["pending_clue_count"] == 1


def test_watching_fact_promotes_and_links_when_later_hint_arrives(tmp_path: Path) -> None:
    client, story_id = _client_with_story(tmp_path)
    first = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Minh",
                    "relation": "có hình xăm",
                    "object": "vòng tròn ở cánh tay",
                    "importance_level": "normal",
                    "watch_status": "watching",
                    "evidence": {
                        "chapter_number": 12,
                        "paragraph_position": 1,
                        "quote_text": "Khi xắn tay áo, Minh lộ hình xăm cánh tay hình vòng tròn.",
                    },
                }
            ]
        },
    )
    assert first.status_code == 200
    tattoo_fact = first.json()["accepted"][0]
    assert tattoo_fact["importance_level"] == "normal"
    assert tattoo_fact["fact_tier"] == "detail"
    assert tattoo_fact["watch_status"] == "watching"
    assert client.get(f"/api/stories/{story_id}/overview").json()["pending_clue_count"] == 0

    second = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Lan",
                    "relation": "có hình xăm",
                    "object": "vòng tròn ở cánh tay",
                    "importance_level": "normal",
                    "is_clue": True,
                    "clue_content": "Hai hình xăm vòng tròn ở cánh tay có liên hệ gì?",
                    "linked_fact_ids": [tattoo_fact["id"]],
                    "link_reason": "Cùng hình xăm ở cùng vị trí cánh tay",
                    "evidence": {
                        "chapter_number": 15,
                        "paragraph_position": 1,
                        "quote_text": "Lan cũng có hình xăm cánh tay hình vòng tròn ở cùng vị trí.",
                    },
                }
            ]
        },
    )
    assert second.status_code == 200
    second_fact = second.json()["accepted"][0]
    assert second_fact["importance_level"] == "important"
    assert second_fact["watch_status"] == "promoted"
    assert second_fact["linked_fact_ids"] == [tattoo_fact["id"]]

    characters = client.get(f"/api/stories/{story_id}/characters").json()["characters"]
    minh = next(c for c in characters if c["primary_name"] == "Minh")
    detail = client.get(
        f"/api/stories/{story_id}/characters/{minh['id']}",
        params={"include_detail": "true"},
    ).json()
    promoted = next(f for f in detail["facts"] if f["id"] == tattoo_fact["id"])
    assert promoted["importance_level"] == "important"
    assert promoted["fact_tier"] == "core"
    assert promoted["watch_status"] == "promoted"
    assert promoted["linked_fact_ids"] == [second_fact["id"]]

    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    assert [c["content"] for c in clues if c["status"] == "pending"] == [
        "Hai hình xăm vòng tròn ở cánh tay có liên hệ gì?"
    ]


def test_timeline_rejects_time_and_sentence_locations(tmp_path: Path) -> None:
    client, story_id = _client_with_story(tmp_path)
    assert client.post(
        f"/api/stories/{story_id}/characters", json={"primary_name": "Minh", "aliases": []}
    ).status_code == 200
    assert client.post(
        f"/api/stories/{story_id}/characters", json={"primary_name": "Lan", "aliases": []}
    ).status_code == 200
    imported = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Minh",
                    "relation": "ở",
                    "object": "Ngày 5",
                    "location_name": "Ngày 5",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Minh hứa sẽ quay lại vào ngày mai.",
                    },
                },
                {
                    "subject": "Lan",
                    "relation": "ở",
                    "object": "Tiền, mệt mỏi và muốn biết ý định của anh",
                    "location_name": "Tiền, mệt mỏi và muốn biết ý định của anh",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 2,
                        "quote_text": "Lan muốn biết ý định thật của Minh.",
                    },
                },
                {
                    "subject": "Minh",
                    "relation": "gặp",
                    "object": "Lan",
                    "location_name": "Quán cà phê",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Minh gặp Lan tại quán cà phê ven hồ.",
                    },
                },
            ]
        },
    )
    assert imported.status_code == 200

    timeline = client.get(f"/api/stories/{story_id}/timeline?chapter=2").json()
    location_names = {loc["name"] for loc in timeline["locations"]}
    assert "Quán cà phê" in location_names
    assert "Ngày 5" not in location_names
    assert "Tiền, mệt mỏi và muốn biết ý định của anh" not in location_names


def test_migration_cleans_legacy_auto_clues_and_locations_without_losing_facts(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "legacy.sqlite3"
    init_db(db_file)
    conn = get_connection(db_file)
    try:
        with conn:
            conn.execute(
                "INSERT INTO stories (id, title, author) VALUES ('legacy', 'Truyện giả lập cũ', '')"
            )
            conn.execute(
                """
                INSERT INTO chapters (id, story_id, number, title, raw_text, status)
                VALUES ('legacy-c1', 'legacy', 1, 'Chương 1: Chương 1: Mở đầu', 'Nội dung mẫu.', 'done')
                """
            )
            conn.execute(
                """
                INSERT INTO paragraphs (id, story_id, chapter_id, position, content, content_hash)
                VALUES ('legacy-p1', 'legacy', 'legacy-c1', 1, 'Nhân vật mẫu có quê ở nơi xa.', 'hash')
                """
            )
            conn.execute(
                """
                INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text)
                VALUES ('legacy-ev1', 'legacy', 'legacy-c1', 'legacy-p1', 'Nhân vật mẫu có quê ở nơi xa.')
                """
            )
            conn.execute(
                """
                INSERT INTO facts (
                    id, story_id, subject_name, predicate, object_name, start_chapter,
                    fact_tier, world_truth, evidence_id
                ) VALUES (
                    'legacy-f1', 'legacy', 'Nhân vật mẫu', 'có quê', 'nơi xa', 1,
                    'detail', 'Nhân vật mẫu có quê ở nơi xa', 'legacy-ev1'
                )
                """
            )
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id, paragraph_id,
                    paragraph_position, quote_text, thread_id
                ) VALUES (
                    'legacy-auto-clue', 'legacy', 'Nhân vật mẫu có quê ở nơi xa', 1, 'pending',
                    'legacy-c1', 'legacy-p1', 1, '', ''
                )
                """
            )
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id, paragraph_id,
                    paragraph_position, quote_text, thread_id
                ) VALUES (
                    'legacy-manual-clue', 'legacy', 'Câu hỏi tác giả tự ghi', 1, 'pending',
                    'legacy-c1', 'legacy-p1', 1, 'Nhân vật mẫu có quê ở nơi xa.', ''
                )
                """
            )
            # Manh mối tự sinh cũ đã được bổ sung câu gốc và tuyến truyện.
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id, paragraph_id,
                    paragraph_position, quote_text, thread_id
                ) VALUES (
                    'legacy-auto-quote-thread', 'legacy',
                    'Nhân vật mẫu có quê ở nơi xa.', 1, 'pending',
                    'legacy-c1', 'legacy-p1', 1,
                    'Nhân vật mẫu có quê ở nơi xa.', 'legacy-thread'
                )
                """
            )
            # Bản sao cũ của một dữ kiện được đánh dấu manh mối: bản treo không
            # nguồn bị xóa, bước đồng bộ tạo lại bản có source_fact_id.
            conn.execute(
                """
                INSERT INTO facts (
                    id, story_id, subject_name, predicate, object_name, start_chapter,
                    fact_tier, world_truth, evidence_id, is_clue, clue_content
                ) VALUES (
                    'legacy-f2', 'legacy', 'Nhân vật mẫu', 'giữ bí mật', 'quê xa', 1,
                    'core', 'Bí mật về quê xa của nhân vật mẫu', 'legacy-ev1', 1,
                    'Vì sao nhân vật mẫu giấu quê xa?'
                )
                """
            )
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id, paragraph_id,
                    paragraph_position, quote_text, thread_id
                ) VALUES (
                    'legacy-auto-explicit-copy', 'legacy',
                    'Vì sao nhân vật mẫu giấu quê xa?', 1, 'pending',
                    'legacy-c1', 'legacy-p1', 1,
                    'Nhân vật mẫu có quê ở nơi xa.', 'legacy-thread'
                )
                """
            )
            # Manh mối đã trả là lịch sử tác giả xác nhận, dù nội dung khớp dữ kiện.
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, resolved_chapter, status,
                    chapter_id, paragraph_id, paragraph_position, quote_text, thread_id
                ) VALUES (
                    'legacy-resolved-auto', 'legacy',
                    'Nhân vật mẫu có quê ở nơi xa', 1, 1, 'resolved',
                    'legacy-c1', 'legacy-p1', 1,
                    'Nhân vật mẫu có quê ở nơi xa.', 'legacy-thread'
                )
                """
            )
            conn.execute(
                """
                INSERT INTO locations (id, story_id, name, is_manual, source_key)
                VALUES ('legacy-loc-time', 'legacy', 'Ngày 5', 0, 'ngày 5')
                """
            )
            conn.execute(
                """
                INSERT INTO locations (id, story_id, name, is_manual, source_key)
                VALUES (
                    'legacy-loc-sentence', 'legacy',
                    'Tiền, mệt mỏi và muốn biết ý định của anh', 0, 'cau-du-kien'
                )
                """
            )
            conn.execute(
                """
                INSERT INTO locations (id, story_id, name, is_manual, source_key)
                VALUES ('legacy-loc-manual', 'legacy', 'Ngày 5', 1, 'ngay-5-thu-cong')
                """
            )
    finally:
        conn.close()

    init_db(db_file)
    conn = get_connection(db_file)
    try:
        assert conn.execute(
            "SELECT title FROM chapters WHERE id = 'legacy-c1'"
        ).fetchone()["title"] == "Chương 1: Mở đầu"
        assert conn.execute("SELECT COUNT(*) AS cnt FROM facts").fetchone()["cnt"] == 2
        clue_ids = {
            row["id"] for row in conn.execute("SELECT id FROM clues").fetchall()
        }
        assert clue_ids == {"legacy-manual-clue", "legacy-resolved-auto"}
        location_ids = {
            row["id"] for row in conn.execute("SELECT id FROM locations").fetchall()
        }
        assert location_ids == {"legacy-loc-manual"}
        fact = conn.execute(
            "SELECT importance_level, is_clue, watch_status FROM facts WHERE id = 'legacy-f1'"
        ).fetchone()
        assert fact["importance_level"] == "normal"
        assert fact["is_clue"] == 0
        assert fact["watch_status"] == "none"
        clues = list_clues(conn, "legacy")
        pending = [clue for clue in clues if clue.status == "pending"]
        assert {clue.content for clue in pending} == {
            "Câu hỏi tác giả tự ghi",
            "Vì sao nhân vật mẫu giấu quê xa?",
        }
        explicit = next(
            clue for clue in pending if clue.content == "Vì sao nhân vật mẫu giấu quê xa?"
        )
        assert explicit.source_fact_id == "legacy-f2"
        assert any(clue.id == "legacy-resolved-auto" for clue in clues)
    finally:
        conn.close()


def test_readme_is_for_authors_not_agents() -> None:
    readme = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
    assert "## Nhập truyện" in readme
    assert "## Dữ kiện thường, dữ kiện quan trọng và manh mối" in readme
    assert "không đưa nguyên văn truyện" in readme
    assert "[setup.md](setup.md)" in readme
    assert "[AGENTS.md](AGENTS.md)" in readme
    assert "Graphify" not in readme
    assert "Harness Score" not in readme
    assert "resume-pr" not in readme
