"""Pydantic schemas for batch runs, candidate results, overrides, retention."""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from resume_screening.domain.entities.batch_run import (
    BatchRun,
    BatchRunStatus,
)
from resume_screening.domain.entities.screening_result import (
    CandidateResultView,
    OverrideRecord,
    ScreeningStatus,
)
from resume_screening.interfaces.api.schemas.base import CamelSchema


class StartRunRequest(CamelSchema):
    """Options for launching or resuming a screening batch."""

    resume_only: bool = True


class BatchRunResponse(CamelSchema):
    """Batch progress and status summary."""

    id: UUID
    job_id: UUID
    status: BatchRunStatus
    total_candidates: int
    processed_count: int
    recommended_count: int
    rejected_count: int
    needs_review_count: int
    started_at: datetime | None = None
    completed_at: datetime | None = None

    @classmethod
    def from_domain(cls, batch: BatchRun) -> "BatchRunResponse":
        """Build API schema from a BatchRun domain entity."""
        return cls(
            id=batch.id,
            job_id=batch.job_id,
            status=batch.status,
            total_candidates=batch.total_candidates,
            processed_count=batch.processed_count,
            recommended_count=batch.recommended_count,
            rejected_count=batch.rejected_count,
            needs_review_count=batch.needs_review_count,
            started_at=batch.started_at,
            completed_at=batch.completed_at,
        )


class CandidateResultResponse(CamelSchema):
    """Ranked candidate screening result returned to the dashboard."""

    candidate_id: UUID
    job_id: UUID
    excel_row_number: int
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    resume_url: str
    status: ScreeningStatus | None = None
    failed_rule: str | None = None
    score: int | None = None
    reason: str | None = None
    missing_skills: list[str]
    model_name: str | None = None
    prompt_version: str | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_domain(
        cls,
        view: CandidateResultView,
    ) -> "CandidateResultResponse":
        """Build API schema from a CandidateResultView projection."""
        return cls(
            candidate_id=view.candidate_id,
            job_id=view.job_id,
            excel_row_number=view.excel_row_number,
            name=view.name,
            email=view.email,
            phone=view.phone,
            resume_url=view.resume_url,
            status=view.status,
            failed_rule=view.failed_rule,
            score=view.score,
            reason=view.reason,
            missing_skills=list(view.missing_skills),
            model_name=view.model_name,
            prompt_version=view.prompt_version,
            updated_at=view.updated_at,
        )


class OverrideRequest(CamelSchema):
    """Request payload for HR manual status override."""

    new_status: ScreeningStatus
    note: str = Field(min_length=1, max_length=2000)


class OverrideResponse(CamelSchema):
    """Audit log entry returned for an HR status override."""

    id: UUID
    candidate_id: UUID
    hr_user: str
    old_status: ScreeningStatus
    new_status: ScreeningStatus
    note: str
    overridden_at: datetime | None = None

    @classmethod
    def from_domain(cls, record: OverrideRecord) -> "OverrideResponse":
        """Build API schema from an OverrideRecord entity."""
        return cls(
            id=record.id,
            candidate_id=record.candidate_id,
            hr_user=record.hr_user,
            old_status=record.old_status,
            new_status=record.new_status,
            note=record.note,
            overridden_at=record.overridden_at,
        )


class RetentionPurgeResponse(CamelSchema):
    """Summary returned after purging expired jobs and files."""

    deleted_jobs_count: int
    cutoff: datetime
