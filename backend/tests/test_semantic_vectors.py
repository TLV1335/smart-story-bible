from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import vectors
from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "vectors.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_app_works_and_reports_clear_status_when_model_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty_cache = tmp_path / "empty_models"
    empty_cache.mkdir()
    monkeypatch.setenv("STORY_BIBLE_MODEL_CACHE_DIR", str(empty_cache))
    vectors._EMBEDDER_CACHE.clear()

    client = _make_client(tmp_path)
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/stories/demo-seed").status_code == 200

    status_res = client.get("/api/vectors/status")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert status_data["ready"] is False
    assert status_data["model_name"] == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    assert "requirements-embeddings.txt" in status_data["install_command"]

    idx_res = client.post("/api/stories/mau-giang-ho/vectors/index")
    assert idx_res.status_code == 503
    assert "Chưa" in idx_res.json()["detail"]


def test_semantic_search_story_isolation_and_chapter_reimport_updates_vectors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kiểm tra lập chỉ mục, tìm kiếm khác từ ngữ, cô lập story_id và cập nhật khi sửa chương."""

    def _fake_embed_texts(texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for t in texts:
            low = t.lower()
            # Vector 3 chiều mô phỏng không gian ngữ nghĩa (kỷ vật/nhẫn, thời tiết, phản bội)
            v0 = 1.0 if any(k in low for k in ("nhẫn", "kỷ vật", "thất lạc", "đánh mất", "tửu điếm", "quán trọ")) else 0.0
            v1 = 1.0 if any(k in low for k in ("nắng", "chim", "mưa", "trời")) else 0.0
            v2 = 1.0 if any(k in low for k in ("phản bội", "gián điệp", "bán đứng")) else 0.0
            norm = (v0 * v0 + v1 * v1 + v2 * v2) ** 0.5 or 1.0
            out.append([v0 / norm, v1 / norm, v2 / norm])
        return out

    monkeypatch.setattr(vectors, "_load_local_embedder", lambda: object())
    monkeypatch.setattr(vectors, "embed_texts_local", _fake_embed_texts)

    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    # Nhập 2 chương cho mau-giang-ho
    content_v1 = (
        "Chương 1: Đêm ở quán trọ\n"
        "Lâm Phong đánh mất chiếc nhẫn gia truyền ở quán trọ.\n\n"
        "Chương 2: Buổi sáng\n"
        "Hôm nay trời nắng đẹp và chim hót trên cành.\n"
    )
    imp1 = client.post(
        "/api/stories/mau-giang-ho/chapters/import",
        files=[("files", ("ch1.txt", content_v1.encode("utf-8"), "text/plain"))],
    )
    assert imp1.status_code == 200

    # Tạo chỉ mục
    idx_res = client.post("/api/stories/mau-giang-ho/vectors/index")
    assert idx_res.status_code == 200
    assert idx_res.json()["indexed_count"] >= 2

    # Tìm bằng câu hỏi khác hoàn toàn từ ngữ
    search_res = client.get(
        "/api/stories/mau-giang-ho/semantic-search",
        params={"q": "ai bị thất lạc kỷ vật gia đình tại tửu điếm"},
    )
    assert search_res.status_code == 200
    hits = search_res.json()["results"]
    assert len(hits) >= 1
    assert hits[0]["chapter_number"] == 1
    assert "nhẫn gia truyền" in hits[0]["content"]

    # Cô lập theo story_id: mau-pho-co chưa lập chỉ mục -> không lọt kết quả
    other_res = client.get(
        "/api/stories/mau-pho-co/semantic-search",
        params={"q": "ai bị thất lạc kỷ vật gia đình tại tửu điếm"},
    )
    assert other_res.status_code == 200
    assert other_res.json()["results"] == []

    # Sửa chương 1 -> nạp lại -> vector cũ phải được cập nhật theo nội dung mới
    content_v2 = (
        "Chương 1: Đêm ở quán trọ\n"
        "Tên gián điệp đã phản bội cả bang phái.\n"
    )
    imp2 = client.post(
        "/api/stories/mau-giang-ho/chapters/import",
        files=[("files", ("ch1.txt", content_v2.encode("utf-8"), "text/plain"))],
    )
    assert imp2.status_code == 200

    after_edit = client.get(
        "/api/stories/mau-giang-ho/semantic-search",
        params={"q": "kẻ phản bội"},
    )
    assert after_edit.status_code == 200
    assert any("gián điệp" in item["content"] for item in after_edit.json()["results"])


def test_real_fastembed_multilingual_model_if_cached(tmp_path: Path) -> None:
    """Chạy kiểm thử với mô hình thật paraphrase-multilingual-MiniLM-L12-v2 nếu đã tải sẵn trên máy."""
    cache_dir = vectors.resolve_model_cache_dir()
    if not cache_dir.exists() or not any(cache_dir.iterdir()):
        pytest.skip("Chưa tải mô hình nhúng cục bộ trong môi trường CI.")

    vectors._EMBEDDER_CACHE.clear()
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    content = (
        "Chương 1: Khởi hành\n"
        "Lâm Phong đánh mất chiếc nhẫn gia truyền ở quán trọ.\n\n"
        "Chương 2: Phong cảnh\n"
        "Hôm nay trời nắng đẹp và chim hót trên cành.\n"
    )
    assert (
        client.post(
            "/api/stories/mau-giang-ho/chapters/import",
            files=[("files", ("real.txt", content.encode("utf-8"), "text/plain"))],
        ).status_code
        == 200
    )

    assert client.post("/api/stories/mau-giang-ho/vectors/index").status_code == 200
    res = client.get(
        "/api/stories/mau-giang-ho/semantic-search",
        params={"q": "ai bị thất lạc kỷ vật gia đình tại tửu điếm"},
    )
    assert res.status_code == 200
    hits = res.json()["results"]
    assert len(hits) >= 1
    assert "nhẫn gia truyền" in hits[0]["content"]
