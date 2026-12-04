"""SQLAlchemy repository for screening batch run progress tracking."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from resume_screening.domain.entities.batch_run import (
    BatchRun,
    BatchRunStatus,
)
from resume_screening.domain.entities.screening_result import ScreeningStatus
from resume_screening.infrastructure.db.models.batch_run import BatchRunModel
from resume_screening.infrastructure.db.models.candidate import CandidateModel
from resume_screening.infrastructure.db.models.screening_result import (
    ScreeningResultModel,
)


def _to_domain(model: BatchRunModel) -> BatchRun:
    """Translate BatchRunModel ORM instance to a BatchRun domain entity."""
    return BatchRun(
        id=model.id,
        tenant_id=model.tenant_id,
        job_id=model.job_id,
        status=BatchRunStatus(model.status),
        total_candidates=model.total_candidates,
        processed_count=model.processed_count,
        recommended_count=model.recommended_count,
        rejected_count=model.rejected_count,
        needs_review_count=model.needs_review_count,
        started_at=model.started_at,
        completed_at=model.completed_at,
    )


class SqlAlchemyBatchRunRepository:
    """Tenant-scoped SQLAlchemy repository for batch_runs."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def add(self, batch_run: BatchRun) -> None:
        """Persist a new batch run row."""
        model = BatchRunModel(
            id=batch_run.id,
            tenant_id=batch_run.tenant_id,
            job_id=batch_run.job_id,
            status=batch_run.status.value,
            total_candidates=batch_run.total_candidates,
            processed_count=batch_run.processed_count,
            recommended_count=batch_run.recommended_count,
            rejected_count=batch_run.rejected_count,
            needs_review_count=batch_run.needs_review_count,
            started_at=batch_run.started_at,
            completed_at=batch_run.completed_at,
        )
        self._session.add(model)
        self._session.flush()

    def get_by_id(self, tenant_id: str, batch_run_id: UUID) -> BatchRun | None:
        """Fetch a batch run scoped by tenant_id."""
        stmt = select(BatchRunModel).where(
            BatchRunModel.tenant_id == tenant_id,
            BatchRunModel.id == batch_run_id,
        )
        row = self._session.scalars(stmt).first()
        return _to_domain(row) if row is not None else None

    def sync_progress(
        self,
        tenant_id: str,
        batch_run_id: UUID,
    ) -> BatchRun | None:
        """Recompute progress counts directly from screening_results."""
        stmt = (
            select(BatchRunModel)
            .where(
                BatchRunModel.tenant_id == tenant_id,
                BatchRunModel.id == batch_run_id,
            )
            .with_for_update()
        )
        batch = self._session.scalars(stmt).first()
        if batch is None:
            return None

        counts_stmt = (
            select(
                func.count(ScreeningResultModel.id).label("processed"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                ScreeningResultModel.status
                                == ScreeningStatus.RECOMMENDED.value,
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("recommended"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                ScreeningResultModel.status
                                == ScreeningStatus.REJECTED.value,
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("rejected"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                ScreeningResultModel.status
                                == ScreeningStatus.NEEDS_REVIEW.value,
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("needs_review"),
            )
            .select_from(ScreeningResultModel)
            .join(
                CandidateModel,
                CandidateModel.id == ScreeningResultModel.candidate_id,
            )
            .where(
                ScreeningResultModel.tenant_id == tenant_id,
                CandidateModel.tenant_id == tenant_id,
                CandidateModel.job_id == batch.job_id,
            )
        )
        row = self._session.execute(counts_stmt).one()
        now = datetime.now(UTC)

        batch.processed_count = int(row.processed)
        batch.recommended_count = int(row.recommended)
        batch.rejected_count = int(row.rejected)
        batch.needs_review_count = int(row.needs_review)

        if batch.started_at is None:
            batch.started_at = now

        if batch.processed_count >= batch.total_candidates:
            batch.status = BatchRunStatus.COMPLETED.value
            if batch.completed_at is None:
                batch.completed_at = now
        elif batch.processed_count > 0:
            batch.status = BatchRunStatus.RUNNING.value

        self._session.flush()
        return _to_domain(batch)
