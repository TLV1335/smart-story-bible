"""Định tuyến API cho Smart Story Bible."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.db import get_connection
from app.repositories import get_story_overview, list_stories, seed_demo_stories
from app.schemas import HealthResponse, StoryListResponse, StoryOverview

router = APIRouter(prefix="/api")


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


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
