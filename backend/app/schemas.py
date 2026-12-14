"""Lược đồ dữ liệu trao đổi qua API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class StorySummary(BaseModel):
    id: str
    title: str
    author: str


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


class ParagraphItem(BaseModel):
    id: str
    position: int
    content: str


class ChapterDetailResponse(BaseModel):
    id: str
    story_id: str
    number: int
    title: str
    status: str
    paragraphs: list[ParagraphItem]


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


class ClueCreateRequest(BaseModel):
    chapter_id: str
    paragraph_id: str
    content: str
    quote_text: str = ""


class ClueResolveRequest(BaseModel):
    resolved_chapter: int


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
    evidence: FactEvidenceInput


class FactImportRequest(BaseModel):
    facts: list[FactImportItem]
    only_first_5_chapters: bool = False


class RejectedFactItem(BaseModel):
    index: int
    subject: str
    relation: str
    reason: str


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
    review_note: str = ""
    reviewed_at: str = ""


class FactReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = ""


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
    accepted: list[FactItem]
    rejected: list[RejectedFactItem]


class NetworkNodeItem(BaseModel):
    character_id: str
    name: str
    neighbors_count: int
    fact_count: int
    is_central: bool


class NetworkStepItem(BaseModel):
    start_chapter: int
    relation: str
    quote_text: str


class NetworkEdgeItem(BaseModel):
    source_name: str
    target_name: str
    latest_relation: str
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
