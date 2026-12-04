"""Repository port for reading and updating candidate screening results."""

from typing import Protocol
from uuid import UUID

from resume_screening.domain.entities.screening_result import (
    CandidateExportRecord,
    CandidateResultView,
    ScreeningOutcomeRecord,
    ScreeningStatus,
)


class ScreeningResultRepository(Protocol):
    """Tenant-scoped persistence and query port for screening results."""

    def upsert_result(self, outcome: ScreeningOutcomeRecord) -> None:
        """Insert or replace a candidate's screening result idempotently."""
        ...

    def get_candidate_result(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> CandidateResultView | None:
        """Return a single candidate's result projection."""
        ...

    def list_results_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
        *,
        status: ScreeningStatus | None = None,
        min_score: int | None = None,
        search: str | None = None,
    ) -> tuple[CandidateResultView, ...]:
        """Return ranked, filtered lightweight projections for a job."""
        ...

    def list_export_records_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[CandidateExportRecord, ...]:
        """Return lightweight export projections ordered by Excel row."""
        ...
