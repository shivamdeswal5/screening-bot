"""Repository port for candidates."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from resume_screening.domain.entities.candidate import Candidate


class CandidateRepository(Protocol):
    """Tenant-scoped persistence port for imported candidates."""

    def add_many(self, candidates: Sequence[Candidate]) -> None:
        """Persist a batch of candidate records."""
        ...

    def get_by_id(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> Candidate | None:
        """Return a single candidate owned by tenant_id, or None."""
        ...

    def list_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[Candidate, ...]:
        """Return all candidates for a job within the given tenant."""
        ...

    def list_unscreened_ids_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[UUID, ...]:
        """Return IDs of job candidates without a stored screening result."""
        ...
