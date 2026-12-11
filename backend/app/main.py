"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.access_log import AccessLogMiddleware
from app.api.v1 import router as api_v1_router
from app.core.config import API_VERSION, Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.storage import Storage
from app.db import migrations
from app.db.connection import Database
from app.db.writer import DatabaseWriter
from app.services.audit_key import AuditKeyService

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    storage = Storage(settings.data_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        storage.ensure_layout()
        storage.clean_temp()
        setup_logging(settings.log_level, storage.logs_dir)

        db = Database(
            storage.database_path,
            memory_limit=settings.db_memory_limit,
            threads=settings.db_threads,
        )
        db.open()  # raises DatabaseLockedError if another process holds the file
        writer = DatabaseWriter(db)
        try:
            applied = migrations.migrate(db, storage.backups_dir)
            if applied:
                logger.info("Applied migrations: %s", applied)
            writer.start()
            app.state.db = db
            app.state.writer = writer
            audit_key = AuditKeyService(storage, db, writer)
            try:
                audit_key.ensure()
            except Exception as exc:  # reported by /health; never blocks startup
                logger.error("Audit key setup failed: %s", type(exc).__name__)
            app.state.audit_key = audit_key
            logger.info(
                "DPRS %s started (api %s), data dir: %s",
                __version__,
                API_VERSION,
                settings.data_dir,
            )
            yield
        finally:
            writer.stop()  # finishes queued writes first
            db.close()  # CHECKPOINT + close: the file is released for other tools
            logger.info("DPRS stopped")

    app = FastAPI(
        title="DPRS API",
        version=__version__,
        description="Document Processing & Review System — local document processing service.",
        lifespan=lifespan,
        openapi_url=f"/api/{API_VERSION}/openapi.json",
        docs_url=f"/api/{API_VERSION}/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.storage = storage

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )
    app.add_middleware(AccessLogMiddleware)  # outermost of ours: sees every response
    register_error_handlers(app)
    app.include_router(api_v1_router)
    return app


app = create_app()
