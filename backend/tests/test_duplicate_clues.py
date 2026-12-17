"""Duplicate pending clues and irrelevant resolution suggestions."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import create_app


def test_duplicate_clues_deduped_and_unrelated_evidence_not_suggested(tmp_path: Path) -> None:
    db_file = tmp_path / "duplicate-clues.sqlite3"
    init_db(db_file)
    client = TestClient(create_app(db_path=db_file))
    story_id = client.post(
        "/api/stories", json={"title": "Truyện giả lập manh mối", "author": "Tác giả mẫu"}
    ).json()["id"]
    text = (
        "# Chương 1: Gặp gỡ\n\n"
        "Linh có tay nghề massage và bấm huyệt rất tốt.\n\n"
        "Hoàng Anh nhìn Linh một lúc lâu.\n\n"
        "# Chương 2: Thỏa thuận\n\n"
        "Linh phải báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng.\n\n"
        "Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.\n\n"
        "Linh đeo đồng hồ dây da do mẹ tặng.\n\n"
        "# Chương 4: Ở chung\n\n"
        "Linh đeo một chiếc vòng cổ kim loại bản mảnh sáng bóng có gắn khóa nhỏ.\n\n"
        "Trên giường, Linh dùng tay nghề massage bấm huyệt rồi hai người quan hệ, "
        "Hoàng Anh ôm chặt cô.\n"
    )
    imported = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files=[("files", ("truyen.md", text.encode("utf-8"), "text/markdown"))],
    )
    assert imported.status_code == 200
    chapters = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    details = {
        chapter["number"]: client.get(
            f"/api/stories/{story_id}/chapters/{chapter['id']}"
        ).json()
        for chapter in chapters
    }

    facts = [
        {
            "subject": "Linh",
            "relation": "có tay nghề",
            "object": "massage và bấm huyệt",
            "world_truth": "Linh có tay nghề massage/bấm huyệt.",
            "is_clue": False,
            "evidence": {
                "chapter_number": 1,
                "paragraph_position": 1,
                "quote_text": "Linh có tay nghề massage và bấm huyệt rất tốt.",
            },
        },
        {
            "subject": "Linh",
            "relation": "phải báo",
            "object": "Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng",
            "world_truth": "Linh phải báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng.",
            "is_clue": True,
            "clue_content": "Linh có báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng không?",
            "evidence": {
                "chapter_number": 2,
                "paragraph_position": 1,
                "quote_text": "Linh phải báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng.",
            },
        },
        {
            "subject": "Linh",
            "relation": "nhận",
            "object": "vòng cổ kim loại có khóa nhỏ",
            "world_truth": "Linh nhận vòng cổ kim loại có khóa nhỏ.",
            "is_clue": True,
            "clue_content": "Vòng cổ kim loại có khóa nhỏ có ý nghĩa gì?",
            "evidence": {
                "chapter_number": 2,
                "paragraph_position": 2,
                "quote_text": "Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.",
            },
        },
        {
            "subject": "Linh",
            "relation": "đeo",
            "object": "vòng cổ kim loại có khóa nhỏ",
            "world_truth": "Linh đeo vòng cổ kim loại có khóa nhỏ.",
            "is_clue": False,
            "evidence": {
                "chapter_number": 4,
                "paragraph_position": 1,
                "quote_text": "Linh đeo một chiếc vòng cổ kim loại bản mảnh sáng bóng có gắn khóa nhỏ.",
            },
        },
    ]
    fact_import = client.post(f"/api/stories/{story_id}/facts/import", json={"facts": facts})
    assert fact_import.status_code == 200
    assert fact_import.json()["accepted_count"] == 4

    conn = get_connection(db_file)
    try:
        with conn:
            # Legacy duplicate of the explicit clue: same content/chapter/evidence.
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id,
                    paragraph_id, paragraph_position, quote_text, thread_id
                ) VALUES (?, ?, ?, 2, 'pending', ?, ?, 1, ?, '')
                """,
                (
                    "duplicate-report-clue",
                    story_id,
                    "Linh có báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng không?",
                    details[2]["id"],
                    details[2]["paragraphs"][0]["id"],
                    "Linh phải báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng.",
                ),
            )
            # Background skill fact copied into pending clues twice, once with
            # evidence recorded on the neighbouring paragraph.
            for clue_id, paragraph in (
                ("skill-clue-1", details[1]["paragraphs"][0]),
                ("skill-clue-2", details[1]["paragraphs"][1]),
            ):
                conn.execute(
                    """
                    INSERT INTO clues (
                        id, story_id, content, planted_chapter, status, chapter_id,
                        paragraph_id, paragraph_position, quote_text, thread_id
                    ) VALUES (?, ?, ?, 1, 'pending', ?, ?, ?, ?, '')
                    """,
                    (
                        clue_id,
                        story_id,
                        "Linh có tay nghề massage/bấm huyệt.",
                        details[1]["id"],
                        paragraph["id"],
                        paragraph["position"],
                        paragraph["content"],
                    ),
                )
            # A real open question about the skill's origin: the intimate
            # chapter-4 scene mentions the skill but does not answer it.
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id,
                    paragraph_id, paragraph_position, quote_text, thread_id, origin, clue_key
                ) VALUES (?, ?, ?, 1, 'pending', ?, ?, 1, ?, '', 'manual', 'manual:skill-origin-clue')
                """,
                (
                    "skill-origin-clue",
                    story_id,
                    "Tay nghề massage bấm huyệt của Linh có nguồn gốc gì?",
                    details[1]["id"],
                    details[1]["paragraphs"][0]["id"],
                    "Linh có tay nghề massage và bấm huyệt rất tốt.",
                ),
            )
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, chapter_id,
                    paragraph_id, paragraph_position, quote_text, thread_id, origin, clue_key
                ) VALUES (?, ?, ?, 2, 'pending', ?, ?, 3, ?, '', 'manual', 'manual:watch-clue')
                """,
                (
                    "watch-clue",
                    story_id,
                    "Linh đeo đồng hồ dây da do mẹ tặng.",
                    details[2]["id"],
                    details[2]["paragraphs"][2]["id"],
                    "Linh đeo đồng hồ dây da do mẹ tặng.",
                ),
            )
    finally:
        conn.close()

    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    pending = [clue for clue in clues if clue["status"] == "pending"]
    by_content = {clue["content"]: clue for clue in pending}

    report_clues = [
        clue
        for clue in pending
        if clue["content"]
        == "Linh có báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng không?"
    ]
    assert len(report_clues) == 1
    assert report_clues[0]["source_fact_id"]
    assert "Linh có tay nghề massage/bấm huyệt." not in by_content

    # Shared character names alone must not attach the necklace evidence or
    # the intimate scene to unrelated clues.
    assert by_content[
        "Linh có báo Hoàng Anh nếu muốn làm thêm ở nơi đàng hoàng không?"
    ]["resolution_suggestion"] is None
    assert by_content["Linh đeo đồng hồ dây da do mẹ tặng."]["resolution_suggestion"] is None
    assert (
        by_content["Tay nghề massage bấm huyệt của Linh có nguồn gốc gì?"][
            "resolution_suggestion"
        ]
        is None
    )

    # Vòng cổ chỉ xuất hiện lại ở chương 4, không có dấu hiệu giải đáp:
    # nhắc lại chi tiết không phải bằng chứng trả manh mối (luật P0).
    necklace = by_content["Vòng cổ kim loại có khóa nhỏ có ý nghĩa gì?"]
    assert necklace["resolution_suggestion"] is None
