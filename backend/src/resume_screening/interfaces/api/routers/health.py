"""Health check HTTP endpoint."""

from datetime import UTC, datetime
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from resume_screening.interfaces.api.dependencies import (
    get_db_session,
    get_redis_client,
)
from resume_screening.interfaces.api.schemas.health import HealthResponse

router = APIRouter(tags=["health"])
logger = structlog.get_logger(__name__)


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
def health_check(
    db: Annotated[Session, Depends(get_db_session)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> HealthResponse | JSONResponse:
    """Verify API readiness against PostgreSQL and Redis."""
    postgres_ok = _check_postgres(db)
    redis_ok = _check_redis(redis_client)
    healthy = postgres_ok and redis_ok

    payload = HealthResponse(
        status="ok" if healthy else "unhealthy",
        postgres_ok=postgres_ok,
        redis_ok=redis_ok,
        timestamp=datetime.now(UTC),
    )
    if not healthy:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(mode="json", by_alias=True),
        )
    return payload


def _check_postgres(db: Session) -> bool:
    """Execute a lightweight query to verify PostgreSQL connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as exc:
        logger.warning("health_check_postgres_failed", error=type(exc).__name__)
        return False
    return True


def _check_redis(redis_client: Redis) -> bool:
    """Ping Redis to verify broker connectivity."""
    try:
        return bool(redis_client.ping())
    except (RedisError, OSError) as exc:
        logger.warning("health_check_redis_failed", error=type(exc).__name__)
        return False
