from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "p2b.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_agent_gateway_enforces_scopes_story_isolation_and_audit_logs(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    ro = client.post(
        "/api/stories/mau-giang-ho/agent-tokens",
        json={"agent_name": "ReaderBot", "can_read": True, "can_write": False},
    ).json()
    ro_token = ro["raw_token"]

    # Read allowed on scoped story
    snap = client.get(
        "/api/gateway/stories/mau-giang-ho/snapshot",
        headers={"X-Agent-Token": ro_token},
    )
    assert snap.status_code == 200
    assert snap.json()["story"]["id"] == "mau-giang-ho"

    # Write denied for read-only token
    denied_write = client.post(
        "/api/gateway/stories/mau-giang-ho/notes",
        headers={"X-Agent-Token": ro_token},
        json={"title": "Thử ghi", "note_text": "Không được phép", "planted_chapter": 1},
    )
    assert denied_write.status_code == 403

    # Cross-story read denied
    cross_story = client.get(
        "/api/gateway/stories/co-tich-dem/snapshot",
        headers={"X-Agent-Token": ro_token},
    )
    assert cross_story.status_code == 403

    # Read+write token succeeds
    rw = client.post(
        "/api/stories/mau-giang-ho/agent-tokens",
        json={"agent_name": "WriterBot", "can_read": True, "can_write": True},
    ).json()
    rw_token = rw["raw_token"]

    written = client.post(
        "/api/gateway/stories/mau-giang-ho/notes",
        headers={"X-Agent-Token": rw_token},
        json={"title": "Gợi ý chi tiết", "note_text": "Kiểm tra thanh kiếm ở chương 2", "planted_chapter": 2},
    )
    assert written.status_code == 200

    # Revoke blocks further access
    assert client.post(f"/api/stories/mau-giang-ho/agent-tokens/{rw['id']}/revoke").status_code == 200
    after_revoke = client.get(
        "/api/gateway/stories/mau-giang-ho/snapshot",
        headers={"X-Agent-Token": rw_token},
    )
    assert after_revoke.status_code == 403

    logs = client.get("/api/stories/mau-giang-ho/agent-logs").json()["items"]
    statuses = {entry["status"] for entry in logs}
    assert "allowed" in statuses
    assert "denied" in statuses


def test_writing_goals_streak_and_lightweight_stats(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    updated = client.put(
        "/api/stories/mau-giang-ho/writing-goals",
        json={"daily_word_target": 500, "arc_word_target": 5000},
    )
    assert updated.status_code == 200
    assert updated.json()["daily_word_target"] == 500

    today = date.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    today_iso = today.isoformat()

    client.post(
        "/api/stories/mau-giang-ho/writing-goals/logs",
        json={"words_written": 300, "log_date": yesterday, "note": "Khởi động"},
    )
    res = client.post(
        "/api/stories/mau-giang-ho/writing-goals/logs",
        json={"words_written": 400, "log_date": today_iso, "note": "Viết chương mới"},
    ).json()

    assert res["today_words"] == 400
    assert res["daily_progress_pct"] == 80
    assert res["current_streak"] == 2
    assert res["total_story_words"] > 0


def test_muse_gateway_reads_chapters_writes_verified_data_and_protects_author_edits(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    # 1. Token phạm vi hẹp: chỉ đọc chương và ghi dữ kiện (chưa cấp quyền ghi manh mối/hồ sơ)
    narrow_tok = client.post(
        "/api/stories/mau-giang-ho/agent-tokens",
        json={
            "agent_name": "MuseReader",
            "can_read": True,
            "can_write": True,
            "allowed_ops": ["read_chapters", "write_facts"],
        },
    ).json()["raw_token"]

    chaps_res = client.get(
        "/api/gateway/stories/mau-giang-ho/chapters",
        headers={"X-Agent-Token": narrow_tok},
    )
    assert chaps_res.status_code == 200
    chapters = chaps_res.json()["chapters"]
    assert len(chapters) >= 1
    first_cid = chapters[0]["id"]

    chap_detail = client.get(
        f"/api/gateway/stories/mau-giang-ho/chapters/{first_cid}",
        headers={"X-Agent-Token": narrow_tok},
    )
    assert chap_detail.status_code == 200
    paras = chap_detail.json()["paragraphs"]
    assert len(paras) >= 1
    first_para = paras[0]

    # Token không đọc được chương thuộc truyện khác (404 khi chapter_id của truyện B dùng trên truyện A)
    all_stories = client.get("/api/stories").json()["stories"]
    other_story_id = next(s["id"] for s in all_stories if s["id"] != "mau-giang-ho")
    other_chaps = client.get(f"/api/stories/{other_story_id}/chapters").json()["chapters"]
    assert (
        client.get(
            f"/api/gateway/stories/mau-giang-ho/chapters/{other_chaps[0]['id']}",
            headers={"X-Agent-Token": narrow_tok},
        ).status_code
        == 404
    )

    # Ghi dữ kiện qua cổng: kiểm chứng câu gốc + chống trùng
    fact_payload = {
        "facts": [
            {
                "subject": "Lâm Phong",
                "relation": "xuất hiện tại",
                "object": "quán trà",
                "start_chapter": 1,
                "scene_context": "main",
                "certainty": "confirmed",
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": first_para["position"],
                    "quote_text": first_para["content"][:20],
                },
            },
            {
                "subject": "Lâm Phong",
                "relation": "bịa",
                "object": "câu sai",
                "start_chapter": 1,
                "evidence": {
                    "chapter_number": 1,
                    "paragraph_position": first_para["position"],
                    "quote_text": "Câu không hề tồn tại trong đoạn này.",
                },
            },
        ]
    }
    write_facts = client.post(
        "/api/gateway/stories/mau-giang-ho/facts",
        headers={"X-Agent-Token": narrow_tok},
        json=fact_payload,
    )
    assert write_facts.status_code == 200
    assert write_facts.json()["accepted_count"] == 1
    assert write_facts.json()["rejected_count"] == 1

    # Token hẹp chưa có write_clues -> bị chặn 403
    denied_clue = client.post(
        "/api/gateway/stories/mau-giang-ho/clues",
        headers={"X-Agent-Token": narrow_tok},
        json={
            "chapter_id": first_cid,
            "paragraph_id": first_para["id"],
            "content": "Manh mối thử",
            "quote_text": first_para["content"][:20],
        },
    )
    assert denied_clue.status_code == 403

    # 2. Token đầy đủ quyền ghi manh mối + hồ sơ, kiểm tra chống trùng và không ghi đè sửa tay của tác giả
    full_tok = client.post(
        "/api/stories/mau-giang-ho/agent-tokens",
        json={
            "agent_name": "MuseFull",
            "can_read": True,
            "can_write": True,
            "allowed_ops": ["read_chapters", "write_facts", "write_clues", "write_profiles"],
        },
    ).json()["raw_token"]

    clue1 = client.post(
        "/api/gateway/stories/mau-giang-ho/clues",
        headers={"X-Agent-Token": full_tok},
        json={
            "chapter_id": first_cid,
            "paragraph_id": first_para["id"],
            "content": "Mảnh ngọc bí mật",
            "quote_text": first_para["content"][:20],
        },
    )
    assert clue1.status_code == 200
    assert clue1.json()["duplicate"] is False

    clue_dup = client.post(
        "/api/gateway/stories/mau-giang-ho/clues",
        headers={"X-Agent-Token": full_tok},
        json={
            "chapter_id": first_cid,
            "paragraph_id": first_para["id"],
            "content": "Mảnh ngọc bí mật",
            "quote_text": first_para["content"][:20],
        },
    )
    assert clue_dup.status_code == 200
    assert clue_dup.json()["duplicate"] is True

    # Tác giả sửa tay nhãn quan hệ -> Muse không được phép ghi đè
    assert (
        client.put(
            "/api/stories/mau-giang-ho/network/edge-override",
            json={
                "source_name": "Lâm Phong",
                "target_name": "Tô Mộc",
                "short_label": "tri kỷ",
                "is_directed": False,
                "direction_source": None,
                "direction_target": None,
            },
        ).status_code
        == 200
    )
    agent_override = client.put(
        "/api/gateway/stories/mau-giang-ho/network/edge-override",
        headers={"X-Agent-Token": full_tok},
        json={
            "source_name": "Lâm Phong",
            "target_name": "Tô Mộc",
            "short_label": "kẻ thù",
            "is_directed": True,
            "direction_source": "Lâm Phong",
            "direction_target": "Tô Mộc",
        },
    )
    assert agent_override.status_code == 200
    assert agent_override.json()["saved"] is False
    assert agent_override.json()["author_locked"] is True
