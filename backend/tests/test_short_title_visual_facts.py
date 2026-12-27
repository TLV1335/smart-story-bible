"""Kiểm thử tên ngắn (short_title / ten_ngan) và fallback cho Bảng Dữ Kiện Trực Quan."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import _ensure_fact_columns, get_connection, init_db
from app.fact_jsonl import adapt_jsonl_to_fact_import, derive_short_title, parse_and_validate_jsonl
from app.main import create_app


def test_derive_short_title_explicit_and_fallback() -> None:
    assert derive_short_title("  Chìa khóa đồng bị mất  ", "Linh", "đánh rơi chìa khóa") == "Chìa khóa đồng bị mất"
    assert derive_short_title("", "Linh", "tìm thấy chìa khóa đồng") == "Linh — tìm thấy chìa khóa đồng"
    assert derive_short_title("", "Linh", "Linh mở cửa kho cũ") == "Linh mở cửa kho cũ"

    long_title = derive_short_title(
        "",
        "Linh",
        "phát hiện ra một chiếc hộp gỗ cổ giấu kín dưới sàn nhà kho phía đông",
    )
    assert len(long_title) <= 45
    assert long_title.endswith("…")


def test_jsonl_accepts_ten_ngan_and_short_title_and_rejects_non_string() -> None:
    base = {
        "chuong": 1,
        "client_key": "c1-key",
        "tang": "A",
        "thao_tac": "new",
        "chu_the": ["Linh"],
        "su_kien": "Linh giữ chiếc chìa khóa đồng cổ trong túi áo khoác cũ",
        "truoc": None,
        "sau": None,
        "nguon": "nguoi_ke",
        "nguoi_cung_cap": None,
        "xac_thuc": "confirmed",
        "quote": "Linh siết chặt chiếc chìa khóa đồng cổ.",
        "ly_do": "Vật chứng quan trọng",
        "do_tin": "cao",
        "lien_quan": [],
        "paragraph_position": 1,
    }
    line_with_ten_ngan = json.dumps({**base, "ten_ngan": "Chìa khóa đồng cổ của Linh"}, ensure_ascii=False)
    line_without = json.dumps({**base, "client_key": "c1-fallback", "quote": "Cánh cửa kho khóa chặt."}, ensure_ascii=False)
    adapted = adapt_jsonl_to_fact_import(f"{line_with_ten_ngan}\n{line_without}")
    assert adapted.ok
    assert adapted.request is not None
    assert adapted.request.facts[0].short_title == "Chìa khóa đồng cổ của Linh"
    assert adapted.request.facts[1].short_title == ""
    assert adapted.lost_fields == []

    bad = parse_and_validate_jsonl(json.dumps({**base, "ten_ngan": 123}, ensure_ascii=False))
    assert not bad.ok
    assert any(issue.field == "ten_ngan" for issue in bad.errors)


def test_import_jsonl_persists_short_title_and_returns_fallback(tmp_path: Path) -> None:
    db_path = tmp_path / "story.sqlite3"
    init_db(db_path)
    app = create_app(db_path=db_path)
    client = TestClient(app)

    story = client.post("/api/stories", json={"title": "Truyện Thám Tử"}).json()
    story_id = story["id"]
    chapter_text = (
        "Chương 1: Khởi đầu\n\n"
        "Linh siết chặt chiếc chìa khóa đồng cổ trong túi áo.\n\n"
        "Cánh cửa kho cũ phía cuối hành lang mang dấu trăng khuyết mờ nhạt."
    )
    res_imp = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files=[("files", ("truyen.md", chapter_text.encode("utf-8"), "text/markdown"))],
    )
    assert res_imp.status_code == 200

    items = [
        {
            "chuong": 1,
            "client_key": "c1-chia-khoa",
            "tang": "A",
            "thao_tac": "new",
            "chu_the": ["Linh"],
            "su_kien": "Linh giữ chiếc chìa khóa đồng cổ trong túi áo",
            "ten_ngan": "Chìa khóa đồng của Linh",
            "truoc": None,
            "sau": None,
            "nguon": "nguoi_ke",
            "nguoi_cung_cap": None,
            "xac_thuc": "confirmed",
            "quote": "Linh siết chặt chiếc chìa khóa đồng cổ trong túi áo.",
            "ly_do": "Vật chứng mở đầu",
            "do_tin": "cao",
            "lien_quan": [],
        },
        {
            "chuong": 1,
            "client_key": "c1-dau-trang",
            "tang": "C",
            "thao_tac": "new",
            "chu_the": ["Kho cũ"],
            "su_kien": "Cánh cửa kho cũ phía cuối hành lang mang dấu trăng khuyết mờ nhạt",
            "truoc": None,
            "sau": None,
            "nguon": "nguoi_ke",
            "nguoi_cung_cap": None,
            "xac_thuc": "unknown",
            "quote": "Cánh cửa kho cũ phía cuối hành lang mang dấu trăng khuyết mờ nhạt.",
            "ly_do": "Dấu hiệu bí ẩn cần giải mã",
            "do_tin": "cao",
            "lien_quan": ["c1-chia-khoa"],
            "clue_content": "Ai đã khắc dấu trăng khuyết lên cửa kho cũ?",
        },
    ]
    jsonl_body = "\n".join(json.dumps(item, ensure_ascii=False) for item in items)
    res_jsonl = client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": jsonl_body, "dry_run": False},
    )
    assert res_jsonl.status_code == 200, res_jsonl.text

    queue_res = client.get(f"/api/stories/{story_id}/facts/review-queue", params={"status": "approved"})
    assert queue_res.status_code == 200
    facts = queue_res.json()["facts"]
    by_key = {f["client_key"]: f for f in facts}
    assert by_key["c1-chia-khoa"]["short_title"] == "Chìa khóa đồng của Linh"
    assert by_key["c1-dau-trang"]["short_title"]
    assert len(by_key["c1-dau-trang"]["short_title"]) <= 45


def test_db_migration_adds_short_title_column(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE facts (
            id TEXT PRIMARY KEY,
            story_id TEXT NOT NULL,
            subject_name TEXT NOT NULL,
            predicate TEXT NOT NULL
        )
        """
    )
    _ensure_fact_columns(conn)
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(facts)").fetchall()}
    assert "short_title" in cols
    conn.close()
