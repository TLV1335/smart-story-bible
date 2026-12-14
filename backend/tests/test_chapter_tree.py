import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "tree.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_chapter_tree_arcs_unassigned_and_reader_links(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    # Thêm 1 chương 4 chưa thuộc hồi nào -> phải vào nhóm "Chưa xếp hồi"
    imp = client.post(
        "/api/stories/mau-giang-ho/chapters/import",
        files=[("files", ("ch4.txt", b"Ch\xc6\xb0\xc6\xa1ng 4: H\xe1\xba\xadn c\xc5\xa9\nM\xe1\xbb\x99t \xc4\x91o\xe1\xba\xa1n m\xe1\xbb\x9bi.", "text/plain"))],
    )
    assert imp.status_code == 200

    # Gắn 1 manh mối vào m1-c1-p1
    assert (
        client.post(
            "/api/stories/mau-giang-ho/clues",
            json={
                "chapter_id": "m1-c1",
                "paragraph_id": "m1-c1-p1",
                "content": "Dấu vết đêm mưa",
                "quote_text": "Đoạn mở đầu của Chương 1: Đêm mưa.",
            },
        ).status_code
        == 200
    )

    tree = client.get("/api/stories/mau-giang-ho/chapter-tree").json()
    assert tree["total_chapters"] == 4
    group_names = [g["name"] for g in tree["groups"]]
    assert "Phần 1: Đêm mưa giang hồ" in group_names
    assert "Phần 2: Bí mật mảnh ngọc" in group_names
    assert "Chưa xếp hồi" in group_names
    assert tree["groups"][0]["chapters"][0]["pending_clue_count"] == 1

    # Tìm nhanh theo số chương
    filtered = client.get("/api/stories/mau-giang-ho/chapter-tree?q=3").json()
    assert filtered["total_chapters"] == 1
    assert filtered["groups"][0]["chapters"][0]["number"] == 3

    # Chi tiết chương có prev/next và đánh dấu đoạn có manh mối
    detail = client.get("/api/stories/mau-giang-ho/chapters/m1-c1").json()
    assert detail["prev_chapter_id"] is None
    assert detail["next_chapter_id"] == "m1-c2"
    assert detail["paragraphs"][0]["has_clue"] is True


def test_chapter_tree_handles_300_chapters_smoothly(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    raw = "\n\n".join(
        f"Chương {i}: Diễn biến {i}\nNội dung ngắn của chương {i}." for i in range(1, 301)
    )
    imp = client.post(
        "/api/stories/mau-giang-ho/chapters/import",
        files=[("files", ("long.txt", raw.encode("utf-8"), "text/plain"))],
    )
    assert imp.status_code == 200

    t0 = time.perf_counter()
    tree = client.get("/api/stories/mau-giang-ho/chapter-tree").json()
    elapsed = time.perf_counter() - t0
    assert tree["total_chapters"] == 300
    assert elapsed < 1.0
