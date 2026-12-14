from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "issue108.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    return TestClient(app)


def test_create_story_bold_markdown_headers_and_auto_character_from_facts(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/api/stories/demo-seed")

    created = client.post(
        "/api/stories",
        json={"title": "Trường Kiếm Hành", "author": "Waku"},
    )
    assert created.status_code == 200
    story_id = created.json()["id"]
    assert created.json()["title"] == "Trường Kiếm Hành"

    # Truyện mới phải trống, không trộn dữ liệu truyện mẫu
    ov = client.get(f"/api/stories/{story_id}/overview").json()
    assert ov["chapter_count"] == 0
    assert ov["character_count"] == 0

    files = [
        (
            "files",
            (
                "01.md",
                "# **CHƯƠNG 1: Khởi Hành**\n\nMinh An rời khỏi sơn trang từ sáng sớm.".encode("utf-8"),
                "text/markdown",
            ),
        ),
        (
            "files",
            (
                "02.md",
                "**Chương 2: Quán Trọ**\n\nỞ quán trọ, Minh An gặp một lão khách.".encode("utf-8"),
                "text/markdown",
            ),
        ),
        (
            "files",
            (
                "03.md",
                "## **CHƯƠNG 3: Mưa Đêm**\n\nCơn mưa lớn đổ xuống mái ngói.".encode("utf-8"),
                "text/markdown",
            ),
        ),
        (
            "files",
            (
                "04.md",
                "### **Chương 4: Bức Thư**\n\nMinh An mở bức thư cũ.".encode("utf-8"),
                "text/markdown",
            ),
        ),
        (
            "files",
            (
                "05.md",
                "**CHƯƠNG 5: Ngã Rẽ**\n\nCon đường phía trước chia làm hai nhánh.".encode("utf-8"),
                "text/markdown",
            ),
        ),
    ]
    imp = client.post(f"/api/stories/{story_id}/chapters/import", files=files)
    assert imp.status_code == 200
    chapters = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    assert [c["title"] for c in chapters] == [
        "Chương 1: Khởi Hành",
        "Chương 2: Quán Trọ",
        "Chương 3: Mưa Đêm",
        "Chương 4: Bức Thư",
        "Chương 5: Ngã Rẽ",
    ]

    # Nạp dữ kiện JSON -> nhân vật Minh An tự động được tạo nếu chưa có
    facts_res = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Minh An",
                    "relation": "rời khỏi",
                    "object": "sơn trang",
                    "start_chapter": 1,
                    "certainty": "confirmed",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Minh An rời khỏi sơn trang từ sáng sớm.",
                    },
                }
            ],
            "only_first_5_chapters": False,
        },
    )
    assert facts_res.status_code == 200
    assert facts_res.json()["accepted_count"] == 1

    chars = client.get(f"/api/stories/{story_id}/characters").json()["characters"]
    assert len(chars) == 1
    assert chars[0]["primary_name"] == "Minh An"
    assert chars[0]["total_mentions"] == 3


def test_short_name_word_boundary_and_common_alias_filtering(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    story = client.post("/api/stories", json={"title": "Truyện Tên Ngắn"}).json()
    story_id = story["id"]

    # "An" không được khớp vào "bàn", "nhân", hay "an toàn"; bí danh phổ biến "ta" không được làm phình số lần nhắc
    text = (
        "Chương 1: Thử nghiệm\n\n"
        "An ngồi bên bàn gỗ. Mọi người nói rằng nhân vật kia rất an toàn.\n\n"
        "Rồi ta nhìn thấy An bước ra cửa."
    )
    assert (
        client.post(
            f"/api/stories/{story_id}/chapters/import",
            files=[("files", ("ch1.txt", text.encode("utf-8"), "text/plain"))],
        ).status_code
        == 200
    )

    ch = client.post(
        f"/api/stories/{story_id}/characters",
        json={"primary_name": "An", "aliases": ["ta", "a"]},
    ).json()
    assert ch["total_mentions"] == 2
