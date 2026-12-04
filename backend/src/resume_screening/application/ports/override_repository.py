"""Repository port for HR status override audit logs."""

from typing import Protocol
from uuid import UUID

from resume_screening.domain.entities.screening_result import OverrideRecord


class OverrideRepository(Protocol):
    """Tenant-scoped append-only audit repository for HR overrides."""

    def add(self, override: OverrideRecord) -> None:
        """Persist a new HR override audit record."""
        ...

    def list_by_candidate(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> tuple[OverrideRecord, ...]:
        """Return override history for a candidate ordered newest-first."""
        ...
