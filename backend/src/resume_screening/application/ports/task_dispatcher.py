"""Background task dispatcher port decoupling use cases from Celery."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID


class TaskDispatcher(Protocol):
    """Port for dispatching candidate screening work after DB commit."""

    def dispatch_candidate_screening(
        self,
        *,
        tenant_id: str,
        batch_run_id: UUID,
        candidate_ids: Sequence[UUID],
    ) -> None:
        """Enqueue screening tasks for the given candidate IDs."""
        ...
