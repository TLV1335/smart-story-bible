"""Kiểm thử tổng hợp cho Issue #139 (Đợt 1): phân mức dữ kiện, liên kết ngược, manh mối theo tuyến & duyệt hàng loạt."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import init_db
from app.main import create_app


def _build_20_chapter_markdown() -> str:
    blocks: list[str] = []
    for num in range(1, 21):
        if num == 1:
            body = (
                "Lâm Phong gặp Tô Mộc tại Thư viện cổ và ký minh ước bảo vệ ngọc bội cổ.\n\n"
                "Lâm Phong uống chén trà nhạt rồi thuận miệng hứa hôm sau sẽ mua bánh ngọt.\n\n"
                "Xa xa ở hành lang, người ta chỉ nhắc thoáng tên Lâm Phong."
            )
        elif num == 15:
            body = (
                "Tại quảng trường, Lâm Phong trao trả ngọc bội cổ cho Tô Mộc, minh ước hoàn thành.\n\n"
                "Lâm Phong đi dạo quanh chợ chiều."
            )
        else:
            body = (
                f"Ở chương {num}, Lâm Phong rèn luyện tâm pháp và trao đổi tin tức với Tô Mộc.\n\n"
                f"Buổi trưa chương {num}, Lâm Phong ăn cơm bình thường ở quán trọ."
            )
        blocks.append(f"# Chương {num}: Diễn biến {num}\n\n{body}")
    return "\n\n".join(blocks)


def test_issue_139_20_chapters_tiers_pin_backlinks_and_clues_batch(tmp_path: Path) -> None:
    db_file = tmp_path / "issue139.sqlite3"
    init_db(db_file)
    app = create_app(db_path=db_file)
    client = TestClient(app)

    assert (
        client.post(
            "/api/stories",
            json={"title": "Truyện mô phỏng 20 chương", "author": "Tác giả mẫu"},
        ).status_code
        == 200
    )
    stories = client.get("/api/stories").json()["stories"]
    story_id = stories[0]["id"]

    md_text = _build_20_chapter_markdown()
    imp_ch = client.post(
        f"/api/stories/{story_id}/chapters/import",
        files=[("files", ("truyen20.md", md_text.encode("utf-8"), "text/markdown"))],
    )
    assert imp_ch.status_code == 200
    assert imp_ch.json()["imported_chapters"] == 20

    assert (
        client.post(
            f"/api/stories/{story_id}/characters",
            json={"primary_name": "Lâm Phong", "aliases": []},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/stories/{story_id}/characters",
            json={"primary_name": "Tô Mộc", "aliases": []},
        ).status_code
        == 200
    )

    chaps = client.get(f"/api/stories/{story_id}/chapters").json()["chapters"]
    assert len(chaps) == 20
    ch1_detail = client.get(f"/api/stories/{story_id}/chapters/{chaps[0]['id']}").json()
    ch15_detail = client.get(f"/api/stories/{story_id}/chapters/{chaps[14]['id']}").json()

    # Tạo 1 dữ kiện cốt lõi (ch.1), 1 dữ kiện mốc (ch.15), và 20 dữ kiện vụn chi tiết chương
    facts_payload = [
        {
            "subject": "Lâm Phong",
            "relation": "ký minh ước",
            "object": "Tô Mộc",
            "start_chapter": 1,
            "certainty": "confirmed",
            "fact_tier": "core",
            "evidence": {
                "chapter_number": 1,
                "paragraph_position": 1,
                "quote_text": ch1_detail["paragraphs"][0]["content"],
            },
        },
        {
            "subject": "Lâm Phong",
            "relation": "trao trả ngọc bội cổ",
            "object": "Tô Mộc",
            "start_chapter": 15,
            "certainty": "confirmed",
            "fact_tier": "milestone",
            "evidence": {
                "chapter_number": 15,
                "paragraph_position": 1,
                "quote_text": ch15_detail["paragraphs"][0]["content"],
            },
        },
        {
            "subject": "Lâm Phong",
            "relation": "thuận miệng hứa mua bánh ngọt",
            "object": "",
            "start_chapter": 1,
            "certainty": "confirmed",
            "fact_tier": "detail",
            "evidence": {
                "chapter_number": 1,
                "paragraph_position": 2,
                "quote_text": ch1_detail["paragraphs"][1]["content"],
            },
        },
    ]
    for num in range(2, 21):
        cd = client.get(f"/api/stories/{story_id}/chapters/{chaps[num - 1]['id']}").json()
        facts_payload.append(
            {
                "subject": "Lâm Phong",
                "relation": f"ăn cơm ở quán trọ chương {num}",
                "object": "",
                "start_chapter": num,
                "certainty": "confirmed",
                "fact_tier": "detail",
                "evidence": {
                    "chapter_number": num,
                    "paragraph_position": 2,
                    "quote_text": cd["paragraphs"][1]["content"],
                },
            }
        )

    imp_facts = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={"facts": facts_payload},
    )
    assert imp_facts.status_code == 200
    assert imp_facts.json()["accepted_count"] == 22

    # 1A: Chuyện vụn 1 chương không lên tổng quan/sơ đồ/manh mối nhưng vẫn thấy trong chương
    overview = client.get(f"/api/stories/{story_id}/overview").json()
    assert overview["pending_clue_count"] == 0

    net = client.get(f"/api/stories/{story_id}/network").json()
    edge_relations = [s["relation"] for e in net["edges"] for s in e["steps"]]
    assert "ký minh ước" in edge_relations
    assert "trao trả ngọc bội cổ" in edge_relations
    assert all("bánh ngọt" not in rel and "ăn cơm" not in rel for rel in edge_relations)

    chars = client.get(f"/api/stories/{story_id}/characters").json()["characters"]
    lam_id = next(c["id"] for c in chars if c["primary_name"] == "Lâm Phong")

    char_front = client.get(f"/api/stories/{story_id}/characters/{lam_id}").json()
    assert {f["fact_tier"] for f in char_front["facts"]} == {"core", "milestone"}
    assert len(char_front["facts"]) == 2

    char_with_detail = client.get(
        f"/api/stories/{story_id}/characters/{lam_id}",
        params={"include_detail": "true"},
    ).json()
    assert len(char_with_detail["facts"]) == 22

    ch1_after = client.get(f"/api/stories/{story_id}/chapters/{chaps[0]['id']}").json()
    assert any(f["fact_tier"] == "detail" for f in ch1_after["facts"])

    # Ghim mức ghi đè và nạp lại không bị mất ghim
    core_fact_id = next(f["id"] for f in char_front["facts"] if f["fact_tier"] == "core")
    pin_res = client.put(
        f"/api/stories/{story_id}/facts/{core_fact_id}/tier",
        json={"fact_tier": "milestone", "pin": True},
    )
    assert pin_res.status_code == 200
    assert pin_res.json()["fact_tier"] == "milestone"
    assert pin_res.json()["is_tier_pinned"] is True

    # Nạp lại dữ kiện với replace_existing=True và Muse thử đổi về detail
    reimp_payload = [
        {**facts_payload[0], "fact_tier": "detail"},
        facts_payload[1],
    ]
    reimp = client.post(
        f"/api/stories/{story_id}/facts/import",
        json={"facts": reimp_payload, "replace_existing": True},
    )
    assert reimp.status_code == 200
    char_after_reimp = client.get(f"/api/stories/{story_id}/characters/{lam_id}").json()
    pinned_fact = next(f for f in char_after_reimp["facts"] if f["id"] == core_fact_id)
    assert pinned_fact["fact_tier"] == "milestone"
    assert pinned_fact["is_tier_pinned"] is True

    # 1B: Liên kết ngược phân biệt is_important
    backlinks = char_after_reimp["backlinks"]
    assert len(backlinks) > 0
    assert any(b["is_important"] is True for b in backlinks)
    assert any(b["presence_type"] == "mentioned_only" and b["is_important"] is False for b in backlinks)

    # 1C: Manh mối gom theo tuyến + đề xuất đã trả kèm bằng chứng + duyệt hàng loạt
    t1 = client.post(
        f"/api/stories/{story_id}/threads",
        json={"name": "Tuyến ngọc bội", "color": "#2563eb"},
    ).json()
    t2 = client.post(
        f"/api/stories/{story_id}/threads",
        json={"name": "Tuyến bí mật", "color": "#dc2626"},
    ).json()

    clue_resolved_suggest = client.post(
        f"/api/stories/{story_id}/clues",
        json={
            "chapter_id": chaps[0]["id"],
            "paragraph_id": ch1_detail["paragraphs"][0]["id"],
            "content": "Minh ước bảo vệ ngọc bội cổ với Tô Mộc",
            "quote_text": ch1_detail["paragraphs"][0]["content"],
            "thread_id": t1["id"],
        },
    )
    assert clue_resolved_suggest.status_code == 200
    clue1_id = clue_resolved_suggest.json()["id"]

    # Tạo thêm 22 manh mối trên tuyến 2 để kiểm tra >20 manh mối
    extra_clue_ids: list[str] = []
    for idx in range(2, 20):
        cd = client.get(f"/api/stories/{story_id}/chapters/{chaps[idx]['id']}").json()
        res = client.post(
            f"/api/stories/{story_id}/clues",
            json={
                "chapter_id": cd["id"],
                "paragraph_id": cd["paragraphs"][0]["id"],
                "content": f"Dấu vết ẩn chương {idx + 1}",
                "quote_text": cd["paragraphs"][0]["content"],
                "thread_id": t2["id"],
            },
        )
        assert res.status_code == 200
        extra_clue_ids.append(res.json()["id"])

    clues_list = client.get(f"/api/stories/{story_id}/clues").json()["clues"]
    c1 = next(c for c in clues_list if c["id"] == clue1_id)
    assert c1["thread_name"] == "Tuyến ngọc bội"
    assert c1["status"] == "pending"
    assert c1["resolution_suggestion"] is not None
    assert c1["resolution_suggestion"]["chapter_number"] == 15
    assert "ngọc bội cổ" in c1["resolution_suggestion"]["quote_text"]
    # Đây chỉ là gợi ý nhắc lại (mention), không phải link resolve tường minh.
    assert c1["resolution_suggestion"]["kind"] == "mention"

    # Duyệt hàng loạt không tự dùng chương của gợi ý mention; chỉ link
    # resolve mới được use_suggested (luật P0 chống duyệt nhầm).
    batch_resolve = client.post(
        f"/api/stories/{story_id}/clues/batch",
        json={"clue_ids": [clue1_id], "action": "resolve", "use_suggested": True},
    )
    assert batch_resolve.status_code == 200
    assert batch_resolve.json()["updated_count"] == 1
    c1_after = next(c for c in batch_resolve.json()["clues"] if c["id"] == clue1_id)
    assert c1_after["status"] == "resolved"
    assert c1_after["resolved_chapter"] != 15

    batch_postpone = client.post(
        f"/api/stories/{story_id}/clues/batch",
        json={"clue_ids": extra_clue_ids[:3], "action": "postpone", "postpone_reason": "Để hồi sau"},
    )
    assert batch_postpone.status_code == 200
    assert batch_postpone.json()["updated_count"] == 3
    postponed = [c for c in batch_postpone.json()["clues"] if c["id"] in extra_clue_ids[:3]]
    assert all(c["lifecycle_state"] == "postponed" for c in postponed)
