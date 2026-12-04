"""Use case for starting or resuming a job screening batch run."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import structlog

from resume_screening.application.ports.task_dispatcher import TaskDispatcher
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.application.use_cases.import_candidates import (
    JobNotFoundError,
)
from resume_screening.domain.entities.batch_run import (
    BatchRun,
    BatchRunStatus,
)
from resume_screening.domain.entities.tenant_context import TenantContext

logger = structlog.get_logger(__name__)


class StartScreeningBatch:
    """Persists a BatchRun and enqueues tasks only after DB commit."""

    def __init__(
        self,
        uow: UnitOfWork,
        dispatcher: TaskDispatcher,
    ) -> None:
        """Initialize with Unit of Work and TaskDispatcher ports."""
        self._uow = uow
        self._dispatcher = dispatcher

    def execute(
        self,
        context: TenantContext,
        *,
        job_id: UUID,
        resume_only: bool = True,
    ) -> BatchRun:
        """Create a BatchRun, commit first, and enqueue candidate tasks."""
        batch_id = uuid4()
        now = datetime.now(UTC)

        with self._uow as uow:
            job = uow.jobs.get_by_id(context.tenant_id, job_id)
            if job is None:
                msg = f"Job {job_id} not found"
                raise JobNotFoundError(msg)

            all_candidates = uow.candidates.list_by_job(
                context.tenant_id,
                job_id,
            )
            if resume_only:
                target_ids = uow.candidates.list_unscreened_ids_by_job(
                    context.tenant_id,
                    job_id,
                )
            else:
                target_ids = tuple(c.id for c in all_candidates)

            initial_status = (
                BatchRunStatus.COMPLETED
                if not target_ids
                else BatchRunStatus.PENDING
            )
            batch_run = BatchRun(
                id=batch_id,
                tenant_id=context.tenant_id,
                job_id=job_id,
                status=initial_status,
                total_candidates=len(all_candidates),
                started_at=now if not target_ids else None,
                completed_at=now if not target_ids else None,
            )
            uow.batch_runs.add(batch_run)
            if not target_ids:
                synced = uow.batch_runs.sync_progress(
                    context.tenant_id,
                    batch_id,
                )
                if synced is not None:
                    batch_run = synced
            uow.commit()

        if target_ids:
            self._dispatcher.dispatch_candidate_screening(
                tenant_id=context.tenant_id,
                batch_run_id=batch_run.id,
                candidate_ids=target_ids,
            )

        logger.info(
            "screening_batch_started",
            tenant_id=context.tenant_id,
            job_id=str(job_id),
            batch_run_id=str(batch_run.id),
            total_candidates=batch_run.total_candidates,
            queued_count=len(target_ids),
            resume_only=resume_only,
        )
        return batch_run
