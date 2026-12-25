"""Điểm khởi chạy FastAPI cho Smart Story Bible."""

from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import load_auth_config
from app.backup import create_backup
from app.dropbox_backup import run_dropbox_backup, should_run_scheduled_dropbox_backup
from app.db import init_db, resolve_db_path
from app.routes import public_router, router


def _get_backup_interval_minutes() -> int:
    raw_interval = os.environ.get("STORY_BIBLE_BACKUP_INTERVAL_MINUTES", "0")
    try:
        return max(0, int(raw_interval))
    except ValueError:
        return 0


async def _scheduled_backup_loop(db_path: Path, tick_seconds: float = 60.0) -> None:
    last_local_backup_ts = time.monotonic()
    last_dropbox_check_ts = time.monotonic()
    while True:
        await asyncio.sleep(tick_seconds)
        now = time.monotonic()
        try:
            local_interval_minutes = _get_backup_interval_minutes()
            if local_interval_minutes > 0 and (now - last_local_backup_ts) >= local_interval_minutes * 60:
                create_backup(db_path)
                last_local_backup_ts = now
            if (now - last_dropbox_check_ts) >= 15 * 60:
                if should_run_scheduled_dropbox_backup(db_path):
                    run_dropbox_backup(db_path)
                last_dropbox_check_ts = now
        except Exception:
            pass


def create_app(
    db_path: Path | str | None = None,
    *,
    auth_password_hash: str | None = None,
    auth_secret: str | None = None,
    auth_username: str | None = None,
    auth_ttl_seconds: int | None = None,
    auth_required: bool | None = None,
    cors_origins: list[str] | None = None,
) -> FastAPI:
    resolved_db = resolve_db_path(db_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(app.state.db_path)
        task = asyncio.create_task(_scheduled_backup_loop(app.state.db_path))
        try:
            yield
        finally:
            task.cancel()

    app = FastAPI(
        title="Smart Story Bible",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.db_path = resolved_db
    app.state.auth_config = load_auth_config(
        password_hash=auth_password_hash,
        secret=auth_secret,
        username=auth_username,
        ttl_seconds=auth_ttl_seconds,
        auth_required=auth_required,
    )

    if cors_origins is not None:
        allow_origins = cors_origins
    else:
        origins_raw = os.environ.get(
            "CORS_ALLOW_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
        allow_origins = [origin.strip() for origin in origins_raw.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(public_router)
    app.include_router(router)
    return app


app = create_app()
