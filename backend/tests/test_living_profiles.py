from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "living_profiles.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_character_snapshots_versioned_summaries_and_author_lock(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    chaps = client.get("/api/stories/mau-giang-ho/chapters").json()["chapters"]
    chap1_id = chaps[0]["id"]
    chap1 = client.get(f"/api/stories/mau-giang-ho/chapters/{chap1_id}").json()
    quote1 = chap1["paragraphs"][0]["content"]
    chap2 = client.get(f"/api/stories/mau-giang-ho/chapters/{chaps[1]['id']}").json()
    quote2 = chap2["paragraphs"][0]["content"]

    chars = client.get("/api/stories/mau-giang-ho/characters").json()["characters"]
    lam_id = next(c["id"] for c in chars if c["primary_name"] == "Lâm Phong")

    # 1. Tác giả lưu trạng thái chương 1 (có câu trích hợp lệ) -> được đánh dấu chốt tay
    snap1 = client.put(
        f"/api/stories/mau-giang-ho/characters/{lam_id}/snapshots/1",
        json={
            "location_name": "Quán trọ Thanh Phong",
            "activity_summary": "Trú mưa và nhặt mảnh ngọc",
            "relationship_status": "Mới gặp Tô Mộc",
            "secret_note": "Giữ mảnh ngọc vỡ",
            "quote_text": quote1[:24],
        },
    )
    assert snap1.status_code == 200
    assert snap1.json()["saved"] is True

    # Muse gửi cập nhật cho chương 2 (chưa chốt tay) -> thành công kèm quote chương 2
    tok = client.post(
        "/api/stories/mau-giang-ho/agent-tokens",
        json={"agent_name": "MuseSummarizer", "can_read": True, "can_write": True},
    ).json()["raw_token"]

    snap2_muse = client.put(
        f"/api/gateway/stories/mau-giang-ho/characters/{lam_id}/snapshots/2",
        headers={"X-Agent-Token": tok},
        json={
            "location_name": "Đỉnh Vân Sơn",
            "activity_summary": "Lên núi điều tra",
            "relationship_status": "Đồng minh",
            "quote_text": quote2[:24],
        },
    )
    assert snap2_muse.status_code == 200
    assert snap2_muse.json()["saved"] is True

    # Muse thử ghi đè trạng thái chương 1 đã được tác giả chốt tay -> bị chặn không ghi đè
    snap1_override = client.put(
        f"/api/gateway/stories/mau-giang-ho/characters/{lam_id}/snapshots/1",
        headers={"X-Agent-Token": tok},
        json={
            "location_name": "Nơi khác",
            "activity_summary": "Ghi đè sai",
            "quote_text": quote1[:24],
        },
    )
    assert snap1_override.status_code == 200
    assert snap1_override.json()["saved"] is False
    assert snap1_override.json()["author_locked"] is True

    # Tua ngược chương 1 không bị chương 2 ghi đè
    snaps_at_1 = client.get(
        f"/api/stories/mau-giang-ho/characters/{lam_id}/snapshots?at_chapter=1"
    ).json()["items"]
    assert len(snaps_at_1) == 1
    assert snaps_at_1[0]["location_name"] == "Quán trọ Thanh Phong"

    # 2. Tóm tắt chương/toàn truyện có phiên bản: Muse gửi phải có bằng chứng hợp lệ
    bad_muse_sum = client.post(
        "/api/gateway/stories/mau-giang-ho/summaries",
        headers={"X-Agent-Token": tok},
        json={
            "scope_kind": "chapter",
            "scope_id": chap1_id,
            "summary_text": "Tóm tắt không bằng chứng",
            "quote_texts": ["Câu bịa không có trong truyện"],
        },
    )
    assert bad_muse_sum.status_code == 400

    ok_muse_sum = client.post(
        "/api/gateway/stories/mau-giang-ho/summaries",
        headers={"X-Agent-Token": tok},
        json={
            "scope_kind": "chapter",
            "scope_id": chap1_id,
            "summary_text": "Lâm Phong trú mưa tại quán trọ và tìm thấy manh mối.",
            "key_points": ["Nhặt mảnh ngọc"],
            "quote_texts": [quote1[:24]],
        },
    )
    assert ok_muse_sum.status_code == 200
    assert ok_muse_sum.json()["summary"]["version"] == 1

    # Tác giả chỉnh lại thành v2 và khóa chốt tay -> Muse gửi v3 sẽ bị chặn ghi đè
    author_v2 = client.post(
        "/api/stories/mau-giang-ho/summaries",
        json={
            "scope_kind": "chapter",
            "scope_id": chap1_id,
            "summary_text": "Bản tóm tắt tác giả đã chốt tay.",
            "key_points": ["Chốt tay"],
            "lock_author": True,
        },
    )
    assert author_v2.status_code == 200
    assert author_v2.json()["summary"]["version"] == 2

    blocked_v3 = client.post(
        "/api/gateway/stories/mau-giang-ho/summaries",
        headers={"X-Agent-Token": tok},
        json={
            "scope_kind": "chapter",
            "scope_id": chap1_id,
            "summary_text": "Muse cố ghi đè",
            "quote_texts": [quote1[:24]],
        },
    )
    assert blocked_v3.status_code == 200
    assert blocked_v3.json()["saved"] is False
    assert blocked_v3.json()["author_locked"] is True

    versions = client.get(
        f"/api/stories/mau-giang-ho/summaries?scope_kind=chapter&scope_id={chap1_id}"
    ).json()["items"]
    assert [v["version"] for v in versions] == [2, 1]
