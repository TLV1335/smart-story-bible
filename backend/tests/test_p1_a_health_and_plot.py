from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "p1_a.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file, auth_required=False)
    return TestClient(app)


def test_p1_a_plot_grid_clue_due_health_summary_and_quick_notes(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/api/stories/demo-seed").status_code == 200
    story_id = "mau-giang-ho"

    chapters = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    ch1 = client.get(f"/api/stories/{story_id}/chapters/{chapters[0]['id']}").json()
    p1 = ch1["paragraphs"][0]

    # #76: Đặt hạn chương cho manh mối chưa giải -> quá hạn khi latest_chapter >= due_chapter
    clue = client.post(
        f"/api/stories/{story_id}/clues",
        json={
            "chapter_id": ch1["id"],
            "paragraph_id": p1["id"],
            "content": "Mảnh ngọc bí ẩn",
            "quote_text": p1["content"],
        },
    ).json()
    due_res = client.put(
        f"/api/stories/{story_id}/clues/{clue['id']}/due",
        json={"due_chapter": 2, "postpone_reason": ""},
    )
    assert due_res.status_code == 200
    assert due_res.json()["due_chapter"] == 2

    # #75: Tạo tuyến truyện & mốc ở chương 1 (truyện có 5 chương -> gap >= 3 -> tuyến nguội)
    th = client.post(f"/api/stories/{story_id}/threads", json={"name": "Tuyến điều tra", "color": "#1d4ed8"}).json()
    ent = client.post(
        f"/api/stories/{story_id}/threads/{th['id']}/entries",
        json={"chapter_number": 1, "summary": "Phát hiện dấu vết đầu tiên"},
    )
    assert ent.status_code == 200
    grid = client.get(f"/api/stories/{story_id}/plot-grid").json()
    assert len(grid["threads"]) == 1
    assert grid["threads"][0]["is_cold"] is True

    # #80: Bảng sức khỏe tổng hợp đủ manh mối quá hạn và tuyến nguội
    health = client.get(f"/api/stories/{story_id}/health-dashboard").json()
    assert any(c["id"] == clue["id"] for c in health["overdue_clues"])
    assert any(t["thread_id"] == th["id"] for t in health["cold_threads"])

    # Dời hạn manh mối sang chương 99 kèm lý do -> không còn quá hạn
    postpone = client.put(
        f"/api/stories/{story_id}/clues/{clue['id']}/due",
        json={"due_chapter": 99, "postpone_reason": "Chờ sang quyển sau"},
    )
    assert postpone.status_code == 200
    assert postpone.json()["postpone_reason"] == "Chờ sang quyển sau"
    health2 = client.get(f"/api/stories/{story_id}/health-dashboard").json()
    assert not any(c["id"] == clue["id"] for c in health2["overdue_clues"])

    # #82: Thẻ tóm tắt chương & ghi chú nhanh
    card = client.get(f"/api/stories/{story_id}/chapters/{ch1['id']}/summary-card")
    assert card.status_code == 200
    assert card.json()["chapter_number"] == 1

    qn = client.post(
        f"/api/stories/{story_id}/quick-notes",
        json={"content": "Nhớ kiểm tra tên tửu quán", "chapter_id": ch1["id"], "paragraph_id": p1["id"]},
    )
    assert qn.status_code == 200
    note_id = qn.json()["id"]
    notes = client.get(f"/api/stories/{story_id}/quick-notes").json()
    assert len(notes) == 1
    assert client.delete(f"/api/stories/{story_id}/quick-notes/{note_id}").status_code == 200
