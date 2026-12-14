"""Kiểm thử nhập truyện, tách chương, bảo toàn UUID và tái neo bằng chứng (Thẻ #2)."""

from __future__ import annotations

import io
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import create_app


@pytest.fixture()
def client_with_story(tmp_path: Path):
    db_path = tmp_path / "test_import.sqlite3"
    app = create_app(db_path=db_path)
    with TestClient(app) as test_client:
        conn = get_connection(db_path)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO stories (id, title, author) VALUES (?, ?, ?)",
                    ("truyen-mau", "Truyện mẫu kiểm thử", "Waku"),
                )
        finally:
            conn.close()
        yield test_client, db_path


def _build_100_chapter_text() -> str:
    parts = []
    for i in range(1, 101):
        if i == 50:
            # Chương cố tình quá ngắn để kiểm tra cảnh báo nghi tách sai
            parts.append(f"Chương {i}: Ngắn\n\nChỉ một câu.")
        else:
            parts.append(
                f"Chương {i}: Tiêu đề chương {i}\n\n"
                f"Đoạn mở đầu của chương {i}. Nhân vật bước vào sân.\n\n"
                f"Đoạn thứ hai của chương {i} có đủ nội dung để kiểm tra tách đoạn."
            )
    return "\n\n".join(parts)


def test_preview_splits_100_chapters_and_flags_suspects(client_with_story):
    test_client, _ = client_with_story
    sample_text = _build_100_chapter_text()

    resp = test_client.post(
        "/api/stories/truyen-mau/chapters/preview",
        files=[("files", ("truyen_100.txt", sample_text.encode("utf-8"), "text/plain"))],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_chapters"] == 100
    assert len(data["chapters"]) == 100
    assert any(item["number"] == 50 for item in data["suspects"])


def test_import_supports_txt_md_docx_and_multiple_files(client_with_story):
    test_client, _ = client_with_story

    md_bytes = "# Chương 1: Khởi đầu\n\nĐoạn một trong file Markdown.\n\nĐoạn hai kết thúc chương.".encode("utf-8")

    doc = docx.Document()
    doc.add_paragraph("Chương 2: Gặp gỡ")
    doc.add_paragraph("Lâm Phong bước vào quán trà ven đường.")
    doc.add_paragraph("Trên bàn có một mảnh ngọc vỡ.")
    docx_buf = io.BytesIO()
    doc.save(docx_buf)
    docx_buf.seek(0)

    resp = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[
            ("files", ("chuong_1.md", md_bytes, "text/markdown")),
            (
                "files",
                (
                    "chuong_2.docx",
                    docx_buf.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ),
        ],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["imported_chapters"] == 2
    assert data["processed_chapters"] == 2

    ov = test_client.get("/api/stories/truyen-mau/overview").json()
    assert ov["chapter_count"] == 2


def test_reimport_same_content_no_duplicates_and_keeps_uuids(client_with_story):
    test_client, db_path = client_with_story
    text = (
        "Chương 1: Đêm mưa\n\n"
        "Đoạn một giữ nguyên nội dung.\n\n"
        "Đoạn hai cũng giữ nguyên nội dung."
    )

    r1 = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[("files", ("ch1.txt", text.encode("utf-8"), "text/plain"))],
    )
    assert r1.status_code == 200

    conn = get_connection(db_path)
    try:
        uuids_before = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM paragraphs WHERE story_id = ? ORDER BY position",
                ("truyen-mau",),
            ).fetchall()
        ]
    finally:
        conn.close()
    assert len(uuids_before) == 2

    r2 = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[("files", ("ch1.txt", text.encode("utf-8"), "text/plain"))],
    )
    assert r2.status_code == 200

    conn = get_connection(db_path)
    try:
        chapter_count = conn.execute(
            "SELECT COUNT(*) FROM chapters WHERE story_id = ?", ("truyen-mau",)
        ).fetchone()[0]
        uuids_after = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM paragraphs WHERE story_id = ? ORDER BY position",
                ("truyen-mau",),
            ).fetchall()
        ]
    finally:
        conn.close()

    assert chapter_count == 1
    assert uuids_after == uuids_before


def test_reimport_modified_chapter_reanchors_or_flags_evidence(client_with_story):
    test_client, db_path = client_with_story
    v1_text = (
        "Chương 1: Quán trọ\n\n"
        "Mưa rơi suốt đêm trên mái ngói.\n\n"
        "Lâm Phong đặt thanh kiếm gỗ lên bàn.\n\n"
        "Người lạ mặt biến mất sau cánh cửa."
    )
    r1 = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[("files", ("ch1.txt", v1_text.encode("utf-8"), "text/plain"))],
    )
    assert r1.status_code == 200

    conn = get_connection(db_path)
    try:
        chap = conn.execute(
            "SELECT id FROM chapters WHERE story_id = ? AND number = 1", ("truyen-mau",)
        ).fetchone()
        paras = conn.execute(
            "SELECT id, position FROM paragraphs WHERE chapter_id = ? ORDER BY position",
            (chap["id"],),
        ).fetchall()
        p1_id, p2_id, p3_id = paras[0]["id"], paras[1]["id"], paras[2]["id"]

        with conn:
            # Bằng chứng A: ở đoạn 1 (giữ nguyên)
            conn.execute(
                "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("ev-a", "truyen-mau", chap["id"], p1_id, "Mưa rơi suốt đêm trên mái ngói.", "valid"),
            )
            # Bằng chứng B: ở đoạn 2 (đoạn 2 bị dời/sửa nhưng câu gốc vẫn còn trong đoạn mới)
            conn.execute(
                "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("ev-b", "truyen-mau", chap["id"], p2_id, "Lâm Phong đặt thanh kiếm gỗ lên bàn.", "valid"),
            )
            # Bằng chứng C: ở đoạn 3 (đoạn 3 bị sửa mất câu gốc)
            conn.execute(
                "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text, status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("ev-c", "truyen-mau", chap["id"], p3_id, "Người lạ mặt biến mất sau cánh cửa.", "valid"),
            )
    finally:
        conn.close()

    # Sửa chương 1: đoạn 1 giữ nguyên; chèn đoạn mới ở giữa; đoạn 2 thêm câu đầu (đổi hash) nhưng giữ câu gốc;
    # đoạn 3 đổi hẳn nội dung làm mất câu gốc của ev-c.
    v2_text = (
        "Chương 1: Quán trọ\n\n"
        "Mưa rơi suốt đêm trên mái ngói.\n\n"
        "Đoạn mới chèn vào giữa chương.\n\n"
        "Ngọn đèn dầu chập chờn. Lâm Phong đặt thanh kiếm gỗ lên bàn.\n\n"
        "Bên ngoài chỉ còn tiếng gió."
    )
    r2 = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[("files", ("ch1.txt", v2_text.encode("utf-8"), "text/plain"))],
    )
    assert r2.status_code == 200
    assert r2.json()["needs_review_count"] == 1

    conn = get_connection(db_path)
    try:
        new_paras = conn.execute(
            "SELECT id, position, content FROM paragraphs WHERE chapter_id = ? ORDER BY position",
            (chap["id"],),
        ).fetchall()
        # Đoạn 1 không đổi -> giữ nguyên UUID
        assert new_paras[0]["id"] == p1_id

        ev_a = conn.execute("SELECT paragraph_id, status FROM evidences WHERE id = 'ev-a'").fetchone()
        ev_b = conn.execute("SELECT paragraph_id, status FROM evidences WHERE id = 'ev-b'").fetchone()
        ev_c = conn.execute("SELECT paragraph_id, status FROM evidences WHERE id = 'ev-c'").fetchone()

        assert ev_a["paragraph_id"] == p1_id
        assert ev_a["status"] == "valid"

        # ev-b phải được tái neo sang đoạn mới vị trí 3 (index 2) và vẫn valid
        assert ev_b["paragraph_id"] == new_paras[2]["id"]
        assert ev_b["status"] == "valid"

        # ev-c không còn khớp -> không bị xóa, gắn cờ needs_review
        assert ev_c is not None
        assert ev_c["status"] == "needs_review"
    finally:
        conn.close()


def test_retry_only_failed_chapter_without_touching_done_chapters(client_with_story):
    test_client, db_path = client_with_story
    text = (
        "Chương 1: Mở đầu\n\nĐoạn chương một.\n\n"
        "Chương 2: Cao trào\n\nĐoạn chương hai cần xử lý lại."
    )
    r1 = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[("files", ("story.txt", text.encode("utf-8"), "text/plain"))],
    )
    assert r1.status_code == 200

    conn = get_connection(db_path)
    try:
        ch1 = conn.execute(
            "SELECT id, process_count FROM chapters WHERE story_id = 'truyen-mau' AND number = 1"
        ).fetchone()
        ch2 = conn.execute(
            "SELECT id, process_count FROM chapters WHERE story_id = 'truyen-mau' AND number = 2"
        ).fetchone()
        assert ch1["process_count"] == 1
        assert ch2["process_count"] == 1

        # Giả lập chương 2 bị lỗi cần chạy lại
        with conn:
            conn.execute(
                "UPDATE chapters SET status = 'error', error_message = 'Lỗi giả lập' WHERE id = ?",
                (ch2["id"],),
            )
    finally:
        conn.close()

    retry_resp = test_client.post(f"/api/stories/truyen-mau/chapters/{ch2['id']}/retry")
    assert retry_resp.status_code == 200
    assert retry_resp.json()["status"] == "done"

    conn = get_connection(db_path)
    try:
        ch1_after = conn.execute(
            "SELECT status, process_count FROM chapters WHERE id = ?", (ch1["id"],)
        ).fetchone()
        ch2_after = conn.execute(
            "SELECT status, process_count, error_message FROM chapters WHERE id = ?", (ch2["id"],)
        ).fetchone()
        assert ch1_after["status"] == "done"
        assert ch1_after["process_count"] == 1
        assert ch2_after["status"] == "done"
        assert ch2_after["process_count"] == 2
        assert ch2_after["error_message"] == ""
    finally:
        conn.close()


def test_import_batch_audit_log_and_atomic_rollback(client_with_story):
    test_client, _ = client_with_story
    text = (
        "Chương 1: Mở đầu\n\nĐoạn chương một.\n\n"
        "Chương 2: Cao trào\n\nĐoạn chương hai."
    )
    r1 = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        files=[("files", ("story.txt", text.encode("utf-8"), "text/plain"))],
    )
    assert r1.status_code == 200
    assert len(test_client.get("/api/stories/truyen-mau/chapters").json()["chapters"]) == 2

    batches_resp = test_client.get("/api/stories/truyen-mau/import-batches")
    assert batches_resp.status_code == 200
    batches = batches_resp.json()["batches"]
    assert len(batches) == 1
    batch = batches[0]
    assert batch["batch_kind"] == "chapters"
    assert batch["actor"] == "tacgia"
    assert batch["source_chapter_range"] == "Chương 1–2"
    assert batch["status"] == "committed"

    rb = test_client.post(f"/api/stories/truyen-mau/import-batches/{batch['id']}/rollback")
    assert rb.status_code == 200
    assert rb.json()["status"] == "rolled_back"
    assert rb.json()["reverted_count"] == 2
    assert test_client.get("/api/stories/truyen-mau/chapters").json()["chapters"] == []

    # Quay lui lần hai -> 400
    rb2 = test_client.post(f"/api/stories/truyen-mau/import-batches/{batch['id']}/rollback")
    assert rb2.status_code == 400


def test_long_story_first_5_preview_and_resumable_queue(client_with_story):
    test_client, _ = client_with_story
    parts = [f"Chương {i}: Tiêu đề {i}\n\nNội dung đoạn chương {i}." for i in range(1, 121)]
    text = "\n\n".join(parts)

    imp = test_client.post(
        "/api/stories/truyen-mau/chapters/import",
        params={"only_first_5": True},
        files=[("files", ("long_story.txt", text.encode("utf-8"), "text/plain"))],
    )
    assert imp.status_code == 200
    assert imp.json()["total_chapters"] == 120
    assert imp.json()["processed_chapters"] == 5

    st1 = test_client.get("/api/stories/truyen-mau/chapters/queue-status").json()
    assert st1["total"] == 120
    assert st1["done"] == 5
    assert st1["queued"] == 115

    res1 = test_client.post("/api/stories/truyen-mau/chapters/resume-queue", params={"limit": 60})
    assert res1.status_code == 200
    assert res1.json()["processed_chapters"] == 60

    res2 = test_client.post("/api/stories/truyen-mau/chapters/resume-queue", params={"limit": 100})
    assert res2.status_code == 200
    assert res2.json()["processed_chapters"] == 55

    st2 = test_client.get("/api/stories/truyen-mau/chapters/queue-status").json()
    assert st2["done"] == 120
    assert st2["queued"] == 0
