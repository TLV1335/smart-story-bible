"""Lược đồ dữ liệu trao đổi qua API."""

from __future__ import annotations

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
