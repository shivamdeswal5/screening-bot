"""Health check API response schema."""

from datetime import datetime

from resume_screening.interfaces.api.schemas.base import CamelSchema


class HealthResponse(CamelSchema):
    """Health status payload reporting database and broker readiness."""

    status: str
    postgres_ok: bool
    redis_ok: bool
    timestamp: datetime
