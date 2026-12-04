"""Repository port for job templates."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from resume_screening.domain.entities.job_template import JobTemplate


class JobRepository(Protocol):
    """Tenant-scoped persistence port for job templates."""

    def get_by_id(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        """Fetch a job template owned by the given tenant."""
        ...

    def list_all(self, tenant_id: str) -> tuple[JobTemplate, ...]:
        """Return all job templates for tenant_id ordered newest-first."""
        ...

    def add(self, job: JobTemplate) -> None:
        """Persist a new job template."""
        ...

    def update(self, job: JobTemplate) -> JobTemplate | None:
        """Update an existing job template owned by job.tenant_id."""
        ...

    def delete(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        """Delete a job owned by tenant_id and return it, or None."""
        ...

    def list_expired(
        self,
        tenant_id: str,
        cutoff: datetime,
    ) -> tuple[JobTemplate, ...]:
        """Return jobs created before cutoff for retention cleanup."""
        ...
