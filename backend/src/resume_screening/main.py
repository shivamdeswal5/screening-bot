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
from resume_screening.interfaces.api.routers.health import (
    router as health_router,
)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage database engine and Redis client lifecycle."""
    settings: Settings = app.state.settings
    engine = create_db_engine(settings.database_url)
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)

    app.state.db_engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.redis_client = redis_client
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
    return app
