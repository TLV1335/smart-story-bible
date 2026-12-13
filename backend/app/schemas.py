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
