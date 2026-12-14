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
