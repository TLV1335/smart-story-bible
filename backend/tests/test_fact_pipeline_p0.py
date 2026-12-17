"""Kiểm thử mô phỏng P0: validator/adapter JSONL A/B/C/D, đồng bộ manh mối
theo tầng và đề xuất trả hai nhãn. Dữ liệu hoàn toàn giả lập."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.fact_jsonl import adapt_jsonl_to_fact_import, parse_and_validate_jsonl
from app.main import create_app

STORY_TEXT = (
    "# Chương 1: Gặp gỡ\n\n"
    "Linh có tay nghề massage và bấm huyệt rất tốt.\n\n"
    "Linh nói: Đừng hỏi vì sao em lấy giá rẻ.\n\n"
    "Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.\n\n"
    "Chiếc đồng hồ dây da nằm trên bàn cạnh cửa sổ.\n\n"
    "# Chương 2: Thỏa thuận\n\n"
    "Linh cam kết sẽ không làm Hoàng Anh bị thương và sẽ báo trước khi làm thêm.\n\n"
    "Trên giường, hai người quan hệ, vòng cổ kim loại sáng lên, Linh ôm chặt Hoàng Anh.\n\n"
    "Mai và Thanh đòi gặp Hoàng Anh để hỏi chuyện vòng cổ kim loại.\n\n"
    "# Chương 3: Hé lộ\n\n"
    "Hóa ra lý do là Linh lấy giá rẻ vì cần tiền gấp.\n\n"
    "Linh thú nhận khoản tiền gấp là lý do của mọi chuyện.\n"
)


def _item(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "chuong": 1,
        "client_key": "a-tay-nghe",
        "tang": "A",
        "thao_tac": "new",
        "chu_the": ["Linh"],
        "su_kien": "Linh có tay nghề massage và bấm huyệt rất tốt.",
        "truoc": None,
        "sau": None,
        "nguon": "nguoi_ke",
        "nguoi_cung_cap": None,
        "xac_thuc": "confirmed",
        "quote": "Linh có tay nghề massage và bấm huyệt rất tốt.",
        "ly_do": "Năng lực nền ổn định.",
        "do_tin": "cao",
        "lien_quan": [],
    }
    base.update(overrides)
    return base


def _jsonl(*items: dict[str, Any]) -> str:
    return "\n".join(json.dumps(item, ensure_ascii=False) for item in items)


def _make_client(tmp_path: Path) -> tuple[TestClient, str, Path]:
    db_file = tmp_path / "p0.sqlite3"
    init_db(db_file)
    client = TestClient(create_app(db_path=db_file))
    story_id = client.post(
        "/api/stories", json={"title": "Truyện mô phỏng P0", "author": "Tác giả mẫu"}
    ).json()["id"]
    imported = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files=[("files", ("truyen.md", STORY_TEXT.encode("utf-8"), "text/markdown"))],
    )
    assert imported.status_code == 200
    return client, story_id, db_file


def _pending(client: TestClient, story_id: str) -> list[dict[str, Any]]:
    clues = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    return [clue for clue in clues if clue["status"] == "pending"]


def _assert_pending_invariant(client: TestClient, story_id: str, db_file: Path) -> None:
    """pending = C/D đủ điều kiện (explicit_fact) + manual, không legacy."""
    pending = _pending(client, story_id)
    conn = get_connection(db_file)
    try:
        facts = {
            str(row["id"]): dict(row)
            for row in conn.execute(
                "SELECT id, tang, do_tin, clue_content FROM facts WHERE story_id = ?",
                (story_id,),
            ).fetchall()
        }
    finally:
        conn.close()
    for clue in pending:
        assert clue["origin"] in {"manual", "explicit_fact"}, clue
        if clue["origin"] == "explicit_fact":
            source = facts[clue["source_fact_id"]]
            assert source["tang"] == "C" or (
                source["tang"] == "D" and source["do_tin"] == "cao"
            ), clue
            assert "?" in clue["content"]


def test_validator_rejects_broken_jsonl() -> None:
    broken = _jsonl(
        # B thiếu sau + do_tin sai enum
        _item(
            client_key="b-cam-ket",
            tang="B",
            chuong=2,
            su_kien="Linh cam kết không làm bị thương.",
            quote="Linh cam kết sẽ không làm Hoàng Anh bị thương",
            sau=None,
            do_tin="trung-binh",
        ),
        # extend không lien_quan
        _item(client_key="a-mo-rong", thao_tac="extend", lien_quan=[]),
        # lien_quan trỏ tới key không tồn tại
        _item(client_key="a-giai-dap", thao_tac="resolve", lien_quan=["khong-ton-tai"]),
        # trùng client_key
        _item(client_key="a-tay-nghe"),
        _item(client_key="a-tay-nghe", su_kien="Bản trùng key."),
        # A có clue_content + truoc/sau ngoài tầng B
        _item(
            client_key="a-sai-tang",
            clue_content="Vì sao Linh giỏi massage?",
            truoc="chưa biết nghề",
            sau="giỏi nghề",
        ),
        # C clue_content không phải câu hỏi + quote rỗng
        _item(
            client_key="c-gia-re",
            tang="C",
            xac_thuc="unknown",
            quote="",
            clue_content="Lý do giá rẻ chưa rõ.",
        ),
        # enum sai
        _item(client_key="x-sai", tang="E", nguon="tin-don", xac_thuc="maybe"),
    )
    result = parse_and_validate_jsonl(broken)
    assert not result.ok
    messages = " | ".join(issue.message for issue in result.errors)
    assert "Tầng B bắt buộc có sau" in messages
    assert "do_tin phải là cao hoặc thap" in messages
    assert "bắt buộc có lien_quan" in messages
    assert "không tồn tại trong file hoặc trong sổ" in messages
    assert "bị trùng" in messages
    assert "Tầng A/B không sinh manh mối" in messages
    assert "truoc/sau chỉ dành cho tầng B" in messages
    assert "phải là câu hỏi riêng" in messages
    assert "quote không được rỗng" in messages
    assert "tang phải là một trong A, B, C, D" in messages


def test_validator_seed_cap_and_duplicate_quote() -> None:
    seeds = [
        _item(
            client_key=f"d-seed-{index}",
            tang="D",
            su_kien=f"Chi tiết gieo số {index}.",
            quote=f"Câu gốc gieo số {index}.",
            clue_content=f"Chi tiết gieo số {index} có ý nghĩa gì?",
        )
        for index in range(1, 7)
    ]
    result = parse_and_validate_jsonl(_jsonl(*seeds))
    assert any("quá 5 Seed" in issue.message for issue in result.errors)

    duplicate = parse_and_validate_jsonl(
        _jsonl(
            _item(client_key="c-mot", tang="C", xac_thuc="unknown",
                  clue_content="Vì sao Linh lấy giá rẻ?"),
            _item(client_key="c-hai", tang="C", xac_thuc="unknown",
                  clue_content="Vì sao giá lại rẻ?"),
        )
    )
    assert any("Trùng quote và cùng tầng" in issue.message for issue in duplicate.errors)


def test_adapter_dry_run_and_import_layers(tmp_path: Path) -> None:
    client, story_id, db_file = _make_client(tmp_path)
    content = _jsonl(
        _item(truong_la="sẽ bị mất"),
        _item(
            client_key="b-cam-ket",
            tang="B",
            chuong=2,
            chu_the=["Linh", "Hoàng Anh"],
            su_kien="Linh cam kết không làm Hoàng Anh bị thương.",
            truoc="chưa có cam kết",
            sau="đã cam kết không làm bị thương",
            nguon="nhan_vat_noi",
            nguoi_cung_cap="Linh",
            xac_thuc="claimed",
            quote="Linh cam kết sẽ không làm Hoàng Anh bị thương",
            ly_do="Cam kết đổi trạng thái quan hệ.",
        ),
        _item(
            client_key="c-gia-re",
            tang="C",
            chu_the=["Linh", "Hoàng Anh"],
            su_kien="Lý do Linh lấy giá rẻ chưa được tiết lộ.",
            nguon="nhan_vat_noi",
            nguoi_cung_cap="Linh",
            xac_thuc="unknown",
            quote="Đừng hỏi vì sao em lấy giá rẻ.",
            ly_do="Văn bản trực tiếp đặt câu hỏi chưa giải đáp.",
            clue_content="Vì sao Linh lấy giá rẻ?",
        ),
        _item(
            client_key="d-vong-co",
            tang="D",
            chu_the=["Linh", "Hoàng Anh"],
            su_kien="Vòng cổ kim loại có khóa nhỏ được trao cho Linh.",
            xac_thuc="confirmed",
            quote="Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.",
            ly_do="Chi tiết cụ thể được nhấn mạnh.",
            clue_content="Vòng cổ kim loại có khóa nhỏ có ý nghĩa gì?",
        ),
        _item(
            client_key="d-dong-ho",
            tang="D",
            do_tin="thap",
            su_kien="Đồng hồ dây da nằm trên bàn.",
            quote="Chiếc đồng hồ dây da nằm trên bàn cạnh cửa sổ.",
            ly_do="Chi tiết chưa chắc là seed.",
            clue_content="Chiếc đồng hồ dây da có ý nghĩa gì?",
        ),
    )

    dry = client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": content, "dry_run": True},
    )
    assert dry.status_code == 200
    dry_data = dry.json()
    assert dry_data["ok"] is True
    assert dry_data["lost_fields"] == ["truong_la"]
    assert any("trường lạ" in w["message"].lower() for w in dry_data["warnings"])
    request_facts = {f["client_key"]: f for f in dry_data["request"]["facts"]}
    # Không tự nâng unknown thành confirmed; review tách khỏi xac_thuc.
    assert request_facts["c-gia-re"]["certainty"] == "unknown"
    assert request_facts["c-gia-re"]["xac_thuc"] == "unknown"
    assert request_facts["c-gia-re"]["review_status"] == "approved"
    assert request_facts["c-gia-re"]["is_clue"] is True
    assert request_facts["a-tay-nghe"]["is_clue"] is False
    assert request_facts["b-cam-ket"]["is_clue"] is False
    assert request_facts["d-dong-ho"]["is_clue"] is False
    assert request_facts["d-dong-ho"]["watch_status"] == "watching"
    # Dry-run không ghi DB.
    assert client.get(f"/api/stories/{story_id}/overview").json()["pending_clue_count"] == 0

    imported = client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": content, "dry_run": False},
    )
    assert imported.status_code == 200
    assert imported.json()["import_result"]["accepted_count"] == 5
    assert imported.json()["import_result"]["rejected_count"] == 0

    pending = _pending(client, story_id)
    # Chỉ C unknown + D độ tin cao sinh manh mối; A/B/D thấp thì không.
    assert {clue["content"] for clue in pending} == {
        "Vì sao Linh lấy giá rẻ?",
        "Vòng cổ kim loại có khóa nhỏ có ý nghĩa gì?",
    }
    assert {clue["clue_key"] for clue in pending} == {"c-gia-re", "d-vong-co"}
    assert all(clue["origin"] == "explicit_fact" for clue in pending)
    _assert_pending_invariant(client, story_id, db_file)

    conn = get_connection(db_file)
    try:
        rows = {
            str(row["client_key"]): dict(row)
            for row in conn.execute(
                "SELECT client_key, tang, thao_tac, xac_thuc, do_tin, ly_do, truoc, sau, "
                "lien_quan, nguon, nguoi_cung_cap, chu_the, certainty, review_status, "
                "is_clue, watch_status FROM facts WHERE story_id = ?",
                (story_id,),
            ).fetchall()
        }
    finally:
        conn.close()
    assert rows["b-cam-ket"]["truoc"] == "chưa có cam kết"
    assert rows["b-cam-ket"]["sau"] == "đã cam kết không làm bị thương"
    assert json.loads(rows["c-gia-re"]["chu_the"]) == ["Linh", "Hoàng Anh"]
    assert rows["c-gia-re"]["certainty"] == "unknown"
    assert rows["c-gia-re"]["review_status"] == "approved"
    assert rows["d-dong-ho"]["watch_status"] == "watching"
    assert rows["d-dong-ho"]["is_clue"] == 0


def test_broken_file_is_rejected_without_writing(tmp_path: Path) -> None:
    client, story_id, _db_file = _make_client(tmp_path)
    broken = _jsonl(
        _item(client_key="b-hong", tang="B", sau=None, do_tin="cao")
    )
    response = client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": broken, "dry_run": False},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False
    assert data["import_result"] is None
    assert data["errors"]
    assert client.get(f"/api/stories/{story_id}/overview").json()["pending_clue_count"] == 0


def test_replace_cleans_legacy_orphan_keeps_manual(tmp_path: Path) -> None:
    client, story_id, db_file = _make_client(tmp_path)
    first = _jsonl(
        _item(
            client_key="c-gia-re",
            tang="C",
            xac_thuc="unknown",
            quote="Đừng hỏi vì sao em lấy giá rẻ.",
            su_kien="Lý do giá rẻ chưa rõ.",
            clue_content="Vì sao Linh lấy giá rẻ?",
        )
    )
    assert client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": first, "dry_run": False},
    ).json()["ok"]
    assert len(_pending(client, story_id)) == 1

    chapters = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    chapter1 = client.get(f"/api/stories/{story_id}/chapters/{chapters[0]['id']}").json()
    manual = client.post(
        f"/api/stories/{story_id}/clues",
        json={
            "chapter_id": chapter1["id"],
            "paragraph_id": chapter1["paragraphs"][3]["id"],
            "content": "Đồng hồ dây da của ai?",
            "quote_text": "Chiếc đồng hồ dây da nằm trên bàn cạnh cửa sổ.",
        },
    )
    assert manual.status_code == 200
    assert manual.json()["origin"] == "manual"

    conn = get_connection(db_file)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO clues (
                    id, story_id, content, planted_chapter, status, quote_text,
                    origin, clue_key
                ) VALUES ('legacy-orphan', ?, 'Manh mối tự sinh cũ không nguồn.',
                          1, 'pending', '', 'legacy_auto', '')
                """,
                (story_id,),
            )
    finally:
        conn.close()

    replacement = _jsonl(
        _item(),
        _item(
            client_key="c-vong-co",
            tang="C",
            xac_thuc="unknown",
            quote="Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.",
            su_kien="Ý nghĩa vòng cổ chưa rõ.",
            clue_content="Vòng cổ kim loại có ý nghĩa gì?",
        ),
    )
    replaced = client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": replacement, "dry_run": False, "replace_existing": True},
    )
    assert replaced.json()["ok"] is True

    pending = _pending(client, story_id)
    contents = {clue["content"] for clue in pending}
    assert contents == {"Vòng cổ kim loại có ý nghĩa gì?", "Đồng hồ dây da của ai?"}
    assert all(clue["id"] != "legacy-orphan" for clue in pending)
    _assert_pending_invariant(client, story_id, db_file)


def test_resolution_suggestion_labels_and_batch(tmp_path: Path) -> None:
    client, story_id, _db_file = _make_client(tmp_path)
    content = _jsonl(
        _item(
            client_key="c-gia-re",
            tang="C",
            xac_thuc="unknown",
            quote="Đừng hỏi vì sao em lấy giá rẻ.",
            su_kien="Lý do giá rẻ chưa rõ.",
            clue_content="Vì sao Linh lấy giá rẻ?",
        ),
        _item(
            client_key="c-vong-co",
            tang="C",
            xac_thuc="unknown",
            quote="Hoàng Anh đưa cho Linh một chiếc vòng cổ kim loại có gắn khóa nhỏ.",
            su_kien="Ý nghĩa vòng cổ chưa rõ.",
            clue_content="Vòng cổ kim loại có khóa nhỏ có ý nghĩa gì?",
        ),
    )
    assert client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": content, "dry_run": False},
    ).json()["ok"]

    pending = {clue["clue_key"]: clue for clue in _pending(client, story_id)}
    # Cảnh quan hệ / vòng cổ xuất hiện lại / Mai-Thanh đòi gặp ở chương 2
    # không có dấu hiệu giải đáp nên không đề xuất cho vòng cổ.
    assert pending["c-vong-co"]["resolution_suggestion"] is None
    # Chương 3 có dấu hiệu giải đáp + bigram trong quote hiển thị: mention.
    mention = pending["c-gia-re"]["resolution_suggestion"]
    assert mention is not None
    assert mention["kind"] == "mention"
    assert mention["chapter_number"] == 3
    assert mention["coverage"] >= 0.5
    assert mention["overlap"] >= 3
    assert "giá rẻ" in mention["quote_text"]

    # Batch mặc định không dùng gợi ý; use_suggested cũng không dùng mention.
    clue_id = pending["c-gia-re"]["id"]
    batch = client.post(
        f"/api/stories/{story_id}/clues/batch",
        json={"clue_ids": [clue_id], "action": "resolve", "use_suggested": True},
    )
    assert batch.status_code == 200
    resolved = next(c for c in batch.json()["clues"] if c["id"] == clue_id)
    assert resolved["resolved_chapter"] != 3

    reopened = client.post(
        f"/api/stories/{story_id}/clues/batch",
        json={"clue_ids": [clue_id], "action": "reopen"},
    )
    assert reopened.status_code == 200

    # Dữ kiện resolve trỏ thẳng tới client_key của manh mối: nhãn resolve_link.
    resolve_fact = _jsonl(
        _item(
            client_key="a-giai-dap-gia-re",
            chuong=3,
            thao_tac="resolve",
            lien_quan=["c-gia-re"],
            su_kien="Linh cần tiền gấp nên lấy giá rẻ.",
            quote="Linh thú nhận khoản tiền gấp là lý do của mọi chuyện.",
            ly_do="Giải đáp trực tiếp câu hỏi giá rẻ.",
            xac_thuc="claimed",
            nguon="nhan_vat_noi",
            nguoi_cung_cap="Linh",
        )
    )
    assert client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": resolve_fact, "dry_run": False},
    ).json()["ok"]

    pending = {clue["clue_key"]: clue for clue in _pending(client, story_id)}
    suggestion = pending["c-gia-re"]["resolution_suggestion"]
    assert suggestion is not None
    assert suggestion["kind"] == "resolve_link"
    assert suggestion["chapter_number"] == 3
    assert "link resolve" in suggestion["reason"]

    batch = client.post(
        f"/api/stories/{story_id}/clues/batch",
        json={"clue_ids": [clue_id], "action": "resolve", "use_suggested": True},
    )
    resolved = next(c for c in batch.json()["clues"] if c["id"] == clue_id)
    assert resolved["status"] == "resolved"
    assert resolved["resolved_chapter"] == 3


def test_adapter_ambiguous_or_missing_quote_is_error() -> None:
    paragraphs = [
        {"chapter_number": 1, "paragraph_position": 1, "content": "Câu lặp lại ở đây."},
        {"chapter_number": 1, "paragraph_position": 2, "content": "Câu lặp lại ở đây."},
    ]
    ambiguous = adapt_jsonl_to_fact_import(
        _jsonl(_item(quote="Câu lặp lại ở đây.")), paragraphs=paragraphs
    )
    assert not ambiguous.ok
    assert any("mơ hồ" in issue.message for issue in ambiguous.errors)

    missing = adapt_jsonl_to_fact_import(
        _jsonl(_item(quote="Câu không hề tồn tại.")), paragraphs=paragraphs
    )
    assert not missing.ok
    assert any("Không tìm thấy quote" in issue.message for issue in missing.errors)


def test_pending_clue_unique_indexes(tmp_path: Path) -> None:
    client, story_id, db_file = _make_client(tmp_path)
    content = _jsonl(
        _item(
            client_key="c-gia-re",
            tang="C",
            xac_thuc="unknown",
            quote="Đừng hỏi vì sao em lấy giá rẻ.",
            su_kien="Lý do giá rẻ chưa rõ.",
            clue_content="Vì sao Linh lấy giá rẻ?",
        )
    )
    assert client.post(
        f"/api/stories/{story_id}/facts/import-jsonl",
        json={"content": content, "dry_run": False},
    ).json()["ok"]
    pending = _pending(client, story_id)
    assert len(pending) == 1

    conn = get_connection(db_file)
    try:
        indexes = {
            str(row["name"])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'clues'"
            ).fetchall()
        }
        assert "idx_clues_pending_source_fact" in indexes
        assert "idx_clues_pending_clue_key" in indexes
        with pytest.raises(sqlite3.IntegrityError):
            with conn:
                conn.execute(
                    """
                    INSERT INTO clues (
                        id, story_id, content, planted_chapter, status, quote_text,
                        source_fact_id, origin, clue_key
                    ) VALUES ('dup-clue', ?, 'Trùng nguồn?', 1, 'pending', '', ?, 'explicit_fact', 'c-gia-re')
                    """,
                    (story_id, pending[0]["source_fact_id"]),
                )
    finally:
        conn.close()
    # init_db chạy lại (migration) không vỡ và không nhân đôi manh mối.
    init_db(db_file)
    assert len(_pending(client, story_id)) == 1


def test_direct_import_rejects_layer_violations(tmp_path: Path) -> None:
    client, story_id, _db_file = _make_client(tmp_path)
    response = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={
            "facts": [
                {
                    "subject": "Linh",
                    "relation": "có tay nghề",
                    "object": "massage",
                    "tang": "A",
                    "is_clue": True,
                    "clue_content": "Vì sao Linh giỏi massage?",
                    "evidence": {
                        "chapter_number": 1,
                        "paragraph_position": 1,
                        "quote_text": "Linh có tay nghề massage và bấm huyệt rất tốt.",
                    },
                },
                {
                    "subject": "Linh",
                    "relation": "cam kết",
                    "object": "không làm bị thương",
                    "tang": "B",
                    "do_tin": "cao",
                    "evidence": {
                        "chapter_number": 2,
                        "paragraph_position": 1,
                        "quote_text": "Linh cam kết sẽ không làm Hoàng Anh bị thương",
                    },
                },
            ]
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["accepted_count"] == 0
    assert data["rejected_count"] == 2
    assert client.get(f"/api/stories/{story_id}/overview").json()["pending_clue_count"] == 0
