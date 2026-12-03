"""Background Celery task definitions."""

import structlog

from resume_screening.interfaces.worker.celery_app import celery_app

logger = structlog.get_logger(__name__)


@celery_app.task(name="resume_screening.ping")
def ping() -> str:
    """Simple task verifying worker execution."""
    logger.info("worker_ping_executed")
    return "pong"
