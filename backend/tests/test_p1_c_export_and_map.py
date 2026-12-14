from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "p1_c.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file, auth_required=False)
    return TestClient(app)


def test_p1_c_export_md_docx_snapshots_diff_rollback_and_map_trails(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.post("/api/stories/demo-seed").status_code == 200
    story_id = "mau-giang-ho"

    # #83: Xuất Markdown và Word (.docx)
    md_res = client.get(f"/api/stories/{story_id}/export", params={"format": "md"})
    assert md_res.status_code == 200
    assert "# " in md_res.text

    docx_res = client.get(f"/api/stories/{story_id}/export", params={"format": "docx"})
    assert docx_res.status_code == 200
    assert docx_res.content[:2] == b"PK"  # tệp zip .docx hợp lệ

    # #83: Chụp phiên bản trước sửa lớn -> thêm chương -> xem diff -> quay lui
    snap = client.post(f"/api/stories/{story_id}/snapshots", json={"label": "Trước khi thêm chương 4"}).json()
    text_ch4 = "Chương 4: Chương mới\n\nNội dung thêm mới để kiểm tra diff."
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch4.txt", text_ch4.encode("utf-8"), "text/plain"))],
        ).status_code
        == 200
    )

    diff = client.get(f"/api/stories/{story_id}/snapshots/{snap['id']}/diff").json()
    assert 4 in diff["chapters_added"]

    rb = client.post(f"/api/stories/{story_id}/snapshots/{snap['id']}/rollback")
    assert rb.status_code == 200
    chaps_after = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    assert all(c["number"] != 4 for c in chaps_after)

    # #84: Vết di chuyển nhiều điểm trên bản đồ dòng thời gian
    tl = client.get(f"/api/stories/{story_id}/timeline").json()
    assert any("trail_location_ids" in c for c in tl["characters"])
