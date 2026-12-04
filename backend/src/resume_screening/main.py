"""Composition root wiring configuration, persistence, and HTTP API."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis import Redis

from resume_screening.config.logging import configure_logging
from resume_screening.config.settings import Settings, get_settings
from resume_screening.infrastructure.db.session import (
    create_db_engine,
    create_session_factory,
)
from resume_screening.infrastructure.storage import LocalFileStorage
from resume_screening.interfaces.api.routers import (
    candidates_router,
    column_mappings_router,
    health_router,
    jobs_router,
    retention_router,
    runs_router,
)
from resume_screening.interfaces.worker.celery_app import celery_app
from resume_screening.interfaces.worker.dispatcher import CeleryTaskDispatcher


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage database engine, Redis client, and app-scoped adapters."""
    settings: Settings = app.state.settings
    engine = create_db_engine(settings.database_url)
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)

    app.state.db_engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.redis_client = redis_client
    app.state.file_storage = LocalFileStorage(settings.storage_dir)
    app.state.task_dispatcher = CeleryTaskDispatcher(celery_app)
    try:
        yield
    finally:
        redis_client.close()
        engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application.

    Args:
        settings: Optional explicit settings; loads from env when omitted.

    Returns:
        Configured FastAPI application instance.
    """
    resolved = settings or get_settings()
    configure_logging(resolved.log_level)

    app = FastAPI(
        title=resolved.app_name,
        version="0.1.0",
        lifespan=_lifespan,
    )
    app.state.settings = resolved
    app.include_router(health_router)
    app.include_router(jobs_router)
    app.include_router(runs_router)
    app.include_router(candidates_router)
    app.include_router(column_mappings_router)
    app.include_router(retention_router)
    return app
