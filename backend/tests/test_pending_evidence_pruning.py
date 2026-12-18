"""Thẻ pending thiếu bằng chứng bị loại luôn; lịch sử đã chốt được giữ.

Dữ liệu hoàn toàn giả lập. Luật: khi đồng bộ/hiển thị, quote phải tìm thấy
nguyên văn (chuẩn hóa khoảng trắng/dấu câu như hiện có) trong chương tương
ứng; rỗng hoặc không thấy thì xóa thẻ pending thay vì treo cảnh báo.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.main import create_app

STORY_TEXT = (
    "# Chương 1: Gặp gỡ\n\n"
    "Linh nói: “Đừng hỏi vì sao em lấy giá rẻ.”\n\n"
    "Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.\n\n"
    "# Chương 2: Ở chung\n\n"
    "Trên giường, hai người quan hệ, vòng cổ kim loại sáng lên, Linh ôm chặt Hoàng Anh.\n\n"
    "Câu chỉ có ở chương hai này.\n"
)


def _make_client(tmp_path: Path) -> tuple[TestClient, str, Path, dict[int, dict[str, Any]]]:
    db_file = tmp_path / "pruning.sqlite3"
    init_db(db_file)
    client = TestClient(create_app(db_path=db_file))
    story_id = client.post(
        "/api/stories", json={"title": "Truyện giả lập bằng chứng", "author": "Tác giả mẫu"}
    ).json()["id"]
    imported = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files=[("files", ("truyen.md", STORY_TEXT.encode("utf-8"), "text/markdown"))],
    )
    assert imported.status_code == 200
    chapters = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    details = {
        chapter["number"]: client.get(f"/api/stories/{story_id}/chapters/{chapter['id']}").json()
        for chapter in chapters
    }
    return client, story_id, db_file, details


def _insert_fact(
    conn: sqlite3.Connection,
    story_id: str,
    fact_id: str,
    *,
    chapter_id: str,
    paragraph_id: str,
    quote: str,
    review_status: str,
    is_clue: int = 0,
    clue_content: str = "",
    tang: str = "",
    do_tin: str = "",
) -> str:
    evidence_id = f"ev-{fact_id}"
    conn.execute(
        "INSERT INTO evidences (id, story_id, chapter_id, paragraph_id, quote_text) "
        "VALUES (?, ?, ?, ?, ?)",
        (evidence_id, story_id, chapter_id, paragraph_id, quote),
    )
    conn.execute(
        """
        INSERT INTO facts (
            id, story_id, subject_name, predicate, object_name, start_chapter,
            review_status, is_clue, clue_content, tang, do_tin, evidence_id
        ) VALUES (?, ?, 'Linh', 'liên quan', 'giá rẻ', 1, ?, ?, ?, ?, ?, ?)
        """,
        (fact_id, story_id, review_status, is_clue, clue_content, tang, do_tin, evidence_id),
    )
    return evidence_id


def _insert_clue(
    conn: sqlite3.Connection,
    story_id: str,
    clue_id: str,
    *,
    content: str,
    quote: str,
    origin: str,
    status: str = "pending",
    chapter_id: str | None = None,
    paragraph_id: str | None = None,
    planted_chapter: int | None = 1,
    source_fact_id: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO clues (
            id, story_id, content, planted_chapter, resolved_chapter, status,
            chapter_id, paragraph_id, paragraph_position, quote_text, thread_id,
            source_fact_id, is_explicit, origin, clue_key
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, '', ?, 1, ?, ?)
        """,
        (
            clue_id,
            story_id,
            content,
            planted_chapter,
            2 if status == "resolved" else None,
            status,
            chapter_id,
            paragraph_id,
            quote,
            source_fact_id,
            origin,
            f"{origin}:{clue_id}",
        ),
    )


def test_pending_facts_without_quote_in_chapter_are_deleted(tmp_path: Path) -> None:
    client, story_id, db_file, details = _make_client(tmp_path)
    ch1, ch2 = details[1], details[2]
    conn = get_connection(db_file)
    try:
        # Dữ kiện pending mất hẳn hàng bằng chứng (dữ liệu cũ hỏng); phải
        # tắt FK ngoài giao dịch mới chèn được bản ghi hỏng này.
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute(
            "INSERT INTO facts (id, story_id, subject_name, predicate, "
            "start_chapter, review_status, evidence_id) VALUES "
            "('pending-no-evidence', ?, 'Linh', 'liên quan', 1, 'pending', 'ev-missing')",
            (story_id,),
        )
        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            # Quote không tồn tại trong chương 1.
            bad_evidence = _insert_fact(
                conn, story_id, "pending-bad",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][0]["id"],
                quote="Câu này không hề có trong truyện.", review_status="pending",
            )
            # Quote rỗng.
            _insert_fact(
                conn, story_id, "pending-empty",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][0]["id"],
                quote="", review_status="pending",
            )
            # Quote chỉ có ở chương 2 nhưng bằng chứng neo chương 1.
            _insert_fact(
                conn, story_id, "pending-wrong-chapter",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][0]["id"],
                quote="Câu chỉ có ở chương hai này.", review_status="pending",
            )
            # Quote thật, chỉ khác khoảng trắng và dấu ngoặc cong/thẳng.
            _insert_fact(
                conn, story_id, "pending-good",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][0]["id"],
                quote='Linh  nói: "Đừng hỏi vì sao em lấy giá rẻ."',
                review_status="pending",
            )
            # Lịch sử đã chốt: approved/rejected mất quote vẫn giữ.
            _insert_fact(
                conn, story_id, "approved-bad",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][0]["id"],
                quote="Câu approved đã mất khỏi chương.", review_status="approved",
            )
            _insert_fact(
                conn, story_id, "rejected-bad",
                chapter_id=ch2["id"], paragraph_id=ch2["paragraphs"][0]["id"],
                quote="Câu rejected không có thật.", review_status="rejected",
            )
    finally:
        conn.close()

    pending = client.get(
        f"/api/stories/{story_id}/facts/review-queue", params={"status": "pending"}
    ).json()["facts"]
    assert [fact["id"] for fact in pending] == ["pending-good"]

    approved = client.get(
        f"/api/stories/{story_id}/facts/review-queue", params={"status": "approved"}
    ).json()["facts"]
    assert [fact["id"] for fact in approved] == ["approved-bad"]
    rejected = client.get(
        f"/api/stories/{story_id}/facts/review-queue", params={"status": "rejected"}
    ).json()["facts"]
    assert [fact["id"] for fact in rejected] == ["rejected-bad"]

    conn = get_connection(db_file)
    try:
        remaining = {
            str(row["id"])
            for row in conn.execute(
                "SELECT id FROM facts WHERE story_id = ?", (story_id,)
            ).fetchall()
        }
        assert remaining == {"pending-good", "approved-bad", "rejected-bad"}
        # Bằng chứng mồ côi của dữ kiện pending đã xóa cũng được dọn.
        assert conn.execute(
            "SELECT 1 FROM evidences WHERE id = ?", (bad_evidence,)
        ).fetchone() is None
    finally:
        conn.close()


def test_pending_clues_without_quote_in_chapter_are_deleted(tmp_path: Path) -> None:
    client, story_id, db_file, details = _make_client(tmp_path)
    ch1 = details[1]
    para1 = ch1["paragraphs"][0]
    conn = get_connection(db_file)
    try:
        with conn:
            # Dữ kiện approved tầng C nhưng quote không còn trong chương:
            # dữ kiện là lịch sử nên giữ, thẻ manh mối pending thì loại và
            # đồng bộ không được sinh lại.
            _insert_fact(
                conn, story_id, "approved-c-bad-quote",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
                quote="Vì sao giá rẻ thì chưa ai nói.", review_status="approved",
                is_clue=1, clue_content="Vì sao Linh lấy giá rẻ?",
                tang="C", do_tin="cao",
            )
            _insert_clue(
                conn, story_id, "explicit-bad",
                content="Vì sao Linh lấy giá rẻ?",
                quote="Vì sao giá rẻ thì chưa ai nói.", origin="explicit_fact",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
                source_fact_id="approved-c-bad-quote",
            )
            _insert_clue(
                conn, story_id, "explicit-empty",
                content="Vòng cổ có ý nghĩa gì?", quote="", origin="explicit_fact",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][1]["id"],
            )
            # Quote thật nhưng thuộc chương 2, thẻ neo chương 1.
            _insert_clue(
                conn, story_id, "explicit-wrong-chapter",
                content="Câu chương hai nghĩa là gì?",
                quote="Câu chỉ có ở chương hai này.", origin="explicit_fact",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
            )
            # Manual đã neo chương/đoạn mà quote rỗng hoặc không tìm thấy:
            # cũng loại khỏi pending.
            _insert_clue(
                conn, story_id, "manual-anchored-empty",
                content="Tác giả tự hỏi về giá rẻ?", quote="", origin="manual",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
            )
            _insert_clue(
                conn, story_id, "manual-anchored-bad",
                content="Tác giả tự hỏi điều không có trong chương?",
                quote="Điều này không có trong chương.", origin="manual",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
            )
            # Manual đã neo, quote tìm thấy: giữ.
            _insert_clue(
                conn, story_id, "manual-anchored-good",
                content="Vì sao Linh dặn đừng hỏi giá rẻ?",
                quote="Đừng hỏi vì sao em lấy giá rẻ.", origin="manual",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
            )
            # Manual chỉ neo đoạn (thiếu chapter_id), quote thật: giữ.
            _insert_clue(
                conn, story_id, "manual-paragraph-only-good",
                content="Vòng cổ khóa nhỏ để làm gì?",
                quote="một chiếc vòng cổ kim loại có gắn khóa nhỏ",
                origin="manual", planted_chapter=None,
                paragraph_id=ch1["paragraphs"][1]["id"],
            )
            # Manual không neo chương/đoạn: ghi chú riêng, giữ dù không quote.
            _insert_clue(
                conn, story_id, "manual-note",
                content="Ghi chú riêng: nhớ quay lại chuyện giá rẻ sau.",
                quote="", origin="manual",
            )
            # Đã trả là lịch sử: giữ kể cả quote không còn tìm thấy.
            _insert_clue(
                conn, story_id, "resolved-bad",
                content="Câu hỏi đã được trả?", quote="Quote lịch sử đã mất.",
                origin="explicit_fact", status="resolved",
                chapter_id=ch1["id"], paragraph_id=para1["id"],
            )
    finally:
        conn.close()

    # Hiển thị hai lần: lần hai chứng tỏ đồng bộ không sinh lại thẻ đã loại.
    for _ in range(2):
        clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
        by_id = {clue["id"]: clue for clue in clues}
        assert set(by_id) == {
            "manual-anchored-good",
            "manual-paragraph-only-good",
            "manual-note",
            "resolved-bad",
        }
        assert by_id["resolved-bad"]["status"] == "resolved"

    conn = get_connection(db_file)
    try:
        # Dữ kiện approved nguồn vẫn còn (lịch sử), chỉ thẻ pending bị loại.
        assert conn.execute(
            "SELECT 1 FROM facts WHERE id = 'approved-c-bad-quote'"
        ).fetchone() is not None
    finally:
        conn.close()


def test_relationship_scene_and_necklace_reappearance_not_suggested(
    tmp_path: Path,
) -> None:
    """Cảnh quan hệ thuần túy / vòng cổ xuất hiện lại không phải giải đáp."""
    client, story_id, db_file, details = _make_client(tmp_path)
    ch1 = details[1]
    conn = get_connection(db_file)
    try:
        with conn:
            _insert_clue(
                conn, story_id, "necklace-clue",
                content="Vòng cổ kim loại có gắn khóa nhỏ có ý nghĩa gì?",
                quote="Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.",
                origin="manual",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][1]["id"],
            )
            _insert_clue(
                conn, story_id, "price-clue",
                content="Vì sao Linh lấy giá rẻ khi nhận khách?",
                quote="Đừng hỏi vì sao em lấy giá rẻ.",
                origin="manual",
                chapter_id=ch1["id"], paragraph_id=ch1["paragraphs"][0]["id"],
            )
    finally:
        conn.close()

    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    pending = {clue["id"]: clue for clue in clues if clue["status"] == "pending"}
    # Chương 2 chỉ có cảnh quan hệ + vòng cổ sáng lên, không dấu hiệu giải
    # đáp và không trùng đặc trưng của câu hỏi giá rẻ.
    assert pending["necklace-clue"]["resolution_suggestion"] is None
    assert pending["price-clue"]["resolution_suggestion"] is None
