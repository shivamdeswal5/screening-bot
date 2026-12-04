"""Celery implementation of the TaskDispatcher port."""

from collections.abc import Sequence
from uuid import UUID

from celery import Celery


class CeleryTaskDispatcher:
    """Dispatches per-candidate screening tasks to the Celery worker queue."""

    def __init__(self, celery_app: Celery) -> None:
        """Initialize with configured Celery application instance."""
        self._celery = celery_app

    def dispatch_candidate_screening(
        self,
        *,
        tenant_id: str,
        batch_run_id: UUID,
        candidate_ids: Sequence[UUID],
    ) -> None:
        """Enqueue one isolated task per candidate after DB commit."""
        for candidate_id in candidate_ids:
            self._celery.send_task(
                "resume_screening.screen_candidate",
                kwargs={
                    "tenant_id": tenant_id,
                    "batch_run_id": str(batch_run_id),
                    "candidate_id": str(candidate_id),
                },
            )
