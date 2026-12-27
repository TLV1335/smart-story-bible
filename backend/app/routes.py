"""Định tuyến API cho Smart Story Bible."""

from __future__ import annotations

import hmac
import html
import json
import secrets

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import ValidationError

from app.auth import (
    AuthConfig,
    SESSION_COOKIE_NAME,
    create_session_token,
    extract_token_from_request,
    hash_password,
    require_authenticated,
    verify_password,
    verify_session_token,
)

from app.contradictions import (
    dismiss_contradiction,
    list_contradictions,
    run_contradiction_checks,
)
from app.backup import create_backup, export_story_facts_json, restore_uploaded_backup_to_isolated_dir
from app.consistency_p1b import (
    add_story_timeline_event,
    check_story_timeline_events,
    create_character_candidate,
    delete_fact_with_ripple,
    get_fact_ripple_impact,
    list_character_candidates,
    resolve_character_candidate,
    scan_character_candidates,
    seed_flawed_benchmark_story,
)
from app.dropbox_backup import (
    build_dropbox_auth_url,
    disconnect_dropbox,
    exchange_dropbox_code,
    get_dropbox_status,
    list_dropbox_backups,
    restore_dropbox_backup_to_test_dir,
    run_dropbox_backup,
    update_dropbox_schedule,
)
from app.export_and_versions import (
    create_story_snapshot,
    diff_story_snapshot,
    export_story_bundle,
    list_story_snapshots,
    rollback_story_snapshot,
)
from app.story_health import (
    add_thread_entry,
    create_quick_note,
    create_story_thread,
    delete_quick_note,
    get_chapter_summary_card,
    get_plot_grid,
    get_story_health_dashboard,
    get_thread_brief_reports,
    list_quick_notes,
    update_clue_due_chapter,
)
from app.system_settings import (
    get_system_settings,
    move_storage_directory,
    persist_auth_credentials,
    update_system_settings,
)
from app.db import get_connection
from app.living_profiles import (
    list_character_snapshots,
    list_versioned_summaries,
    save_versioned_summary,
    upsert_character_snapshot,
)
from app.network import (
    analyze_character_network,
    save_network_edge_override,
    save_network_positions,
)
from app.qa import answer_question, get_qa_suggestions
from app.worldbuilding import (
    apply_genre_template,
    attach_book_to_series,
    build_family_faction_graph,
    create_calendar_event,
    create_custom_field,
    create_relationship,
    create_series,
    create_series_entity,
    delete_calendar_event,
    delete_custom_field,
    delete_relationship,
    get_series_handbook,
    get_world_calendar,
    list_custom_fields,
    list_genre_templates,
    list_series,
    set_custom_field_value,
    update_world_calendar,
    upsert_series_entity_state,
)
from app.gateway_and_goals import (
    create_agent_token,
    gateway_list_chapters,
    gateway_read_chapter,
    gateway_read_snapshot,
    gateway_write_clue,
    gateway_write_edge_override,
    gateway_write_facts,
    gateway_write_knowledge,
    gateway_write_note,
    get_writing_goals,
    list_agent_logs,
    list_agent_tokens,
    log_writing_session,
    revoke_agent_token,
    record_agent_audit,
    update_writing_goals,
    verify_agent_access,
)
from app.timeline import (
    create_arc,
    create_character_location,
    create_location,
    delete_location,
    get_chapter_tree,
    get_character_avatar_path,
    get_timeline,
    review_character_location,
    save_character_avatar,
    set_character_placement,
    undo_timeline_action,
    update_character_profile,
    update_location,
)
from app.vectors import (
    EmbeddingNotReadyError,
    get_embedding_status,
    index_story_vectors,
    semantic_search_story,
)
from app.repositories import (
    add_character_knowledge,
    batch_update_clues,
    create_character,
    create_clue,
    create_story,
    delete_story,
    get_chapter_detail,
    get_chapter_queue_status,
    get_character_detail,
    get_entity_profile_at_chapter,
    get_forgotten_clues,
    get_story_overview,
    import_chapters,
    import_facts,
    list_chapters,
    list_characters,
    list_unregistered_character_mentions,
    list_foreshadowing_gaps,
    list_import_batches,
    merge_character_alias,
    rollback_import_batch,
    update_fact_inline,
    update_fact_knowledge_layers,
    update_fact_classification,
    update_fact_tier,
    upsert_secret_character_state,
    list_clues,
    list_review_queue,
    process_jsonl_fact_import,
    list_stories,
    resolve_clue,
    resume_chapter_queue,
    retry_chapter,
    review_fact,
    search_story_paragraphs,
    seed_demo_stories,
    story_exists,
    update_character_aliases,
    update_clue_threshold,
)
from app.schemas import (
    ChangePasswordRequest,
    ChangePasswordResponse,
    CharacterAliasesUpdateRequest,
    CharacterCreateRequest,
    CharacterDetailResponse,
    CharacterSecretStateItem,
    CharacterSecretStateUpsertRequest,
    CharacterListResponse,
    CharacterNetworkResponse,
    CharacterLocationCreateRequest,
    CharacterLocationEntry,
    CharacterLocationReviewRequest,
    CharacterProfileUpdateRequest,
    CharacterSnapshotItem,
    CharacterSnapshotUpsertRequest,
    CharacterSummary,
    LocationCreateRequest,
    LocationItem,
    LocationUpdateRequest,
    LoginRequest,
    AuthStatusResponse,
    StoryArcCreateRequest,
    StoryArcItem,
    TimelineQueryRequest,
    TimelineCharacterPlacementRequest,
    TimelineResponse,
    BackupRestoreFileResponse,
    CandidateCreateRequest,
    CandidateResolveRequest,
    ChapterDetailResponse,
    ChapterEntityProfileResponse,
    ChapterImportResponse,
    ChapterListResponse,
    ChapterPreviewItem,
    ChapterPreviewResponse,
    ChapterQueueStatusResponse,
    ChapterSummaryCardResponse,
    ChapterSummaryItem,
    ChapterTreeResponse,
    CharacterCandidateItem,
    DropboxAuthUrlResponse,
    DropboxBackupItem,
    DropboxExchangeRequest,
    DropboxRestoreTestRequest,
    DropboxRestoreTestResponse,
    DropboxRunResponse,
    DropboxScheduleRequest,
    DropboxStatusResponse,
    ClueBatchActionRequest,
    ClueBatchActionResponse,
    ClueCreateRequest,
    ClueDueUpdateRequest,
    ClueItem,
    ClueListResponse,
    ClueResolveRequest,
    ClueThresholdUpdateRequest,
    ContradictionAlertItem,
    ContradictionListResponse,
    DismissContradictionRequest,
    EmbeddingStatusResponse,
    FactImportRequest,
    FactImportResponse,
    JsonlFactImportRequest,
    JsonlFactImportResponse,
    FactInlineUpdateRequest,
    FactItem,
    FactKnowledgeLayersUpdateRequest,
    FactListResponse,
    FactReviewRequest,
    FactClassificationUpdateRequest,
    FactTierUpdateRequest,
    ForgottenCluesResponse,
    ForeshadowingGapResponse,
    HealthResponse,
    ImportBatchListResponse,
    ImportBatchRollbackResponse,
    KnowledgeCreateRequest,
    KnowledgeItem,
    MergeCharacterAliasRequest,
    NetworkEdgeOverrideRequest,
    NetworkPositionsUpdateRequest,
    PlotGridResponse,
    QaAnswerResponse,
    QaRequest,
    QaSuggestionsResponse,
    QuickNoteCreateRequest,
    QuickNoteItem,
    RippleImpactResponse,
    RuleBenchmarkResponse,
    VersionedSummaryCreateRequest,
    VersionedSummaryItem,
    SearchResponse,
    SemanticSearchResponse,
    StoryHealthDashboardResponse,
    StoryCreateRequest,
    StoryDeleteResponse,
    StoryListResponse,
    StoryOverview,
    StoryThreadReportsResponse,
    StorySummary,
    StorageMoveRequest,
    StorageMoveResponse,
    StorySnapshotCreateRequest,
    StorySnapshotDiffResponse,
    StorySnapshotItem,
    StorySnapshotRollbackResponse,
    StoryThreadCreateRequest,
    StoryThreadItem,
    StoryTimelineCheckResponse,
    StoryTimelineEventCreateRequest,
    StoryTimelineEventItem,
    SuspectChapterItem,
    SystemSettingsResponse,
    SystemSettingsUpdateRequest,
    ThreadEntryCreateRequest,
    ThreadEntryItem,
    VectorIndexResponse,
    CalendarEventCreateRequest,
    CustomFieldCreateRequest,
    CustomFieldTemplateApplyRequest,
    CustomFieldValueRequest,
    RelationshipCreateRequest,
    SeriesAttachBookRequest,
    SeriesCreateRequest,
    SeriesEntityCreateRequest,
    SeriesEntityStateRequest,
    WorldCalendarUpdateRequest,
    AgentGatewayNoteRequest,
    AgentTokenCreateRequest,
    WritingGoalsUpdateRequest,
    WritingLogCreateRequest,
)
from app.text_processing import (
    detect_suspect_chapters,
    extract_text_from_upload,
    parse_chapters_from_texts,
)

public_router = APIRouter(prefix="/api")
router = APIRouter(prefix="/api", dependencies=[Depends(require_authenticated)])


async def _read_uploaded_chapters(files: list[UploadFile]):
    if not files:
        raise HTTPException(status_code=400, detail="Vui lòng chọn ít nhất một tệp truyện.")
    file_texts: list[tuple[str, str]] = []
    for upload in files:
        filename = upload.filename or "chuong.txt"
        raw_bytes = await upload.read()
        try:
            text = extract_text_from_upload(filename, raw_bytes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        file_texts.append((filename, text))
    return parse_chapters_from_texts(file_texts)


@public_router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@public_router.get("/auth/status", response_model=AuthStatusResponse)
def auth_status(request: Request) -> AuthStatusResponse:
    config: AuthConfig = request.app.state.auth_config
    if not config.enabled:
        return AuthStatusResponse(auth_enabled=False, authenticated=True, username=config.username)
    token = extract_token_from_request(request)
    sub = verify_session_token(config, token)
    return AuthStatusResponse(
        auth_enabled=True,
        authenticated=bool(sub),
        username=sub,
    )


@public_router.post("/auth/login", response_model=AuthStatusResponse)
def auth_login(payload: LoginRequest, request: Request, response: Response) -> AuthStatusResponse:
    config: AuthConfig = request.app.state.auth_config
    if not config.enabled:
        return AuthStatusResponse(auth_enabled=False, authenticated=True, username=config.username)
    user_ok = hmac.compare_digest(payload.username.strip(), config.username)
    pass_ok = bool(config.password_hash) and verify_password(payload.password, config.password_hash)
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu.")
    token = create_session_token(config, config.username)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="none" if config.cookie_secure else "lax",
        secure=config.cookie_secure,
        max_age=config.ttl_seconds,
        path="/",
    )
    return AuthStatusResponse(auth_enabled=True, authenticated=True, username=config.username)


@public_router.post("/auth/logout", response_model=AuthStatusResponse)
def auth_logout(request: Request, response: Response) -> AuthStatusResponse:
    config: AuthConfig = request.app.state.auth_config
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return AuthStatusResponse(auth_enabled=config.enabled, authenticated=not config.enabled, username=None)


@router.post("/auth/change-password", response_model=ChangePasswordResponse)
def auth_change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
) -> ChangePasswordResponse:
    config: AuthConfig = request.app.state.auth_config
    new_pw = payload.new_password
    if len(new_pw) < 8:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải có ít nhất 8 ký tự.")
    if new_pw != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới và phần nhập lại không khớp.")
    if config.password_hash:
        if not payload.current_password:
            raise HTTPException(status_code=400, detail="Vui lòng nhập mật khẩu hiện tại.")
        if not verify_password(payload.current_password, config.password_hash):
            raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng.")
        if verify_password(new_pw, config.password_hash):
            raise HTTPException(status_code=400, detail="Mật khẩu mới phải khác mật khẩu hiện tại.")

    new_hash = hash_password(new_pw)
    new_secret = secrets.token_urlsafe(32)
    request.app.state.auth_config = AuthConfig(
        username=config.username,
        password_hash=new_hash,
        secret=new_secret,
        ttl_seconds=config.ttl_seconds,
        cookie_secure=config.cookie_secure,
        auth_required=config.auth_required,
    )
    persist_auth_credentials(new_hash, new_secret)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return ChangePasswordResponse(
        changed=True,
        logged_out=request.app.state.auth_config.enabled,
        message="Đã đổi mật khẩu thành công. Vui lòng đăng nhập lại bằng mật khẩu mới.",
    )


@router.get("/stories", response_model=StoryListResponse)
def get_stories(request: Request) -> StoryListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return StoryListResponse(stories=list_stories(conn))
    finally:
        conn.close()


@router.post("/stories", response_model=StorySummary)
def post_create_story(payload: StoryCreateRequest, request: Request) -> StorySummary:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_story(conn, payload.title, payload.author)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.delete("/stories/{story_id}", response_model=StoryDeleteResponse)
def remove_story(story_id: str, request: Request) -> StoryDeleteResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return delete_story(conn, story_id, db_path=request.app.state.db_path)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/overview", response_model=StoryOverview)
def read_story_overview(story_id: str, request: Request) -> StoryOverview:
    conn = get_connection(request.app.state.db_path)
    try:
        overview = get_story_overview(conn, story_id)
        if overview is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return overview
    finally:
        conn.close()


@router.post("/stories/demo-seed", response_model=StoryListResponse)
def create_demo_stories(request: Request) -> StoryListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return StoryListResponse(stories=seed_demo_stories(conn))
    finally:
        conn.close()


@router.get("/stories/{story_id}/chapters", response_model=ChapterListResponse)
def get_story_chapters(story_id: str, request: Request) -> ChapterListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return ChapterListResponse(story_id=story_id, chapters=list_chapters(conn, story_id))
    finally:
        conn.close()


@router.post("/stories/{story_id}/chapters/preview", response_model=ChapterPreviewResponse)
async def preview_story_chapters(
    story_id: str,
    request: Request,
    files: list[UploadFile] = File(...),
) -> ChapterPreviewResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
    finally:
        conn.close()

    parsed = await _read_uploaded_chapters(files)
    suspects = detect_suspect_chapters(parsed)
    return ChapterPreviewResponse(
        story_id=story_id,
        total_chapters=len(parsed),
        chapters=[
            ChapterPreviewItem(
                number=c.number,
                title=c.title,
                paragraph_count=len(c.paragraphs),
                sentence_count=c.sentence_count,
                char_count=len(c.raw_text),
            )
            for c in parsed
        ],
        suspects=[
            SuspectChapterItem(number=s.number, title=s.title, reason=s.reason) for s in suspects
        ],
    )


@router.post("/stories/{story_id}/chapters/import", response_model=ChapterImportResponse)
async def import_story_chapters(
    story_id: str,
    request: Request,
    files: list[UploadFile] = File(...),
    only_first_5: bool = Query(default=False),
) -> ChapterImportResponse:
    parsed = await _read_uploaded_chapters(files)
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return import_chapters(conn, story_id, parsed, only_first_5=only_first_5)
    finally:
        conn.close()


@router.get("/stories/{story_id}/chapters/queue-status", response_model=ChapterQueueStatusResponse)
def read_story_chapter_queue_status(story_id: str, request: Request) -> ChapterQueueStatusResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return get_chapter_queue_status(conn, story_id)
    finally:
        conn.close()


@router.post("/stories/{story_id}/chapters/resume-queue", response_model=ChapterImportResponse)
def post_resume_chapter_queue(
    story_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=300),
) -> ChapterImportResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return resume_chapter_queue(conn, story_id, limit=limit)
    finally:
        conn.close()


@router.post("/stories/{story_id}/chapters/{chapter_id}/retry", response_model=ChapterSummaryItem)
def retry_story_chapter(story_id: str, chapter_id: str, request: Request) -> ChapterSummaryItem:
    conn = get_connection(request.app.state.db_path)
    try:
        result = retry_chapter(conn, story_id, chapter_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy chương cần chạy lại.")
        return result
    finally:
        conn.close()


@router.get("/stories/{story_id}/chapters/{chapter_id}", response_model=ChapterDetailResponse)
def read_story_chapter(story_id: str, chapter_id: str, request: Request) -> ChapterDetailResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        detail = get_chapter_detail(conn, story_id, chapter_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy chương trong truyện đang chọn.")
        return detail
    finally:
        conn.close()


@router.get("/stories/{story_id}/entities/{entity_id}/profile", response_model=ChapterEntityProfileResponse)
def read_story_entity_profile(
    story_id: str,
    entity_id: str,
    request: Request,
    at_chapter: int | None = Query(default=None, ge=1),
) -> ChapterEntityProfileResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        profile = get_entity_profile_at_chapter(conn, story_id, entity_id, at_chapter=at_chapter)
        if profile is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy thực thể trong truyện đang chọn.")
        return profile
    finally:
        conn.close()


@router.get("/stories/{story_id}/search", response_model=SearchResponse)
def search_story(
    story_id: str,
    request: Request,
    q: str = Query(default="", max_length=200),
) -> SearchResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return search_story_paragraphs(conn, story_id, q)
    finally:
        conn.close()


@router.get("/stories/{story_id}/characters/unregistered")
def get_unregistered_story_characters(story_id: str, request: Request) -> dict[str, Any]:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return {
            "story_id": story_id,
            "mentions": list_unregistered_character_mentions(conn, story_id),
        }
    finally:
        conn.close()


@router.get("/stories/{story_id}/characters", response_model=CharacterListResponse)
def get_story_characters(story_id: str, request: Request) -> CharacterListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return CharacterListResponse(story_id=story_id, characters=list_characters(conn, story_id))
    finally:
        conn.close()


@router.post("/stories/{story_id}/characters", response_model=CharacterSummary)
def add_story_character(
    story_id: str,
    payload: CharacterCreateRequest,
    request: Request,
) -> CharacterSummary:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        try:
            return create_character(conn, story_id, payload.primary_name, payload.aliases)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/characters/{character_id}/aliases", response_model=CharacterSummary)
def update_story_character_aliases(
    story_id: str,
    character_id: str,
    payload: CharacterAliasesUpdateRequest,
    request: Request,
) -> CharacterSummary:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = update_character_aliases(conn, story_id, character_id, payload.aliases)
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhân vật trong truyện đang chọn.")
        return updated
    finally:
        conn.close()


@router.get("/stories/{story_id}/characters/{character_id}", response_model=CharacterDetailResponse)
def read_story_character(
    story_id: str,
    character_id: str,
    request: Request,
    at_chapter: int | None = Query(default=None, ge=1),
    include_detail: bool = Query(default=False),
) -> CharacterDetailResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        detail = get_character_detail(
            conn,
            story_id,
            character_id,
            at_chapter=at_chapter,
            include_detail=include_detail,
        )
        if detail is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhân vật trong truyện đang chọn.")
        return detail
    finally:
        conn.close()


@router.post("/stories/{story_id}/characters/{character_id}/knowledge", response_model=KnowledgeItem)
def create_story_character_knowledge(
    story_id: str,
    character_id: str,
    payload: KnowledgeCreateRequest,
    request: Request,
) -> KnowledgeItem:
    conn = get_connection(request.app.state.db_path)
    try:
        try:
            created = add_character_knowledge(
                conn,
                story_id,
                character_id,
                payload.knowledge_content,
                payload.chapter_id,
                payload.paragraph_id,
                payload.quote_text,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if created is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhân vật hoặc đoạn văn trong truyện đang chọn.")
        return created
    finally:
        conn.close()


@router.get("/stories/{story_id}/qa/suggestions", response_model=QaSuggestionsResponse)
def read_story_qa_suggestions(story_id: str, request: Request) -> QaSuggestionsResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return QaSuggestionsResponse(
            story_id=story_id, suggestions=get_qa_suggestions(conn, story_id)
        )
    finally:
        conn.close()


@router.post("/stories/{story_id}/qa", response_model=QaAnswerResponse)
def ask_story_question(
    story_id: str,
    payload: QaRequest,
    request: Request,
) -> QaAnswerResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return answer_question(conn, story_id, payload.question)
    finally:
        conn.close()


@router.get("/vectors/status", response_model=EmbeddingStatusResponse)
def read_vectors_status() -> EmbeddingStatusResponse:
    return get_embedding_status()


@router.post("/stories/{story_id}/vectors/index", response_model=VectorIndexResponse)
def build_story_vectors(story_id: str, request: Request) -> VectorIndexResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        try:
            return index_story_vectors(conn, story_id)
        except EmbeddingNotReadyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/semantic-search", response_model=SemanticSearchResponse)
def semantic_search_story_route(
    story_id: str,
    request: Request,
    q: str = Query(default="", max_length=200),
) -> SemanticSearchResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        try:
            return semantic_search_story(conn, story_id, q)
        except EmbeddingNotReadyError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/contradictions", response_model=ContradictionListResponse)
def get_story_contradictions(story_id: str, request: Request) -> ContradictionListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return ContradictionListResponse(
            story_id=story_id, alerts=list_contradictions(conn, story_id)
        )
    finally:
        conn.close()


@router.post("/stories/{story_id}/contradictions/check", response_model=ContradictionListResponse)
def check_story_contradictions(story_id: str, request: Request) -> ContradictionListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return ContradictionListResponse(
            story_id=story_id, alerts=run_contradiction_checks(conn, story_id)
        )
    finally:
        conn.close()


@router.post(
    "/stories/{story_id}/contradictions/{alert_id}/dismiss",
    response_model=ContradictionAlertItem,
)
def dismiss_story_contradiction(
    story_id: str,
    alert_id: str,
    payload: DismissContradictionRequest,
    request: Request,
) -> ContradictionAlertItem:
    conn = get_connection(request.app.state.db_path)
    try:
        try:
            updated = dismiss_contradiction(conn, story_id, alert_id, payload.reason)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy cảnh báo trong truyện đang chọn.")
        return updated
    finally:
        conn.close()


@router.get("/stories/{story_id}/clues", response_model=ClueListResponse)
def get_story_clues(
    story_id: str,
    request: Request,
    status: str | None = Query(default=None),
) -> ClueListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return ClueListResponse(story_id=story_id, clues=list_clues(conn, story_id, status))
    finally:
        conn.close()


@router.post("/stories/{story_id}/clues", response_model=ClueItem)
def add_story_clue(
    story_id: str,
    payload: ClueCreateRequest,
    request: Request,
) -> ClueItem:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        try:
            created = create_clue(
                conn,
                story_id,
                payload.chapter_id,
                payload.paragraph_id,
                payload.content,
                payload.quote_text,
                thread_id=payload.thread_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if created is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy đoạn văn trong truyện đang chọn.")
        return created
    finally:
        conn.close()


@router.post("/stories/{story_id}/clues/{clue_id}/resolve", response_model=ClueItem)
def resolve_story_clue(
    story_id: str,
    clue_id: str,
    payload: ClueResolveRequest,
    request: Request,
) -> ClueItem:
    conn = get_connection(request.app.state.db_path)
    try:
        try:
            updated = resolve_clue(conn, story_id, clue_id, payload.resolved_chapter)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy manh mối trong truyện đang chọn.")
        return updated
    finally:
        conn.close()


@router.post("/stories/{story_id}/clues/batch", response_model=ClueBatchActionResponse)
def batch_update_story_clues(
    story_id: str,
    payload: ClueBatchActionRequest,
    request: Request,
) -> ClueBatchActionResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        try:
            return batch_update_clues(
                conn,
                story_id,
                payload.clue_ids,
                payload.action,
                resolved_chapter=payload.resolved_chapter,
                due_chapter=payload.due_chapter,
                postpone_reason=payload.postpone_reason,
                use_suggested=payload.use_suggested,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/clues/forgotten", response_model=ForgottenCluesResponse)
def get_story_forgotten_clues(story_id: str, request: Request) -> ForgottenCluesResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        result = get_forgotten_clues(conn, story_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return result
    finally:
        conn.close()


@router.put("/stories/{story_id}/clues/threshold", response_model=ForgottenCluesResponse)
def update_story_clue_threshold(
    story_id: str,
    payload: ClueThresholdUpdateRequest,
    request: Request,
) -> ForgottenCluesResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        try:
            result = update_clue_threshold(conn, story_id, payload.threshold)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if result is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return result
    finally:
        conn.close()


@router.post("/stories/{story_id}/facts/import", response_model=FactImportResponse)
def import_story_facts(
    story_id: str,
    payload: FactImportRequest,
    request: Request,
) -> FactImportResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return import_facts(
            conn,
            story_id,
            payload.facts,
            payload.only_first_5_chapters,
            payload.replace_existing,
        )
    finally:
        conn.close()


@router.post("/stories/{story_id}/facts/import-file", response_model=FactImportResponse)
async def import_story_facts_file(
    story_id: str,
    request: Request,
    file: UploadFile = File(...),
    only_first_5_chapters: bool = Form(default=False),
    replace_existing: bool = Form(default=False),
) -> FactImportResponse:
    raw = await file.read()
    try:
        parsed_json = json.loads(raw.decode("utf-8-sig"))
        payload = FactImportRequest.model_validate(parsed_json)
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail="Tệp JSON dữ kiện không đúng định dạng.") from exc

    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return import_facts(
            conn,
            story_id,
            payload.facts,
            only_first_5_chapters or payload.only_first_5_chapters,
            replace_existing or payload.replace_existing,
        )
    finally:
        conn.close()


@router.post(
    "/stories/{story_id}/facts/import-jsonl", response_model=JsonlFactImportResponse
)
def import_story_facts_jsonl(
    story_id: str,
    payload: JsonlFactImportRequest,
    request: Request,
) -> JsonlFactImportResponse:
    """Nạp dữ kiện JSONL A/B/C/D qua validator cứng + adapter.

    Mặc định dry_run=True: chỉ trả lỗi/cảnh báo/trường mất và bản chuyển
    đổi, không ghi DB. File có lỗi bị từ chối kể cả khi dry_run=False.
    """
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return process_jsonl_fact_import(
            conn,
            story_id,
            payload.content,
            dry_run=payload.dry_run,
            replace_existing=payload.replace_existing,
            only_first_5_chapters=payload.only_first_5_chapters,
        )
    finally:
        conn.close()


@router.get("/stories/{story_id}/facts/review-queue", response_model=FactListResponse)
def get_story_review_queue(
    story_id: str,
    request: Request,
    status: str | None = Query(default=None),
) -> FactListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return FactListResponse(story_id=story_id, facts=list_review_queue(conn, story_id, status))
    finally:
        conn.close()


@router.post("/stories/{story_id}/facts/{fact_id}/review", response_model=FactItem)
def review_story_fact(
    story_id: str,
    fact_id: str,
    payload: FactReviewRequest,
    request: Request,
) -> FactItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = review_fact(conn, story_id, fact_id, payload.decision, payload.note)
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return updated
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/facts/{fact_id}", response_model=FactItem)
def put_story_fact_inline(
    story_id: str,
    fact_id: str,
    payload: FactInlineUpdateRequest,
    request: Request,
) -> FactItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = update_fact_inline(
            conn,
            story_id,
            fact_id,
            subject=payload.subject,
            relation=payload.relation,
            object_name=payload.object,
            certainty=payload.certainty,
            tang=payload.tang,
            clue_content=payload.clue_content,
            short_title=payload.short_title,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return updated
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/facts/{fact_id}/tier", response_model=FactItem)
def put_story_fact_tier(
    story_id: str,
    fact_id: str,
    payload: FactTierUpdateRequest,
    request: Request,
) -> FactItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = update_fact_tier(
            conn,
            story_id,
            fact_id,
            payload.fact_tier,
            pin=payload.pin,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return updated
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/facts/{fact_id}/classification", response_model=FactItem)
def put_story_fact_classification(
    story_id: str,
    fact_id: str,
    payload: FactClassificationUpdateRequest,
    request: Request,
) -> FactItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = update_fact_classification(
            conn,
            story_id,
            fact_id,
            fact_tier=payload.fact_tier,
            importance_level=payload.importance_level,
            is_clue=payload.is_clue,
            clue_content=payload.clue_content,
            clue_thread_id=payload.clue_thread_id,
            watch_status=payload.watch_status,
            linked_fact_ids=payload.linked_fact_ids,
            link_reason=payload.link_reason,
            location_name=payload.location_name,
            pin=payload.pin,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return updated
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/characters/merge-alias")
def post_merge_character_alias(
    story_id: str,
    payload: MergeCharacterAliasRequest,
    request: Request,
) -> dict[str, str]:
    conn = get_connection(request.app.state.db_path)
    try:
        res = merge_character_alias(conn, story_id, payload.alias_name, payload.target_character_id)
        if res is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy nhân vật đích trong truyện đang chọn.")
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/facts/{fact_id}/layers", response_model=FactItem)
def put_story_fact_layers(
    story_id: str,
    fact_id: str,
    payload: FactKnowledgeLayersUpdateRequest,
    request: Request,
) -> FactItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = update_fact_knowledge_layers(
            conn,
            story_id,
            fact_id,
            world_truth=payload.world_truth,
            character_knowledge_note=payload.character_knowledge_note,
            reader_seen_note=payload.reader_seen_note,
            reader_seen_chapter=payload.reader_seen_chapter,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return updated
    finally:
        conn.close()


@router.get("/stories/{story_id}/foreshadowing-gaps", response_model=ForeshadowingGapResponse)
def get_story_foreshadowing_gaps(story_id: str, request: Request) -> ForeshadowingGapResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        items = list_foreshadowing_gaps(conn, story_id)
        return ForeshadowingGapResponse(story_id=story_id, total_gaps=len(items), items=items)
    finally:
        conn.close()


@router.get("/stories/{story_id}/network", response_model=CharacterNetworkResponse)
def get_story_character_network(
    story_id: str,
    request: Request,
    at_chapter: int | None = Query(default=None, ge=1),
    include_background: bool = Query(default=False),
) -> CharacterNetworkResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return analyze_character_network(
            conn, story_id, at_chapter=at_chapter, include_background=include_background
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/network/positions")
def put_story_network_positions(
    story_id: str,
    payload: NetworkPositionsUpdateRequest,
    request: Request,
) -> dict[str, int]:
    conn = get_connection(request.app.state.db_path)
    try:
        saved = save_network_positions(
            conn,
            story_id,
            [(p.node_name, p.x, p.y) for p in payload.positions],
        )
        return {"saved": saved}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/network/edge-override")
def put_story_network_edge_override(
    story_id: str,
    payload: NetworkEdgeOverrideRequest,
    request: Request,
) -> dict[str, object]:
    conn = get_connection(request.app.state.db_path)
    try:
        return save_network_edge_override(
            conn,
            story_id,
            payload.source_name,
            payload.target_name,
            payload.short_label,
            payload.is_directed,
            payload.direction_source,
            payload.direction_target,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/export-facts")
def export_story_facts(story_id: str, request: Request) -> dict[str, object]:
    conn = get_connection(request.app.state.db_path)
    try:
        return export_story_facts_json(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/backup/run")
def run_manual_backup(request: Request) -> dict[str, str]:
    backup_dir = create_backup(request.app.state.db_path)
    return {"backup_dir": str(backup_dir)}


@router.post("/backup/restore-file", response_model=BackupRestoreFileResponse)
async def restore_backup_file(
    request: Request,
    file: UploadFile = File(...),
) -> BackupRestoreFileResponse:
    content = await file.read()
    try:
        result = restore_uploaded_backup_to_isolated_dir(
            file.filename or "backup.zip",
            content,
            active_db_path=request.app.state.db_path,
        )
        return BackupRestoreFileResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/backup/dropbox/status", response_model=DropboxStatusResponse)
def read_dropbox_status(request: Request) -> DropboxStatusResponse:
    return DropboxStatusResponse(**get_dropbox_status(request.app.state.db_path))


@router.get("/backup/dropbox/auth-url", response_model=DropboxAuthUrlResponse)
def read_dropbox_auth_url(request: Request, redirect_uri: str | None = Query(default=None)) -> DropboxAuthUrlResponse:
    try:
        resolved_redirect = redirect_uri
        if resolved_redirect is None:
            resolved_redirect = str(request.url_for("dropbox_oauth_callback"))
        return DropboxAuthUrlResponse(**build_dropbox_auth_url(redirect_uri=resolved_redirect))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/settings", response_model=SystemSettingsResponse)
def read_system_settings(request: Request) -> SystemSettingsResponse:
    return SystemSettingsResponse(**get_system_settings(request.app))


@router.put("/settings", response_model=SystemSettingsResponse)
def save_system_settings(payload: SystemSettingsUpdateRequest, request: Request) -> SystemSettingsResponse:
    try:
        updated = update_system_settings(
            request.app,
            server_port=payload.server_port,
            tunnel_url=payload.tunnel_url,
            local_backup_interval_minutes=payload.local_backup_interval_minutes,
            default_clue_threshold=payload.default_clue_threshold,
            autostart_enabled=payload.autostart_enabled,
            omniroute_enabled=payload.omniroute_enabled,
        )
        return SystemSettingsResponse(**updated)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@public_router.get("/backup/dropbox/callback", name="dropbox_oauth_callback", response_class=HTMLResponse)
def dropbox_oauth_callback(
    request: Request,
    code: str = Query(default=""),
    state: str = Query(default=""),
    error: str = Query(default=""),
) -> HTMLResponse:
    if error:
        safe_err = html.escape(error)
        return HTMLResponse(
            f"<html><body><h3>Kết nối Dropbox bị hủy: {safe_err}</h3>"
            "<p>Bạn có thể đóng cửa sổ này.</p></body></html>",
            status_code=400,
        )
    if not code or not state:
        return HTMLResponse(
            "<html><body><h3>Thiếu mã xác thực Dropbox.</h3></body></html>",
            status_code=400,
        )
    try:
        exchange_dropbox_code(request.app.state.db_path, code=code, state=state)
    except (ValueError, RuntimeError) as exc:
        safe_msg = html.escape(str(exc))
        return HTMLResponse(
            f"<html><body><h3>Không kết nối được Dropbox: {safe_msg}</h3></body></html>",
            status_code=400,
        )
    return HTMLResponse(
        "<html><body><h3>Đã kết nối Dropbox thành công!</h3>"
        "<p>Bạn có thể đóng cửa sổ này và quay lại Smart Story Bible.</p>"
        "<script>if (window.opener) { window.opener.postMessage({ type: 'ssb-dropbox-connected' }, '*'); window.close(); }</script>"
        "</body></html>"
    )


@router.post("/backup/dropbox/exchange", response_model=DropboxStatusResponse)
def post_dropbox_exchange(payload: DropboxExchangeRequest, request: Request) -> DropboxStatusResponse:
    try:
        return DropboxStatusResponse(**exchange_dropbox_code(request.app.state.db_path, payload.code, payload.state))
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/backup/dropbox/disconnect", response_model=DropboxStatusResponse)
def post_dropbox_disconnect(request: Request) -> DropboxStatusResponse:
    return DropboxStatusResponse(**disconnect_dropbox(request.app.state.db_path))


@router.post("/backup/dropbox/run", response_model=DropboxRunResponse)
def post_dropbox_run(request: Request) -> DropboxRunResponse:
    try:
        return DropboxRunResponse(**run_dropbox_backup(request.app.state.db_path))
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/backup/dropbox/list", response_model=list[DropboxBackupItem])
def get_dropbox_backup_list(request: Request) -> list[DropboxBackupItem]:
    try:
        return [DropboxBackupItem(**item) for item in list_dropbox_backups(request.app.state.db_path)]
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/backup/dropbox/restore-test", response_model=DropboxRestoreTestResponse)
def post_dropbox_restore_test(payload: DropboxRestoreTestRequest, request: Request) -> DropboxRestoreTestResponse:
    try:
        return DropboxRestoreTestResponse(
            **restore_dropbox_backup_to_test_dir(request.app.state.db_path, payload.dropbox_path)
        )
    except (ValueError, RuntimeError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/backup/dropbox/schedule", response_model=DropboxStatusResponse)
def post_dropbox_schedule(payload: DropboxScheduleRequest, request: Request) -> DropboxStatusResponse:
    try:
        return DropboxStatusResponse(**update_dropbox_schedule(request.app.state.db_path, payload.interval_minutes))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/settings/storage-path", response_model=StorageMoveResponse)
def post_move_storage_path(payload: StorageMoveRequest, request: Request) -> StorageMoveResponse:
    try:
        moved = move_storage_directory(request.app, payload.new_dir, confirm_move=payload.confirm_move)
        return StorageMoveResponse(**moved)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/stories/{story_id}/import-batches", response_model=ImportBatchListResponse)
def read_story_import_batches(story_id: str, request: Request) -> ImportBatchListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return ImportBatchListResponse(story_id=story_id, batches=list_import_batches(conn, story_id))
    finally:
        conn.close()


@router.get("/stories/{story_id}/export")
def download_story_export(
    story_id: str,
    request: Request,
    format: str = Query(default="md", pattern="^(md|docx)$"),
) -> Response:
    conn = get_connection(request.app.state.db_path)
    try:
        content, media_type, filename = export_story_bundle(conn, story_id, fmt=format)
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/facts/{fact_id}/ripple-impact", response_model=RippleImpactResponse)
def read_fact_ripple_impact(story_id: str, fact_id: str, request: Request) -> RippleImpactResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        res = get_fact_ripple_impact(conn, story_id, fact_id)
        if res is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return res
    finally:
        conn.close()


@router.get("/stories/{story_id}/snapshots", response_model=list[StorySnapshotItem])
def read_story_snapshots(story_id: str, request: Request) -> list[StorySnapshotItem]:
    conn = get_connection(request.app.state.db_path)
    try:
        return list_story_snapshots(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/snapshots", response_model=StorySnapshotItem)
def post_story_snapshot(
    story_id: str,
    payload: StorySnapshotCreateRequest,
    request: Request,
) -> StorySnapshotItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_story_snapshot(conn, story_id, payload.label)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/snapshots/{snapshot_id}/diff", response_model=StorySnapshotDiffResponse)
def read_story_snapshot_diff(story_id: str, snapshot_id: str, request: Request) -> StorySnapshotDiffResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        diff = diff_story_snapshot(conn, story_id, snapshot_id)
        if diff is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy phiên bản đã chụp.")
        return diff
    finally:
        conn.close()


@router.post("/stories/{story_id}/snapshots/{snapshot_id}/rollback", response_model=StorySnapshotRollbackResponse)
def post_rollback_story_snapshot(
    story_id: str,
    snapshot_id: str,
    request: Request,
) -> StorySnapshotRollbackResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        res = rollback_story_snapshot(conn, story_id, snapshot_id)
        if res is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy phiên bản đã chụp.")
        return res
    finally:
        conn.close()


@router.put("/stories/{story_id}/clues/{clue_id}/due", response_model=ClueItem)
def put_story_clue_due(
    story_id: str,
    clue_id: str,
    payload: ClueDueUpdateRequest,
    request: Request,
) -> ClueItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = update_clue_due_chapter(
            conn, story_id, clue_id, due_chapter=payload.due_chapter, postpone_reason=payload.postpone_reason
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy manh mối trong truyện đang chọn.")
        return updated
    finally:
        conn.close()


@router.delete("/stories/{story_id}/facts/{fact_id}", response_model=RippleImpactResponse)
def delete_story_fact(story_id: str, fact_id: str, request: Request) -> RippleImpactResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        res = delete_fact_with_ripple(conn, story_id, fact_id)
        if res is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy dữ kiện trong truyện đang chọn.")
        return res
    finally:
        conn.close()


@router.get("/stories/{story_id}/plot-grid", response_model=PlotGridResponse)
def read_story_plot_grid(story_id: str, request: Request) -> PlotGridResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return get_plot_grid(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/seed-flawed-benchmark", response_model=RuleBenchmarkResponse)
def post_seed_flawed_benchmark(request: Request) -> RuleBenchmarkResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return seed_flawed_benchmark_story(conn)
    finally:
        conn.close()


@router.get("/stories/{story_id}/character-candidates", response_model=list[CharacterCandidateItem])
def read_character_candidates(story_id: str, request: Request) -> list[CharacterCandidateItem]:
    conn = get_connection(request.app.state.db_path)
    try:
        return list_character_candidates(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/import-batches/{batch_id}/rollback", response_model=ImportBatchRollbackResponse)
def post_rollback_import_batch(story_id: str, batch_id: str, request: Request) -> ImportBatchRollbackResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        res = rollback_import_batch(conn, story_id, batch_id)
        if res is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy lô nhập trong truyện đang chọn.")
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/character-candidates", response_model=CharacterCandidateItem)
def post_character_candidate(
    story_id: str,
    payload: CandidateCreateRequest,
    request: Request,
) -> CharacterCandidateItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_character_candidate(
            conn,
            story_id,
            candidate_name=payload.candidate_name,
            chapter_number=payload.chapter_number,
            paragraph_id=payload.paragraph_id,
            quote_text=payload.quote_text,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/character-candidates/scan", response_model=list[CharacterCandidateItem])
def post_scan_character_candidates(story_id: str, request: Request) -> list[CharacterCandidateItem]:
    conn = get_connection(request.app.state.db_path)
    try:
        return scan_character_candidates(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/character-candidates/{candidate_id}/resolve", response_model=CharacterCandidateItem)
def post_resolve_character_candidate(
    story_id: str,
    candidate_id: str,
    payload: CandidateResolveRequest,
    request: Request,
) -> CharacterCandidateItem:
    conn = get_connection(request.app.state.db_path)
    try:
        res = resolve_character_candidate(
            conn,
            story_id,
            candidate_id,
            decision=payload.decision,
            target_character_id=payload.target_character_id,
        )
        if res is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy ứng viên nhân vật.")
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/threads", response_model=StoryThreadItem)
def post_story_thread(story_id: str, payload: StoryThreadCreateRequest, request: Request) -> StoryThreadItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_story_thread(conn, story_id, payload.name, payload.color)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/timeline-events", response_model=StoryTimelineCheckResponse)
def read_story_timeline_events(story_id: str, request: Request) -> StoryTimelineCheckResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return check_story_timeline_events(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/threads/{thread_id}/entries", response_model=ThreadEntryItem)
def post_story_thread_entry(
    story_id: str,
    thread_id: str,
    payload: ThreadEntryCreateRequest,
    request: Request,
) -> ThreadEntryItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return add_thread_entry(
            conn, story_id, thread_id, chapter_number=payload.chapter_number, summary=payload.summary, fact_id=payload.fact_id
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/chapters/{chapter_id}/summary-card", response_model=ChapterSummaryCardResponse)
def read_chapter_summary_card(story_id: str, chapter_id: str, request: Request) -> ChapterSummaryCardResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        card = get_chapter_summary_card(conn, story_id, chapter_id)
        if card is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy chương trong truyện đang chọn.")
        return card
    finally:
        conn.close()


@router.get("/stories/{story_id}/quick-notes", response_model=list[QuickNoteItem])
def read_story_quick_notes(story_id: str, request: Request) -> list[QuickNoteItem]:
    conn = get_connection(request.app.state.db_path)
    try:
        return list_quick_notes(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/quick-notes", response_model=QuickNoteItem)
def post_story_quick_note(story_id: str, payload: QuickNoteCreateRequest, request: Request) -> QuickNoteItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_quick_note(
            conn, story_id, content=payload.content, chapter_id=payload.chapter_id, paragraph_id=payload.paragraph_id
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.delete("/stories/{story_id}/quick-notes/{note_id}")
def delete_story_quick_note(story_id: str, note_id: str, request: Request) -> dict[str, bool]:
    conn = get_connection(request.app.state.db_path)
    try:
        if not delete_quick_note(conn, story_id, note_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy ghi chú.")
        return {"deleted": True}
    finally:
        conn.close()


@router.get("/stories/{story_id}/health-dashboard", response_model=StoryHealthDashboardResponse)
def read_story_health_dashboard(story_id: str, request: Request) -> StoryHealthDashboardResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return get_story_health_dashboard(conn, story_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/thread-reports", response_model=StoryThreadReportsResponse)
def get_story_thread_reports_route(story_id: str, request: Request) -> StoryThreadReportsResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return get_thread_brief_reports(conn, story_id)
    finally:
        conn.close()


@router.post("/stories/{story_id}/timeline-events", response_model=StoryTimelineEventItem)
def post_story_timeline_event(
    story_id: str,
    payload: StoryTimelineEventCreateRequest,
    request: Request,
) -> StoryTimelineEventItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return add_story_timeline_event(
            conn,
            story_id,
            chapter_number=payload.chapter_number,
            story_day=payload.story_day,
            time_label=payload.time_label,
            character_name=payload.character_name,
            location_name=payload.location_name,
            is_flashback=payload.is_flashback,
            birth_day=payload.birth_day,
            quote_text=payload.quote_text,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/chapter-tree", response_model=ChapterTreeResponse)
def read_story_chapter_tree(
    story_id: str,
    request: Request,
    q: str = Query(default=""),
) -> ChapterTreeResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return get_chapter_tree(conn, story_id, q=q)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/timeline", response_model=TimelineResponse)
def get_story_timeline(
    story_id: str,
    request: Request,
    chapter: int | None = Query(default=None),
    arc_id: str | None = Query(default=None),
    faction: str = Query(default=""),
    status: str = Query(default=""),
    q: str = Query(default=""),
) -> TimelineResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return get_timeline(conn, story_id, chapter=chapter, arc_id=arc_id, faction=faction, status=status, q=q)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/timeline/query", response_model=TimelineResponse)
def query_story_timeline(
    story_id: str,
    payload: TimelineQueryRequest,
    request: Request,
) -> TimelineResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return get_timeline(
            conn,
            story_id,
            chapter=payload.chapter,
            arc_id=payload.arc_id,
            faction=payload.faction,
            status=payload.status,
            q=payload.q,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/arcs", response_model=StoryArcItem)
def add_story_arc(
    story_id: str,
    payload: StoryArcCreateRequest,
    request: Request,
) -> StoryArcItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_arc(conn, story_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/locations", response_model=LocationItem)
def add_story_location(
    story_id: str,
    payload: LocationCreateRequest,
    request: Request,
) -> LocationItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_location(conn, story_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.patch("/stories/{story_id}/locations/{location_id}", response_model=LocationItem)
def edit_story_location(
    story_id: str,
    location_id: str,
    payload: LocationUpdateRequest,
    request: Request,
) -> LocationItem:
    conn = get_connection(request.app.state.db_path)
    try:
        return update_location(conn, story_id, location_id, payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.delete("/stories/{story_id}/locations/{location_id}", response_model=TimelineResponse)
def remove_story_location(
    story_id: str,
    location_id: str,
    request: Request,
    chapter: int | None = Query(default=None),
) -> TimelineResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        delete_location(conn, story_id, location_id)
        return get_timeline(conn, story_id, chapter=chapter)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/timeline/character-placement", response_model=TimelineResponse)
def put_timeline_character_placement(
    story_id: str,
    payload: TimelineCharacterPlacementRequest,
    request: Request,
) -> TimelineResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return set_character_placement(conn, story_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/timeline/undo", response_model=TimelineResponse)
def post_timeline_undo(
    story_id: str,
    request: Request,
    chapter: int | None = Query(default=None),
) -> TimelineResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return undo_timeline_action(conn, story_id, chapter=chapter)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.patch("/stories/{story_id}/characters/{character_id}/profile")
def edit_character_profile(
    story_id: str,
    character_id: str,
    payload: CharacterProfileUpdateRequest,
    request: Request,
) -> dict[str, str]:
    conn = get_connection(request.app.state.db_path)
    try:
        update_character_profile(conn, story_id, character_id, payload)
        return {"status": "ok"}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/character-locations", response_model=CharacterLocationEntry)
def add_character_location(
    story_id: str,
    payload: CharacterLocationCreateRequest,
    request: Request,
) -> CharacterLocationEntry:
    conn = get_connection(request.app.state.db_path)
    try:
        return create_character_location(conn, story_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/character-locations/{entry_id}/review")
def review_story_character_location(
    story_id: str,
    entry_id: str,
    payload: CharacterLocationReviewRequest,
    request: Request,
) -> dict[str, str]:
    conn = get_connection(request.app.state.db_path)
    try:
        review_character_location(conn, story_id, entry_id, payload.decision)
        return {"status": "ok"}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/characters/{character_id}/avatar")
async def upload_character_avatar(
    story_id: str,
    character_id: str,
    request: Request,
    file: UploadFile = File(...),
) -> dict[str, str]:
    conn = get_connection(request.app.state.db_path)
    try:
        content = await file.read()
        avatar_url = save_character_avatar(
            conn,
            request.app.state.db_path,
            story_id,
            character_id,
            file.filename or "",
            content,
        )
        return {"avatar_url": avatar_url}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/characters/{character_id}/avatar")
def read_character_avatar(
    story_id: str,
    character_id: str,
    request: Request,
) -> FileResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        path = get_character_avatar_path(conn, request.app.state.db_path, story_id, character_id)
        return FileResponse(path)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


# --- P2-A: Series Handbook (#85), Custom Fields (#86), Family/Faction (#87), World Calendar (#88) ---


@router.get("/series")
def get_series_list(request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        return {"items": list_series(conn)}
    finally:
        conn.close()


# --- P2-B: Agent Gateway (#89) & Writing Goals (#90) ---


@router.get("/stories/{story_id}/agent-tokens")
def get_agent_tokens_route(story_id: str, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        return {"items": list_agent_tokens(conn, story_id)}
    finally:
        conn.close()


@router.post("/series")
def post_create_series(payload: SeriesCreateRequest, request: Request):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Tên bộ truyện không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        return create_series(conn, payload.title, payload.description)
    finally:
        conn.close()


@router.post("/series/{series_id}/books/{story_id}")
def post_attach_book_to_series(
    series_id: str,
    story_id: str,
    payload: SeriesAttachBookRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        result = attach_book_to_series(conn, series_id, story_id, payload.book_order)
        if not result:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ truyện hoặc tập truyện.")
        return result
    finally:
        conn.close()


@router.get("/series/{series_id}/handbook")
def get_series_handbook_route(
    series_id: str,
    request: Request,
    story_id: str | None = Query(default=None),
):
    conn = get_connection(request.app.state.db_path)
    try:
        result = get_series_handbook(conn, series_id, story_id=story_id)
        if not result:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ truyện.")
        return result
    finally:
        conn.close()


@router.post("/series/{series_id}/entities")
def post_series_entity(
    series_id: str,
    payload: SeriesEntityCreateRequest,
    request: Request,
):
    if not payload.canonical_name.strip():
        raise HTTPException(status_code=400, detail="Tên thực thể không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        result = create_series_entity(
            conn,
            series_id,
            payload.canonical_name,
            payload.entity_type,
            payload.shared_summary,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Không tìm thấy bộ truyện.")
        return result
    finally:
        conn.close()


@router.put("/series/{series_id}/entities/{entity_id}/state")
def put_series_entity_state(
    series_id: str,
    entity_id: str,
    payload: SeriesEntityStateRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        result = upsert_series_entity_state(
            conn,
            series_id,
            entity_id,
            payload.story_id,
            payload.status_label,
            payload.notes,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Không tìm thấy thực thể hoặc tập truyện.")
        return result
    finally:
        conn.close()


@router.get("/stories/{story_id}/custom-fields/templates")
def get_custom_field_templates_route(story_id: str):
    _ = story_id
    return {"items": list_genre_templates()}


@router.post("/stories/{story_id}/custom-fields/apply-template")
def post_apply_custom_field_template(
    story_id: str,
    payload: CustomFieldTemplateApplyRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        created = apply_genre_template(conn, story_id, payload.template_key)
        return {"created": created, "count": len(created)}
    finally:
        conn.close()


@router.get("/stories/{story_id}/custom-fields")
def get_custom_fields_route(
    story_id: str,
    request: Request,
    target_type: str | None = Query(default=None),
):
    conn = get_connection(request.app.state.db_path)
    try:
        return list_custom_fields(conn, story_id, target_type=target_type)
    finally:
        conn.close()


@router.post("/stories/{story_id}/custom-fields")
def post_create_custom_field(
    story_id: str,
    payload: CustomFieldCreateRequest,
    request: Request,
):
    if not payload.field_label.strip():
        raise HTTPException(status_code=400, detail="Tên trường không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        return create_custom_field(
            conn,
            story_id,
            payload.target_type,
            payload.field_label,
            payload.field_type,
            payload.options,
        )
    finally:
        conn.close()


@router.post("/stories/{story_id}/agent-tokens")
def post_create_agent_token(story_id: str, payload: AgentTokenCreateRequest, request: Request):
    if not payload.agent_name.strip():
        raise HTTPException(status_code=400, detail="Tên agent không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        return create_agent_token(
            conn,
            story_id,
            payload.agent_name,
            can_read=payload.can_read,
            can_write=payload.can_write,
            allowed_ops=payload.allowed_ops,
        )
    finally:
        conn.close()


@router.delete("/stories/{story_id}/custom-fields/{field_id}")
def delete_custom_field_route(story_id: str, field_id: str, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        deleted = delete_custom_field(conn, story_id, field_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy trường dữ liệu.")
        return {"deleted": True}
    finally:
        conn.close()


@router.post("/stories/{story_id}/agent-tokens/{token_id}/revoke")
def post_revoke_agent_token(story_id: str, token_id: str, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        if not revoke_agent_token(conn, story_id, token_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy mã truy cập agent.")
        return {"revoked": True}
    finally:
        conn.close()


@router.put("/stories/{story_id}/custom-fields/values")
def put_custom_field_value_route(
    story_id: str,
    payload: CustomFieldValueRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        result = set_custom_field_value(
            conn,
            story_id,
            payload.definition_id,
            payload.target_type,
            payload.target_id,
            payload.value_text,
        )
        if not result:
            raise HTTPException(status_code=404, detail="Không tìm thấy định nghĩa trường.")
        return result
    finally:
        conn.close()


@router.get("/stories/{story_id}/family-faction-graph")
def get_family_faction_graph_route(
    story_id: str,
    request: Request,
    category: str | None = Query(default=None),
):
    conn = get_connection(request.app.state.db_path)
    try:
        return build_family_faction_graph(conn, story_id, category=category)
    finally:
        conn.close()


@router.post("/stories/{story_id}/relationships")
def post_create_relationship(
    story_id: str,
    payload: RelationshipCreateRequest,
    request: Request,
):
    if not payload.relation_label.strip():
        raise HTTPException(status_code=400, detail="Nhãn quan hệ không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        return create_relationship(
            conn,
            story_id,
            payload.source_id,
            payload.target_id,
            payload.relation_category,
            payload.relation_label,
            payload.evidence_quote,
        )
    finally:
        conn.close()


@router.delete("/stories/{story_id}/relationships/{rel_id}")
def delete_relationship_route(story_id: str, rel_id: str, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        if not delete_relationship(conn, story_id, rel_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy quan hệ.")
        return {"deleted": True}
    finally:
        conn.close()


@router.get("/stories/{story_id}/calendar")
def get_world_calendar_route(
    story_id: str,
    request: Request,
    year_number: int = Query(default=1, ge=1),
    month_index: int = Query(default=1, ge=1),
    day_of_month: int = Query(default=1, ge=1),
):
    conn = get_connection(request.app.state.db_path)
    try:
        return get_world_calendar(
            conn,
            story_id,
            year_number=year_number,
            month_index=month_index,
            day_of_month=day_of_month,
        )
    finally:
        conn.close()


@router.put("/stories/{story_id}/calendar")
def put_world_calendar_route(
    story_id: str,
    payload: WorldCalendarUpdateRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        return update_world_calendar(
            conn,
            story_id,
            payload.era_name,
            payload.months,
            payload.days_per_month,
            payload.seasons,
            payload.moon_cycle_days,
            payload.moon_phase_names,
        )
    finally:
        conn.close()


@router.post("/stories/{story_id}/calendar/events")
def post_calendar_event_route(
    story_id: str,
    payload: CalendarEventCreateRequest,
    request: Request,
):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="Tên sự kiện không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        return create_calendar_event(
            conn,
            story_id,
            payload.title,
            payload.event_type,
            payload.month_index,
            payload.day_of_month,
            payload.year_number,
            payload.character_id,
            payload.notes,
            payload.recurring,
        )
    finally:
        conn.close()


@router.delete("/stories/{story_id}/calendar/events/{event_id}")
def delete_calendar_event_route(story_id: str, event_id: str, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        if not delete_calendar_event(conn, story_id, event_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy sự kiện lịch.")
        return {"deleted": True}
    finally:
        conn.close()


@router.get("/stories/{story_id}/agent-logs")
def get_agent_logs_route(story_id: str, request: Request, limit: int = Query(default=50, ge=1, le=200)):
    conn = get_connection(request.app.state.db_path)
    try:
        return {"items": list_agent_logs(conn, story_id, limit=limit)}
    finally:
        conn.close()


@public_router.get("/gateway/stories/{story_id}/snapshot")
def gateway_snapshot_route(
    story_id: str,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "read")
        return gateway_read_snapshot(conn, story_id, token_record)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.post("/gateway/stories/{story_id}/notes")
def gateway_write_note_route(
    story_id: str,
    payload: AgentGatewayNoteRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    if not payload.title.strip() or not payload.note_text.strip():
        raise HTTPException(status_code=400, detail="Tiêu đề và nội dung ghi chú không được để trống.")
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write")
        return gateway_write_note(
            conn,
            story_id,
            token_record,
            payload.title,
            payload.note_text,
            planted_chapter=payload.planted_chapter,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.get("/gateway/stories/{story_id}/chapters")
def gateway_list_chapters_route(
    story_id: str,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "read", required_op="read_chapters")
        return gateway_list_chapters(conn, story_id, token_record)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.get("/gateway/stories/{story_id}/chapters/{chapter_id}")
def gateway_read_chapter_route(
    story_id: str,
    chapter_id: str,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "read", required_op="read_chapters")
        return gateway_read_chapter(conn, story_id, chapter_id, token_record)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.post("/gateway/stories/{story_id}/facts")
def gateway_write_facts_route(
    story_id: str,
    payload: FactImportRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write", required_op="write_facts")
        return gateway_write_facts(
            conn, story_id, token_record, payload.facts, only_first_5_chapters=payload.only_first_5_chapters
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.post("/gateway/stories/{story_id}/clues")
def gateway_write_clue_route(
    story_id: str,
    payload: ClueCreateRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write", required_op="write_clues")
        return gateway_write_clue(
            conn,
            story_id,
            token_record,
            payload.chapter_id,
            payload.paragraph_id,
            payload.content,
            payload.quote_text,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.put("/gateway/stories/{story_id}/network/edge-override")
def gateway_write_edge_override_route(
    story_id: str,
    payload: NetworkEdgeOverrideRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write", required_op="write_profiles")
        return gateway_write_edge_override(
            conn,
            story_id,
            token_record,
            payload.source_name,
            payload.target_name,
            payload.short_label,
            payload.is_directed,
            payload.direction_source,
            payload.direction_target,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.post("/gateway/stories/{story_id}/characters/{character_id}/knowledge")
def gateway_write_knowledge_route(
    story_id: str,
    character_id: str,
    payload: KnowledgeCreateRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write", required_op="write_profiles")
        return gateway_write_knowledge(
            conn,
            story_id,
            token_record,
            character_id,
            payload.knowledge_content,
            payload.chapter_id,
            payload.paragraph_id,
            payload.quote_text,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/writing-goals")
def get_writing_goals_route(story_id: str, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        return get_writing_goals(conn, story_id)
    finally:
        conn.close()


@router.put("/stories/{story_id}/writing-goals")
def put_writing_goals_route(story_id: str, payload: WritingGoalsUpdateRequest, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        return update_writing_goals(
            conn,
            story_id,
            payload.daily_word_target,
            payload.arc_word_target,
        )
    finally:
        conn.close()


@router.post("/stories/{story_id}/writing-goals/logs")
def post_writing_log_route(story_id: str, payload: WritingLogCreateRequest, request: Request):
    conn = get_connection(request.app.state.db_path)
    try:
        return log_writing_session(
            conn,
            story_id,
            payload.words_written,
            log_date=payload.log_date,
            note=payload.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/characters/{character_id}/snapshots")
def get_character_snapshots_route(
    story_id: str,
    character_id: str,
    request: Request,
    at_chapter: int | None = Query(default=None, ge=1),
):
    conn = get_connection(request.app.state.db_path)
    try:
        items = list_character_snapshots(conn, story_id, character_id, at_chapter=at_chapter)
        return {"items": [it.model_dump() for it in items]}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/characters/{character_id}/snapshots/{chapter_number}")
def put_character_snapshot_route(
    story_id: str,
    character_id: str,
    chapter_number: int,
    payload: CharacterSnapshotUpsertRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        return upsert_character_snapshot(
            conn,
            story_id,
            character_id,
            chapter_number,
            location_name=payload.location_name,
            activity_summary=payload.activity_summary,
            relationship_status=payload.relationship_status,
            secret_note=payload.secret_note,
            quote_text=payload.quote_text,
            actor="author",
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@router.get("/stories/{story_id}/summaries")
def get_versioned_summaries_route(
    story_id: str,
    request: Request,
    scope_kind: str | None = Query(default=None),
    scope_id: str | None = Query(default=None),
):
    conn = get_connection(request.app.state.db_path)
    try:
        items = list_versioned_summaries(conn, story_id, scope_kind=scope_kind, scope_id=scope_id)
        return {"items": [it.model_dump() for it in items]}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@router.post("/stories/{story_id}/summaries")
def post_versioned_summary_route(
    story_id: str,
    payload: VersionedSummaryCreateRequest,
    request: Request,
):
    conn = get_connection(request.app.state.db_path)
    try:
        return save_versioned_summary(
            conn,
            story_id,
            payload.scope_kind,
            payload.scope_id,
            payload.summary_text,
            payload.key_points,
            payload.source_fact_ids,
            payload.quote_texts,
            generated_by="author",
            lock_author=payload.lock_author,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.post("/gateway/stories/{story_id}/summaries")
def gateway_post_versioned_summary_route(
    story_id: str,
    payload: VersionedSummaryCreateRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    token_record = None
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write", required_op="write_profiles")
        result = save_versioned_summary(
            conn,
            story_id,
            payload.scope_kind,
            payload.scope_id,
            payload.summary_text,
            payload.key_points,
            payload.source_fact_ids,
            payload.quote_texts,
            generated_by="muse",
            lock_author=False,
        )
        record_agent_audit(
            conn, story_id, token_record["agent_name"], token_record["id"],
            "write", "summary", payload.scope_id,
            "allowed" if result["saved"] else "denied",
            "Đã lưu tóm tắt." if result["saved"] else "Giữ bản tác giả đã chốt.",
        )
        return result
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        if token_record is not None:
            record_agent_audit(
                conn, story_id, token_record["agent_name"], token_record["id"],
                "write", "summary", payload.scope_id, "denied",
                "Từ chối tóm tắt vì dữ liệu hoặc bằng chứng không hợp lệ.",
            )
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@public_router.put("/gateway/stories/{story_id}/characters/{character_id}/snapshots/{chapter_number}")
def gateway_put_character_snapshot_route(
    story_id: str,
    character_id: str,
    chapter_number: int,
    payload: CharacterSnapshotUpsertRequest,
    request: Request,
    x_agent_token: str | None = Header(default=None, alias="X-Agent-Token"),
):
    conn = get_connection(request.app.state.db_path)
    token_record = None
    try:
        token_record = verify_agent_access(conn, story_id, x_agent_token, "write", required_op="write_profiles")
        result = upsert_character_snapshot(
            conn,
            story_id,
            character_id,
            chapter_number,
            location_name=payload.location_name,
            activity_summary=payload.activity_summary,
            relationship_status=payload.relationship_status,
            secret_note=payload.secret_note,
            quote_text=payload.quote_text,
            actor=f"agent:{token_record['agent_name']}",
        )
        record_agent_audit(
            conn, story_id, token_record["agent_name"], token_record["id"],
            "write", "snapshot", f"{character_id}:{chapter_number}",
            "allowed" if result["saved"] else "denied",
            "Đã lưu trạng thái nhân vật." if result["saved"] else "Giữ trạng thái tác giả đã chốt.",
        )
        return result
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (LookupError, ValueError) as exc:
        if token_record is not None:
            record_agent_audit(
                conn, story_id, token_record["agent_name"], token_record["id"],
                "write", "snapshot", f"{character_id}:{chapter_number}", "denied",
                "Từ chối trạng thái nhân vật vì dữ liệu hoặc bằng chứng không hợp lệ.",
            )
        status_code = 404 if isinstance(exc, LookupError) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    finally:
        conn.close()


@router.put("/stories/{story_id}/facts/{fact_id}/character-knowledge", response_model=CharacterSecretStateItem)
def put_secret_character_knowledge_route(
    story_id: str,
    fact_id: str,
    payload: CharacterSecretStateUpsertRequest,
    request: Request,
) -> CharacterSecretStateItem:
    conn = get_connection(request.app.state.db_path)
    try:
        updated = upsert_secret_character_state(
            conn,
            story_id,
            fact_id,
            payload.character_name,
            payload.knowledge_state,
            since_chapter=payload.since_chapter,
            note=payload.note,
            quote_text=payload.quote_text,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bí mật/dữ kiện trong truyện đang chọn.")
        return updated
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()
