"""Repository port for screening batch run progress."""

from typing import Protocol
from uuid import UUID

from resume_screening.domain.entities.batch_run import BatchRun


class BatchRunRepository(Protocol):
    """Tenant-scoped persistence port for batch run progress tracking."""

    def add(self, batch_run: BatchRun) -> None:
        """Persist a new batch run record."""
        ...

    def get_by_id(self, tenant_id: str, batch_run_id: UUID) -> BatchRun | None:
        """Fetch a batch run scoped by tenant_id."""
        ...

    def sync_progress(
        self,
        tenant_id: str,
        batch_run_id: UUID,
    ) -> BatchRun | None:
        """Recompute counts from screening_results and update batch status."""
        ...
