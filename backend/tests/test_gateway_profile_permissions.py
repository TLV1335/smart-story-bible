"""Exercise the actual gateway handlers with an isolated database."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.db import get_connection, init_db
from app.gateway_and_goals import create_agent_token, list_agent_logs, revoke_agent_token
from app.repositories import seed_demo_stories
from app.routes import gateway_post_versioned_summary_route, gateway_put_character_snapshot_route
from app.schemas import CharacterSnapshotUpsertRequest, VersionedSummaryCreateRequest


@pytest.mark.parametrize("operation", ["summary", "snapshot"])
@pytest.mark.parametrize("access", ["restricted", "profiles", "legacy", "read_only", "revoked", "other_story"])
def test_profile_gateway_permissions_and_audit(tmp_path, operation, access):
    db_path = tmp_path / "gateway.sqlite3"
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        seed_demo_stories(conn)
        story_id = "mau-giang-ho"
        character_id = conn.execute(
            "SELECT id FROM entities WHERE story_id = ? AND kind = 'character' LIMIT 1",
            (story_id,),
        ).fetchone()["id"]
        quote = conn.execute(
            "SELECT p.content FROM paragraphs p JOIN chapters c ON c.id = p.chapter_id "
            "WHERE p.story_id = ? AND c.number = 1 LIMIT 1", (story_id,),
        ).fetchone()["content"]
        token_story = story_id
        if access == "other_story":
            token_story = conn.execute("SELECT id FROM stories WHERE id != ? LIMIT 1", (story_id,)).fetchone()["id"]
        ops = [] if access == "legacy" else ["write_profiles"]
        if access == "restricted":
            ops = ["read_chapters", "write_facts"]
        token = create_agent_token(conn, token_story, "Test agent", True, access != "read_only", ops)
        if access == "revoked":
            revoke_agent_token(conn, token_story, token["id"])
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(db_path=db_path)))
        def call():
            if operation == "summary":
                return gateway_post_versioned_summary_route(
                    story_id, VersionedSummaryCreateRequest(
                        scope_kind="story", scope_id=story_id, summary_text="Tóm tắt mẫu", quote_texts=[quote]
                    ), request, token["raw_token"],
                )
            return gateway_put_character_snapshot_route(
                story_id, character_id, 1,
                CharacterSnapshotUpsertRequest(quote_text=quote, activity_summary="Trạng thái mẫu"),
                request, token["raw_token"],
            )
        if access in {"profiles", "legacy"}:
            result = call()
            assert result["saved"] is True
            logs = list_agent_logs(conn, story_id)
            assert any(log["token_id"] == token["id"] and log["resource_type"] == operation
                       and log["status"] == "allowed" for log in logs)
        else:
            with pytest.raises(HTTPException) as error:
                call()
            assert error.value.status_code == 403
            assert conn.execute("SELECT COUNT(*) FROM story_summaries").fetchone()[0] == 0
            assert conn.execute("SELECT COUNT(*) FROM character_chapter_snapshots").fetchone()[0] == 0
            assert any(log["status"] == "denied" for log in list_agent_logs(conn, token_story))
    finally:
        conn.close()


@pytest.mark.parametrize("operation", ["summary", "snapshot"])
def test_profile_gateway_preserves_author_lock_and_rejects_bad_evidence(tmp_path, operation):
    from app.living_profiles import save_versioned_summary, upsert_character_snapshot

    db_path = tmp_path / "locked.sqlite3"
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        seed_demo_stories(conn)
        story_id = "mau-giang-ho"
        character_id = conn.execute(
            "SELECT id FROM entities WHERE story_id = ? AND kind = 'character' LIMIT 1",
            (story_id,),
        ).fetchone()["id"]
        quote = conn.execute(
            "SELECT p.content FROM paragraphs p JOIN chapters c ON c.id = p.chapter_id "
            "WHERE p.story_id = ? AND c.number = 1 LIMIT 1", (story_id,),
        ).fetchone()["content"]
        token = create_agent_token(conn, story_id, "Muse", True, True, ["write_profiles"])
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(db_path=db_path)))

        def call(evidence):
            if operation == "summary":
                return gateway_post_versioned_summary_route(
                    story_id, VersionedSummaryCreateRequest(
                        scope_kind="story", scope_id=story_id, summary_text="Đề xuất mới",
                        quote_texts=[evidence],
                    ), request, token["raw_token"],
                )
            return gateway_put_character_snapshot_route(
                story_id, character_id, 1,
                CharacterSnapshotUpsertRequest(quote_text=evidence, activity_summary="Đề xuất mới"),
                request, token["raw_token"],
            )

        with pytest.raises(HTTPException) as error:
            call("Câu không có trong truyện.")
        assert error.value.status_code == 400
        assert conn.execute("SELECT COUNT(*) FROM story_summaries").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM character_chapter_snapshots").fetchone()[0] == 0

        if operation == "summary":
            save_versioned_summary(conn, story_id, "story", story_id, "Tác giả đã chốt", [], [], [])
        else:
            upsert_character_snapshot(conn, story_id, character_id, 1,
                                      activity_summary="Tác giả đã chốt", quote_text=quote)
        result = call(quote)
        assert result["saved"] is False
        assert result["author_locked"] is True
        log = next(log for log in list_agent_logs(conn, story_id)
                   if log["resource_type"] == operation)
        assert log["status"] == "denied"
        if operation == "summary":
            assert conn.execute("SELECT summary_text FROM story_summaries").fetchone()[0] == "Tác giả đã chốt"
        else:
            assert conn.execute("SELECT activity_summary FROM character_chapter_snapshots").fetchone()[0] == "Tác giả đã chốt"
    finally:
        conn.close()
