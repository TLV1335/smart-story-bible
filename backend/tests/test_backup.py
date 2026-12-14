from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.backup import create_backup, restore_backup_to_isolated_dir
from app.db import init_db
from app.main import create_app


def test_backup_export_json_and_isolated_restore(tmp_path: Path) -> None:
    db_file = tmp_path / "live" / "story_bible.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    client = TestClient(app)

    assert client.post("/api/stories/demo-seed").status_code == 200

    # Nạp dữ kiện mẫu cho cả hai truyện để kiểm tra cô lập khi xuất JSON
    assert (
        client.post(
            "/api/stories/mau-giang-ho/facts/import",
            json={
                "facts": [
                    {
                        "subject": "Lâm Phong",
                        "relation": "giữ",
                        "object": "mảnh ngọc",
                        "start_chapter": 1,
                        "certainty": "confirmed",
                        "evidence": {
                            "chapter_number": 1,
                            "paragraph_position": 1,
                            "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
                        },
                    }
                ],
                "only_first_5_chapters": False,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/stories/mau-pho-co/facts/import",
            json={
                "facts": [
                    {
                        "subject": "Minh Anh",
                        "relation": "nghe thấy",
                        "object": "tiếng chuông",
                        "start_chapter": 1,
                        "certainty": "confirmed",
                        "evidence": {
                            "chapter_number": 1,
                            "paragraph_position": 1,
                            "quote_text": "Đoạn mở đầu của Chương 1: Tiếng chuông đêm.",
                        },
                    }
                ],
                "only_first_5_chapters": False,
            },
        ).status_code
        == 200
    )

    # 1. Xuất JSON chỉ chứa dữ kiện & bằng chứng của truyện đang chọn
    export_res = client.get("/api/stories/mau-giang-ho/export-facts")
    assert export_res.status_code == 200
    exported = export_res.json()
    assert exported["story"]["id"] == "mau-giang-ho"
    assert exported["facts_count"] == 1
    assert exported["facts"][0]["subject"] == "Lâm Phong"
    assert exported["facts"][0]["evidence"]["chapter_number"] == 1
    assert exported["facts"][0]["evidence"]["paragraph_position"] == 1
    assert "Chương 1: Đêm mưa" in exported["facts"][0]["evidence"]["quote_text"]

    # 2. Tạo bản sao lưu vào thư mục backups riêng
    backup_root = tmp_path / "backups"
    backup_dir = create_backup(db_file, backup_root=backup_root)
    assert (backup_dir / "manifest.json").is_file()
    assert (backup_dir / "story_bible.sqlite3").is_file()

    # 3. Từ chối khôi phục đè lên kho đang sử dụng
    with pytest.raises(ValueError):
        restore_backup_to_isolated_dir(backup_dir, db_file.parent, active_db_path=db_file)

    # 4. Khôi phục sang một bản sao độc lập và đối chiếu chương gốc + dữ kiện
    restored_dir = tmp_path / "restored"
    restored_db = restore_backup_to_isolated_dir(
        backup_dir, restored_dir, active_db_path=db_file
    )
    assert restored_db.is_file()

    restored_client = TestClient(create_app(db_path=restored_db))
    restored_chap = restored_client.get("/api/stories/mau-giang-ho/chapters/m1-c1")
    assert restored_chap.status_code == 200
    assert "Đoạn mở đầu của Chương 1: Đêm mưa." in restored_chap.json()["paragraphs"][0]["content"]

    restored_export = restored_client.get("/api/stories/mau-giang-ho/export-facts").json()
    assert restored_export["facts"] == exported["facts"]
