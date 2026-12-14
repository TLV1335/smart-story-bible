"""Định tuyến API cho Smart Story Bible."""

from __future__ import annotations

import hmac
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError

from app.auth import (
    AuthConfig,
    SESSION_COOKIE_NAME,
    create_session_token,
    extract_token_from_request,
    require_authenticated,
    verify_password,
    verify_session_token,
)

from app.contradictions import (
    dismiss_contradiction,
    list_contradictions,
    run_contradiction_checks,
)
from app.backup import create_backup, export_story_facts_json
from app.db import get_connection
from app.network import analyze_character_network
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
from app.timeline import (
    create_arc,
    create_character_location,
    create_location,
    get_chapter_tree,
    get_character_avatar_path,
    get_timeline,
    review_character_location,
    save_character_avatar,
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
    create_character,
    create_clue,
    get_chapter_detail,
    get_character_detail,
    get_forgotten_clues,
    get_story_overview,
    import_chapters,
    import_facts,
    list_chapters,
    list_characters,
    list_clues,
    list_review_queue,
    list_stories,
    resolve_clue,
    retry_chapter,
    review_fact,
    search_story_paragraphs,
    seed_demo_stories,
    story_exists,
    update_character_aliases,
    update_clue_threshold,
)
from app.schemas import (
    CharacterAliasesUpdateRequest,
    CharacterCreateRequest,
    CharacterDetailResponse,
    CharacterListResponse,
    CharacterNetworkResponse,
    CharacterLocationCreateRequest,
    CharacterLocationEntry,
    CharacterLocationReviewRequest,
    CharacterProfileUpdateRequest,
    CharacterSummary,
    LocationCreateRequest,
    LocationItem,
    LocationUpdateRequest,
    LoginRequest,
    AuthStatusResponse,
    StoryArcCreateRequest,
    StoryArcItem,
    TimelineQueryRequest,
    TimelineResponse,
    ChapterDetailResponse,
    ChapterImportResponse,
    ChapterListResponse,
    ChapterPreviewItem,
    ChapterPreviewResponse,
    ChapterSummaryItem,
    ChapterTreeResponse,
    ClueCreateRequest,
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
    FactItem,
    FactListResponse,
    FactReviewRequest,
    ForgottenCluesResponse,
    HealthResponse,
    KnowledgeCreateRequest,
    KnowledgeItem,
    QaAnswerResponse,
    QaRequest,
    QaSuggestionsResponse,
    SearchResponse,
    SemanticSearchResponse,
    StoryListResponse,
    StoryOverview,
    SuspectChapterItem,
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


@router.get("/stories", response_model=StoryListResponse)
def get_stories(request: Request) -> StoryListResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return StoryListResponse(stories=list_stories(conn))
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
) -> ChapterImportResponse:
    parsed = await _read_uploaded_chapters(files)
    conn = get_connection(request.app.state.db_path)
    try:
        if not story_exists(conn, story_id):
            raise HTTPException(status_code=404, detail="Không tìm thấy truyện được chọn.")
        return import_chapters(conn, story_id, parsed)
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
) -> CharacterDetailResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        detail = get_character_detail(conn, story_id, character_id)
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
        return import_facts(conn, story_id, payload.facts, payload.only_first_5_chapters)
    finally:
        conn.close()


@router.post("/stories/{story_id}/facts/import-file", response_model=FactImportResponse)
async def import_story_facts_file(
    story_id: str,
    request: Request,
    file: UploadFile = File(...),
    only_first_5_chapters: bool = Form(default=False),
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
    finally:
        conn.close()


@router.get("/stories/{story_id}/network", response_model=CharacterNetworkResponse)
def get_story_character_network(story_id: str, request: Request) -> CharacterNetworkResponse:
    conn = get_connection(request.app.state.db_path)
    try:
        return analyze_character_network(conn, story_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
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
