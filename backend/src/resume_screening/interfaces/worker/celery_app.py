"""Celery application factory for background screening workers."""

from celery import Celery

from resume_screening.config.logging import configure_logging
from resume_screening.config.settings import Settings, get_settings


def create_celery_app(settings: Settings | None = None) -> Celery:
    """Create and configure the Celery application.

    Args:
        settings: Optional explicit settings; loads from env when omitted.

    Returns:
        Configured Celery application instance.
    """
    resolved = settings or get_settings()
    configure_logging(resolved.log_level)

    app = Celery(
        "resume_screening",
        broker=resolved.redis_url,
        backend=resolved.redis_url,
        include=["resume_screening.interfaces.worker.tasks"],
    )
    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
    )
    return app


celery_app = create_celery_app()
