"""Lược đồ dữ liệu trao đổi qua API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str


class StorySummary(BaseModel):
    id: str
    title: str
    author: str
    chapter_count: int = 0


class StoryCreateRequest(BaseModel):
    title: str
    author: str = ""


class StoryDeleteResponse(BaseModel):
    deleted: bool
    story_id: str
    title: str
    deleted_chapter_count: int


class StoryListResponse(BaseModel):
    stories: list[StorySummary]


class StoryOverview(BaseModel):
    story_id: str
    title: str
    chapter_count: int
    character_count: int
    pending_clue_count: int


class ChapterPreviewItem(BaseModel):
    number: int
    title: str
    paragraph_count: int
    sentence_count: int
    char_count: int


class SuspectChapterItem(BaseModel):
    number: int
    title: str
    reason: str


class ChapterPreviewResponse(BaseModel):
    story_id: str
    total_chapters: int
    chapters: list[ChapterPreviewItem]
    suspects: list[SuspectChapterItem]


class ChapterSummaryItem(BaseModel):
    id: str
    number: int
    title: str
    status: str
    paragraph_count: int
    process_count: int
    error_message: str
    needs_review_count: int


class ChapterListResponse(BaseModel):
    story_id: str
    chapters: list[ChapterSummaryItem]


class ChapterImportResponse(BaseModel):
    story_id: str
    total_chapters: int
    imported_chapters: int
    skipped_chapters: int
    processed_chapters: int
    needs_review_count: int
    suspects: list[SuspectChapterItem]


class ChapterQueueStatusResponse(BaseModel):
    story_id: str
    total: int
    done: int
    queued: int
    pending: int
    error: int


class ParagraphItem(BaseModel):
    id: str
    position: int
    content: str
    has_clue: bool = False
    has_fact: bool = False


class ChapterEntityMatchItem(BaseModel):
    entity_id: str
    primary_name: str
    kind: str
    aliases: list[str] = []
    mention_count: int = 0
    is_present: bool = False


class EntityProfileFactItem(BaseModel):
    subject_name: str
    predicate: str
    object_name: str
    start_chapter: int
    quote_text: str


class ChapterEntityProfileResponse(BaseModel):
    story_id: str
    entity_id: str
    primary_name: str
    kind: str
    aliases: list[str]
    faction: str = ""
    life_status: str = ""
    current_location: str | None = None
    at_chapter: int
    latest_quote: str | None = None
    latest_quote_chapter: int | None = None
    recent_facts: list[EntityProfileFactItem] = []


class ChapterDetailResponse(BaseModel):
    id: str
    story_id: str
    number: int
    title: str
    status: str
    prev_chapter_id: str | None = None
    next_chapter_id: str | None = None
    paragraphs: list[ParagraphItem]
    entity_links: list[ChapterEntityMatchItem] = []
    facts: list["FactItem"] = []
    linked_facts: list["FactItem"] = []


class SearchHit(BaseModel):
    chapter_id: str
    chapter_number: int
    chapter_title: str
    paragraph_id: str
    paragraph_position: int
    content: str


class SearchResponse(BaseModel):
    story_id: str
    query: str
    total_matches: int
    results: list[SearchHit]


class CharacterCreateRequest(BaseModel):
    primary_name: str
    aliases: list[str] = []


class CharacterAliasesUpdateRequest(BaseModel):
    aliases: list[str] = []


class CharacterSummary(BaseModel):
    id: str
    primary_name: str
    aliases: list[str]
    total_mentions: int
    first_chapter: int | None
    last_chapter: int | None
    is_background: bool = False
    identity_summary: str = ""
    is_suspect: bool = False
    suspect_reason: str | None = None


class CharacterListResponse(BaseModel):
    story_id: str
    characters: list[CharacterSummary]


class CharacterChapterHit(BaseModel):
    chapter_id: str
    number: int
    title: str
    mention_count: int


class CoMentionItem(BaseModel):
    character_id: str
    primary_name: str
    shared_paragraphs: int
    shared_chapters: int


class CharacterBacklinkItem(BaseModel):
    chapter_id: str
    chapter_number: int
    chapter_title: str
    paragraph_id: str
    paragraph_position: int
    excerpt: str
    presence_type: Literal["present", "mentioned_only"]
    location_name: str | None = None
    is_important: bool = False


class CharacterDetailResponse(BaseModel):
    id: str
    story_id: str
    primary_name: str
    aliases: list[str]
    first_chapter: int | None
    last_chapter: int | None
    total_mentions: int
    chapters: list[CharacterChapterHit]
    co_mentions: list[CoMentionItem]
    facts: list["FactItem"] = []
    knowledge: list["KnowledgeItem"] = []
    backlinks: list[CharacterBacklinkItem] = []


class ClueCreateRequest(BaseModel):
    chapter_id: str
    paragraph_id: str
    content: str
    quote_text: str = ""
    thread_id: str = ""


class ClueResolveRequest(BaseModel):
    resolved_chapter: int


class ClueResolutionSuggestion(BaseModel):
    chapter_number: int
    chapter_id: str
    paragraph_id: str | None = None
    paragraph_position: int | None = None
    quote_text: str
    reason: str
    # resolve_link = có dữ kiện thao_tac=resolve trỏ tới manh mối này (được
    # duyệt hàng loạt); mention = đoạn sau nhắc lại kèm dấu hiệu giải đáp
    # (chỉ gợi ý cho tác giả xem, không tự duyệt hàng loạt).
    kind: str = "mention"
    matched_tokens: list[str] = []
    coverage: float = 0.0
    overlap: int = 0


class ClueItem(BaseModel):
    id: str
    story_id: str
    content: str
    planted_chapter: int | None
    resolved_chapter: int | None
    status: str
    chapter_id: str | None
    paragraph_id: str | None
    paragraph_position: int | None
    quote_text: str
    evidence_status: str = "valid"
    due_chapter: int | None = None
    postpone_reason: str = ""
    lifecycle_state: str = "pending"
    thread_id: str = ""
    thread_name: str = ""
    source_fact_id: str | None = None
    is_explicit: bool = True
    # manual = tác giả/agent tạo tay; explicit_fact = sinh từ dữ kiện C/D;
    # legacy_auto = manh mối tự sinh cũ không rõ nguồn.
    origin: str = ""
    clue_key: str = ""
    tang: str = ""
    resolution_suggestion: ClueResolutionSuggestion | None = None


class ClueDueUpdateRequest(BaseModel):
    due_chapter: int | None = None
    postpone_reason: str = ""


class ClueBatchActionRequest(BaseModel):
    clue_ids: list[str]
    action: Literal["resolve", "postpone", "reopen", "set_due"]
    resolved_chapter: int | None = None
    due_chapter: int | None = None
    postpone_reason: str = ""
    use_suggested: bool = False


class ClueBatchActionResponse(BaseModel):
    story_id: str
    updated_count: int
    clues: list[ClueItem]


class ClueListResponse(BaseModel):
    story_id: str
    clues: list[ClueItem]


class ClueThresholdUpdateRequest(BaseModel):
    threshold: int


class ForgottenClueItem(ClueItem):
    chapters_elapsed: int
    current_chapter: int


class ForgottenCluesResponse(BaseModel):
    story_id: str
    threshold: int
    current_chapter: int
    forgotten_clues: list[ForgottenClueItem]


class FactEvidenceInput(BaseModel):
    chapter_number: int
    paragraph_position: int
    quote_text: str


class FactImportItem(BaseModel):
    subject: str
    relation: str
    object: str = ""
    start_chapter: int | None = None
    end_chapter: int | None = None
    scene_context: str = "main"
    certainty: str = "confirmed"
    # "" = suy theo certainty như cũ; "approved" = đã ghi nhận đúng như trích
    # xuất (approved-as-recorded), tách khỏi xac_thuc/certainty.
    review_status: str = ""
    fact_tier: str = "auto"
    # Phân cấp thô do Muse/tác giả phán đoán: normal=thường, important=quan trọng.
    # Map với tier cũ: normal -> detail; important -> core (milestone vẫn là quan trọng).
    importance_level: str = "auto"
    # Chỉ True mới được vào danh sách manh mối; code không tự suy từ từ khóa/bí mật.
    is_clue: bool = False
    clue_content: str = ""
    clue_thread_id: str = ""
    # none | watching (đáng chú ý, chờ hint) | promoted (đã nối/nâng cấp khi hint xuất hiện)
    watch_status: str = "none"
    linked_fact_ids: list[str] = []
    client_key: str = ""
    linked_client_keys: list[str] = []
    link_reason: str = ""
    location_name: str = ""
    evidence_type: str = "narrator"
    world_truth: str = ""
    character_knowledge_note: str = ""
    reader_seen_note: str = ""
    reader_seen_chapter: int | None = None
    evidence: FactEvidenceInput
    # Trường bốn tầng A/B/C/D (JSONL). Rỗng với dữ kiện nạp theo định dạng cũ.
    tang: str = ""
    thao_tac: str = ""
    xac_thuc: str = ""
    do_tin: str = ""
    ly_do: str = ""
    truoc: str | None = None
    sau: str | None = None
    lien_quan: list[str] = []
    nguon: str = ""
    nguoi_cung_cap: str | None = None
    chu_the: list[str] = []
    short_title: str = ""


class FactImportRequest(BaseModel):
    facts: list[FactImportItem]
    only_first_5_chapters: bool = False
    replace_existing: bool = False


class RejectedFactItem(BaseModel):
    index: int
    subject: str
    relation: str
    reason: str


class CharacterSecretStateItem(BaseModel):
    character_name: str
    knowledge_state: str = "unknown_unspecified"
    since_chapter: int | None = None
    note: str = ""
    quote_text: str = ""


class CharacterSecretStateUpsertRequest(BaseModel):
    character_name: str
    knowledge_state: str
    since_chapter: int | None = None
    note: str = ""
    quote_text: str = ""


class FactItem(BaseModel):
    id: str
    subject: str
    relation: str
    object: str
    start_chapter: int
    end_chapter: int | None
    scene_context: str
    certainty: str
    chapter_id: str
    chapter_number: int
    paragraph_id: str | None
    paragraph_position: int | None
    quote_text: str
    evidence_status: str
    review_status: str = "approved"
    fact_tier: str = "core"
    importance_level: str = "important"
    is_clue: bool = False
    clue_content: str = ""
    clue_thread_id: str = ""
    watch_status: str = "none"
    linked_fact_ids: list[str] = []
    location_name: str = ""
    is_tier_pinned: bool = False
    evidence_type: str = "narrator"
    review_note: str = ""
    reviewed_at: str = ""
    world_truth: str = ""
    character_knowledge_note: str = ""
    reader_seen_note: str = ""
    reader_seen_chapter: int | None = None
    has_foreshadowing_gap: bool = False
    character_states: list[CharacterSecretStateItem] = []
    tang: str = ""
    thao_tac: str = ""
    xac_thuc: str = ""
    do_tin: str = ""
    ly_do: str = ""
    truoc: str | None = None
    sau: str | None = None
    lien_quan: list[str] = []
    client_key: str = ""
    nguon: str = ""
    nguoi_cung_cap: str | None = None
    chu_the: list[str] = []
    short_title: str = ""


class FactKnowledgeLayersUpdateRequest(BaseModel):
    world_truth: str = ""
    character_knowledge_note: str = ""
    reader_seen_note: str = ""
    reader_seen_chapter: int | None = None


class ForeshadowingGapResponse(BaseModel):
    story_id: str
    total_gaps: int
    items: list[FactItem]


class FactReviewRequest(BaseModel):
    decision: Literal["approved", "rejected", "pending"]
    note: str = ""


class FactInlineUpdateRequest(BaseModel):
    subject: str
    relation: str
    object: str = ""
    certainty: str = "confirmed"
    tang: str | None = None
    clue_content: str | None = None
    short_title: str | None = None


class FactTierUpdateRequest(BaseModel):
    fact_tier: str
    pin: bool = True


class FactClassificationUpdateRequest(BaseModel):
    fact_tier: str | None = None
    importance_level: str | None = None
    is_clue: bool | None = None
    clue_content: str | None = None
    clue_thread_id: str | None = None
    watch_status: str | None = None
    linked_fact_ids: list[str] | None = None
    link_reason: str = ""
    location_name: str | None = None
    pin: bool = True


class MergeCharacterAliasRequest(BaseModel):
    alias_name: str
    target_character_id: str


class FactListResponse(BaseModel):
    story_id: str
    facts: list[FactItem]


class KnowledgeCreateRequest(BaseModel):
    knowledge_content: str
    chapter_id: str
    paragraph_id: str
    quote_text: str


class KnowledgeItem(BaseModel):
    id: str
    story_id: str
    character_id: str
    knowledge_content: str
    known_from_chapter: int
    chapter_id: str
    paragraph_id: str | None
    paragraph_position: int | None
    quote_text: str
    evidence_status: str


class QaRequest(BaseModel):
    question: str


class QaCitation(BaseModel):
    source_type: str
    summary: str
    chapter_id: str
    chapter_number: int
    paragraph_id: str | None
    paragraph_position: int | None
    quote_text: str
    evidence_type: str = "narrator"


class SourceManifestEntry(BaseModel):
    source_kind: str
    source_id: str
    chapter_number: int
    paragraph_position: int | None = None
    evidence_type: str = "narrator"
    quote_text: str = ""


class ThreadBriefReportItem(BaseModel):
    scope_kind: str
    scope_id: str
    title: str
    current_state: str
    recent_changes: list[str] = []
    hanging_clues: list[str] = []
    fact_count: int = 0


class StoryThreadReportsResponse(BaseModel):
    story_id: str
    reports: list[ThreadBriefReportItem]


class EvidenceRef(BaseModel):
    id: str
    chapter_id: str
    chapter_number: int
    paragraph_id: str | None
    paragraph_position: int | None
    quote_text: str


class QaAnswerResponse(BaseModel):
    story_id: str
    question: str
    found: bool
    answer: str
    citations: list[QaCitation]
    conclusion: str = ""
    evidence_summary: list[str] = []
    inferences: list[str] = []
    missing_data: list[str] = []
    source_manifest: list[SourceManifestEntry] = []
    retrieval_mode: str = "specific"


class QaSuggestionsResponse(BaseModel):
    story_id: str
    suggestions: list[str]
class ContradictionAlertItem(BaseModel):
    id: str
    story_id: str
    rule_type: str
    title: str
    status: str
    dismiss_reason: str
    evidence_a: EvidenceRef
    evidence_b: EvidenceRef


class ContradictionListResponse(BaseModel):
    story_id: str
    alerts: list[ContradictionAlertItem]


class DismissContradictionRequest(BaseModel):
    reason: str


class FactImportResponse(BaseModel):
    story_id: str
    accepted_count: int
    skipped_count: int
    rejected_count: int
    deferred_count: int
    replaced_count: int = 0
    removed_compound_entities: int = 0
    accepted: list[FactItem]
    rejected: list[RejectedFactItem]


class JsonlFactImportRequest(BaseModel):
    content: str
    dry_run: bool = True
    replace_existing: bool = False
    only_first_5_chapters: bool = False


class JsonlIssueItem(BaseModel):
    line: int
    client_key: str = ""
    field: str = ""
    severity: str
    message: str


class JsonlFactImportResponse(BaseModel):
    story_id: str
    ok: bool
    dry_run: bool
    fact_count: int = 0
    errors: list[JsonlIssueItem] = []
    warnings: list[JsonlIssueItem] = []
    lost_fields: list[str] = []
    request: FactImportRequest | None = None
    import_result: FactImportResponse | None = None


class NetworkNodeItem(BaseModel):
    character_id: str
    name: str
    neighbors_count: int
    fact_count: int
    is_central: bool
    is_background: bool = False
    x: float | None = None
    y: float | None = None


class NetworkStepItem(BaseModel):
    start_chapter: int
    relation: str
    quote_text: str
    subject_name: str = ""
    object_name: str = ""


class NetworkPositionItem(BaseModel):
    node_name: str
    x: float
    y: float


class NetworkPositionsUpdateRequest(BaseModel):
    positions: list[NetworkPositionItem]


class NetworkEdgeOverrideRequest(BaseModel):
    source_name: str
    target_name: str
    short_label: str
    is_directed: bool = False
    direction_source: str | None = None
    direction_target: str | None = None


class NetworkEdgeItem(BaseModel):
    source_name: str
    target_name: str
    latest_relation: str
    short_label: str = ""
    is_directed: bool = False
    direction_source: str | None = None
    direction_target: str | None = None
    change_count: int
    fact_count: int
    is_most_changed: bool
    steps: list[NetworkStepItem]


class CharacterNetworkResponse(BaseModel):
    story_id: str
    centrality_method: str
    change_method: str
    central_character: str | None
    most_changed_pair: str | None
    nodes: list[NetworkNodeItem]
    edges: list[NetworkEdgeItem]


class StoryArcItem(BaseModel):
    id: str
    story_id: str
    name: str
    arc_order: int
    start_chapter: int
    end_chapter: int | None
    is_current: bool


class StoryArcCreateRequest(BaseModel):
    name: str
    arc_order: int = 1
    start_chapter: int = 1
    end_chapter: int | None = None
    is_current: bool = False


class LocationItem(BaseModel):
    id: str
    story_id: str
    name: str
    level: str
    parent_id: str | None
    map_x: float
    map_y: float
    color: str
    is_manual: bool = False


class LocationCreateRequest(BaseModel):
    name: str
    level: str = "place"
    parent_id: str | None = None
    map_x: float = 50.0
    map_y: float = 50.0
    color: str = "#38bdf8"


class LocationUpdateRequest(BaseModel):
    name: str | None = None
    level: str | None = None
    parent_id: str | None = None
    map_x: float | None = None
    map_y: float | None = None
    color: str | None = None


class CharacterProfileUpdateRequest(BaseModel):
    faction: str | None = None
    life_status: str | None = None
    avatar_url: str | None = None


class CharacterLocationCreateRequest(BaseModel):
    character_id: str
    location_id: str
    from_chapter: int
    to_chapter: int | None = None
    certainty: str = "confirmed"
    chapter_id: str
    paragraph_id: str
    quote_text: str


class CharacterLocationReviewRequest(BaseModel):
    decision: str


class CharacterLocationEntry(BaseModel):
    id: str
    story_id: str
    character_id: str
    location_id: str
    location_name: str
    from_chapter: int
    to_chapter: int | None
    certainty: str
    review_status: str
    chapter_id: str
    chapter_number: int
    paragraph_id: str | None
    quote_text: str


class TimelineCharacterPlacementRequest(BaseModel):
    character_id: str
    chapter_number: int
    location_id: str | None = None


class TimelineCharacterItem(BaseModel):
    character_id: str
    primary_name: str
    aliases: list[str]
    faction: str
    life_status: str
    avatar_url: str
    current_location_id: str | None
    current_location_name: str | None
    from_chapter: int | None
    certainty: str | None
    chapter_id: str | None
    chapter_number: int | None
    paragraph_id: str | None
    quote_text: str
    previous_location_id: str | None
    trail_location_ids: list[str] = []
    previous_location_name: str | None
    known_facts: list[str]
    related_clues: list[str]
    is_manual: bool = False


class ArcMovementItem(BaseModel):
    character_id: str
    character_name: str
    location_name: str
    chapter_number: int


class ArcSummary(BaseModel):
    arc_name: str
    start_chapter: int
    end_chapter: int
    entered: list[ArcMovementItem]
    left: list[ArcMovementItem]
    absent_characters: list[str]


class TimelineQueryRequest(BaseModel):
    chapter: int | None = None
    arc_id: str | None = None
    faction: str = ""
    status: str = ""
    q: str = ""


class TimelineResponse(BaseModel):
    story_id: str
    arcs: list[StoryArcItem]
    selected_arc_id: str | None
    selected_chapter: int
    min_chapter: int
    max_chapter: int
    factions: list[str]
    locations: list[LocationItem]
    characters: list[TimelineCharacterItem]
    pending_locations: list[CharacterLocationEntry]
    arc_summary: ArcSummary | None = None
    can_undo: bool = False
    undo_count: int = 0
    last_undo_label: str = ""


class VectorIndexResponse(BaseModel):
    story_id: str
    indexed_count: int
    model_name: str
    offline: bool


class SemanticHit(BaseModel):
    chapter_id: str
    chapter_number: int
    chapter_title: str
    paragraph_id: str
    paragraph_position: int
    content: str
    score: float


class SemanticSearchResponse(BaseModel):
    story_id: str
    query: str
    model_name: str
    results: list[SemanticHit]


class EmbeddingStatusResponse(BaseModel):
    ready: bool
    model_name: str
    size_label: str
    license: str
    install_command: str
    message: str


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthStatusResponse(BaseModel):
    auth_enabled: bool
    authenticated: bool
    username: str | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = ""
    new_password: str
    confirm_password: str


class ChangePasswordResponse(BaseModel):
    changed: bool
    logged_out: bool
    message: str


class ChapterTreeItem(BaseModel):
    id: str
    number: int
    title: str
    status: str
    pending_clue_count: int
    alert_count: int


class ChapterTreeGroup(BaseModel):
    arc_id: str | None
    name: str
    start_chapter: int | None
    end_chapter: int | None
    is_current: bool
    chapters: list[ChapterTreeItem]


class ChapterTreeResponse(BaseModel):
    story_id: str
    total_chapters: int
    groups: list[ChapterTreeGroup]


class DropboxStatusResponse(BaseModel):
    configured: bool
    connected: bool
    account_name: str = ""
    account_email: str = ""
    app_folder: str
    last_backup_at: str | None = None
    last_backup_file: str | None = None
    last_backup_status: str = "never"
    last_error: str | None = None
    auto_interval_minutes: int = 0


class DropboxAuthUrlResponse(BaseModel):
    auth_url: str
    state: str
    redirect_uri: str = ""


class DropboxExchangeRequest(BaseModel):
    code: str
    state: str


class DropboxRunResponse(BaseModel):
    status: str
    dropbox_path: str
    size_bytes: int
    created_at: str


class DropboxBackupItem(BaseModel):
    name: str
    path: str
    size_bytes: int
    modified_at: str


class DropboxRestoreTestRequest(BaseModel):
    dropbox_path: str


class DropboxRestoreTestResponse(BaseModel):
    restored_dir: str
    db_path: str
    facts_files: list[str]


class BackupRestoreFileResponse(BaseModel):
    restored_dir: str
    db_path: str
    filename: str
    size_bytes: int
    story_count: int
    chapter_count: int
    facts_files: list[str]


class DropboxScheduleRequest(BaseModel):
    interval_minutes: int


class SystemSettingsResponse(BaseModel):
    storage_dir: str
    db_path: str
    server_port: int
    tunnel_url: str
    local_backup_interval_minutes: int
    default_clue_threshold: int
    autostart_enabled: bool
    autostart_status: str
    auth_enabled: bool
    auth_username: str
    password_configured: bool
    auth_secret_configured: bool
    session_ttl_hours: int
    dropbox_configured: bool
    dropbox_connected: bool
    omniroute_enabled: bool = False
    omniroute_configured: bool = False


class SystemSettingsUpdateRequest(BaseModel):
    server_port: int | None = None
    tunnel_url: str | None = None
    local_backup_interval_minutes: int | None = None
    default_clue_threshold: int | None = None
    autostart_enabled: bool | None = None
    omniroute_enabled: bool | None = None


class StorageMoveRequest(BaseModel):
    new_dir: str
    confirm_move: bool = False


class StorageMoveResponse(BaseModel):
    old_db_path: str
    new_db_path: str
    storage_dir: str
    backup_dir: str


class ImportBatchItem(BaseModel):
    id: str
    story_id: str
    batch_kind: str
    actor: str
    source_chapter_range: str
    item_count: int
    status: str
    created_at: str
    rolled_back_at: str = ""


class ImportBatchListResponse(BaseModel):
    story_id: str
    batches: list[ImportBatchItem]


class ImportBatchRollbackResponse(BaseModel):
    batch_id: str
    status: str
    reverted_count: int


class StoryThreadCreateRequest(BaseModel):
    name: str
    color: str = "#2563eb"


class ThreadEntryCreateRequest(BaseModel):
    chapter_number: int
    summary: str
    fact_id: str | None = None


class ThreadEntryItem(BaseModel):
    id: str
    thread_id: str
    chapter_number: int
    summary: str
    fact_id: str | None = None


class StoryThreadItem(BaseModel):
    id: str
    name: str
    color: str
    is_cold: bool = False
    cold_gap: int = 0
    entries: list[ThreadEntryItem] = []


class PlotGridResponse(BaseModel):
    story_id: str
    chapters: list[ChapterSummaryItem]
    threads: list[StoryThreadItem]


class QuickNoteCreateRequest(BaseModel):
    content: str
    chapter_id: str | None = None
    paragraph_id: str | None = None


class QuickNoteItem(BaseModel):
    id: str
    story_id: str
    chapter_id: str | None = None
    paragraph_id: str | None = None
    chapter_number: int | None = None
    content: str
    created_at: str


class ChapterSummaryCardResponse(BaseModel):
    chapter_id: str
    chapter_number: int
    title: str
    summary_lines: list[str]


class AbsentCharacterItem(BaseModel):
    character_id: str
    primary_name: str
    last_chapter: int | None
    gap_chapters: int


class ColdThreadItem(BaseModel):
    thread_id: str
    name: str
    last_chapter: int | None
    gap_chapters: int


class StoryHealthDashboardResponse(BaseModel):
    story_id: str
    latest_chapter: int
    overdue_clues: list[ClueItem]
    absent_main_characters: list[AbsentCharacterItem]
    cold_threads: list[ColdThreadItem]
    pending_review_count: int
    open_contradictions_count: int


class RippleImpactResponse(BaseModel):
    fact_id: str
    affected_chapters: list[int]
    affected_clues: list[str]
    affected_characters: list[str]
    affected_fact_ids: list[str]


class CandidateCreateRequest(BaseModel):
    candidate_name: str
    chapter_number: int = 1
    paragraph_id: str | None = None
    quote_text: str = ""


class CandidateResolveRequest(BaseModel):
    decision: Literal["confirm", "merge", "ignore"]
    target_character_id: str | None = None


class CharacterCandidateItem(BaseModel):
    id: str
    story_id: str
    candidate_name: str
    chapter_number: int
    paragraph_id: str | None = None
    quote_text: str
    status: str


class StoryTimelineEventCreateRequest(BaseModel):
    chapter_number: int
    story_day: int
    time_label: str = ""
    character_name: str
    location_name: str = ""
    is_flashback: bool = False
    birth_day: int | None = None
    quote_text: str = ""


class StoryTimelineEventItem(BaseModel):
    id: str
    chapter_number: int
    story_day: int
    time_label: str
    character_name: str
    location_name: str
    is_flashback: bool
    computed_age: int | None = None
    quote_text: str


class StoryTimelineCheckResponse(BaseModel):
    story_id: str
    main_events: list[StoryTimelineEventItem]
    flashback_events: list[StoryTimelineEventItem]
    time_alerts: list[str]


class RuleBenchmarkResponse(BaseModel):
    story_id: str
    expected_contradictions: int
    detected_open: int
    detected_dismissed: int
    recall_rate: float


class StorySnapshotCreateRequest(BaseModel):
    label: str = ""


class StorySnapshotItem(BaseModel):
    id: str
    story_id: str
    label: str
    created_at: str


class StorySnapshotDiffResponse(BaseModel):
    snapshot_id: str
    chapters_added: list[int]
    chapters_removed: list[int]
    chapters_changed: list[int]
    facts_diff_count: int
    clues_diff_count: int


class StorySnapshotRollbackResponse(BaseModel):
    snapshot_id: str
    restored_chapters: int
    restored_facts: int
    restored_clues: int


class SeriesCreateRequest(BaseModel):
    title: str
    description: str = ""


class SeriesAttachBookRequest(BaseModel):
    book_order: int = 1


class SeriesEntityCreateRequest(BaseModel):
    canonical_name: str
    entity_type: str = "character"
    shared_summary: str = ""


class SeriesEntityStateRequest(BaseModel):
    story_id: str
    status_label: str
    notes: str = ""


class CustomFieldTemplateApplyRequest(BaseModel):
    template_key: str


class CustomFieldCreateRequest(BaseModel):
    target_type: str = "character"
    field_label: str
    field_type: str = "text"
    options: list[str] = Field(default_factory=list)


class CustomFieldValueRequest(BaseModel):
    definition_id: str
    target_type: str = "character"
    target_id: str
    value_text: str = ""


class RelationshipCreateRequest(BaseModel):
    source_id: str
    target_id: str
    relation_category: str = "alliance"
    relation_label: str
    evidence_quote: str = ""


class WorldCalendarUpdateRequest(BaseModel):
    era_name: str = "Kỷ Nguyên Mới"
    months: list[str] = Field(default_factory=list)
    days_per_month: int = 30
    seasons: list[str] = Field(default_factory=list)
    moon_cycle_days: int = 28
    moon_phase_names: list[str] = Field(default_factory=list)


class CalendarEventCreateRequest(BaseModel):
    title: str
    event_type: str = "festival"
    month_index: int = 1
    day_of_month: int = 1
    year_number: int = 1
    character_id: str = ""
    notes: str = ""
    recurring: bool = True


class AgentTokenCreateRequest(BaseModel):
    agent_name: str
    can_read: bool = True
    can_write: bool = False
    allowed_ops: list[str] = []


class AgentGatewayNoteRequest(BaseModel):
    title: str
    note_text: str
    planted_chapter: int = 1


class CharacterSnapshotUpsertRequest(BaseModel):
    location_name: str = ""
    activity_summary: str = ""
    relationship_status: str = ""
    secret_note: str = ""
    quote_text: str = ""


class CharacterSnapshotItem(BaseModel):
    character_id: str
    chapter_number: int
    location_name: str = ""
    activity_summary: str = ""
    relationship_status: str = ""
    secret_note: str = ""
    quote_text: str = ""
    updated_by: str = "author"
    updated_at: str = ""


class VersionedSummaryCreateRequest(BaseModel):
    scope_kind: str = "chapter"
    scope_id: str
    summary_text: str
    key_points: list[str] = []
    source_fact_ids: list[str] = []
    quote_texts: list[str] = []
    lock_author: bool = True


class VersionedSummaryItem(BaseModel):
    id: str
    story_id: str
    scope_kind: str
    scope_id: str
    version: int
    summary_text: str
    key_points: list[str] = []
    source_fact_ids: list[str] = []
    generated_by: str = "author"
    is_author_locked: bool = False
    created_at: str = ""


class WritingGoalsUpdateRequest(BaseModel):
    daily_word_target: int = 1000
    arc_word_target: int = 30000


class WritingLogCreateRequest(BaseModel):
    words_written: int
    log_date: str | None = None
    note: str = ""
