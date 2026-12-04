"""Use cases for deleting jobs and purging expired retention data."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog

from resume_screening.application.ports.file_storage import FileStorage
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.application.use_cases.import_candidates import (
    JobNotFoundError,
)
from resume_screening.domain.entities.tenant_context import TenantContext

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class RetentionPurgeResult:
    """Summary returned after purging expired jobs and stored workbooks."""

    deleted_jobs_count: int
    cutoff: datetime


class ManageRetention:
    """Deletes individual jobs or purges expired jobs and stored files."""

    def __init__(
        self,
        uow: UnitOfWork,
        file_storage: FileStorage | None = None,
    ) -> None:
        """Initialize with Unit of Work and optional FileStorage port."""
        self._uow = uow
        self._file_storage = file_storage

    def delete_job(self, context: TenantContext, *, job_id: UUID) -> None:
        """Delete a job, its cascaded records, and any stored Excel file."""
        with self._uow as uow:
            deleted = uow.jobs.delete(context.tenant_id, job_id)
            if deleted is None:
                msg = f"Job {job_id} not found"
                raise JobNotFoundError(msg)
            uow.commit()

        if self._file_storage is not None and deleted.source_excel_key:
            self._file_storage.delete(deleted.source_excel_key)

        logger.info(
            "job_deleted",
            tenant_id=context.tenant_id,
            job_id=str(job_id),
        )

    def purge_expired(
        self,
        context: TenantContext,
        *,
        retention_days: int,
    ) -> RetentionPurgeResult:
        """Delete all tenant jobs older than retention_days."""
        cutoff = datetime.now(UTC) - timedelta(days=retention_days)
        deleted_keys: list[str] = []

        with self._uow as uow:
            expired = uow.jobs.list_expired(context.tenant_id, cutoff)
            for job in expired:
                uow.jobs.delete(context.tenant_id, job.id)
                if job.source_excel_key:
                    deleted_keys.append(job.source_excel_key)
            uow.commit()

        if self._file_storage is not None:
            for key in deleted_keys:
                self._file_storage.delete(key)

        logger.info(
            "retention_purge_completed",
            tenant_id=context.tenant_id,
            deleted_jobs_count=len(expired),
            retention_days=retention_days,
        )
        return RetentionPurgeResult(
            deleted_jobs_count=len(expired),
            cutoff=cutoff,
        )
