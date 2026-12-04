"""Use case for HR status override with immutable audit logging."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import structlog

from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.application.use_cases.screen_candidate import (
    CandidateNotFoundError,
)
from resume_screening.domain.entities.screening_result import (
    OverrideRecord,
    ScreeningOutcomeRecord,
    ScreeningStatus,
)
from resume_screening.domain.entities.tenant_context import TenantContext

logger = structlog.get_logger(__name__)


class InvalidOverrideNoteError(ValueError):
    """Raised when an HR override is submitted without an explanation note."""


class OverrideCandidateStatus:
    """Atomically updates candidate status and logs an HR audit entry."""

    def __init__(self, uow: UnitOfWork) -> None:
        """Initialize with Unit of Work port."""
        self._uow = uow

    def execute(
        self,
        context: TenantContext,
        *,
        candidate_id: UUID,
        new_status: ScreeningStatus,
        note: str,
    ) -> OverrideRecord:
        """Override a candidate's screening status and record audit trail."""
        cleaned_note = note.strip()
        if not cleaned_note:
            msg = "Override note is required"
            raise InvalidOverrideNoteError(msg)

        now = datetime.now(UTC)
        with self._uow as uow:
            candidate = uow.candidates.get_by_id(
                context.tenant_id,
                candidate_id,
            )
            if candidate is None:
                msg = f"Candidate {candidate_id} not found"
                raise CandidateNotFoundError(msg)

            existing = uow.screening_results.get_candidate_result(
                context.tenant_id,
                candidate_id,
            )
            old_status = (
                existing.status
                if existing is not None and existing.status is not None
                else ScreeningStatus.NEEDS_REVIEW
            )

            uow.screening_results.upsert_result(
                ScreeningOutcomeRecord(
                    candidate_id=candidate_id,
                    tenant_id=context.tenant_id,
                    status=new_status,
                    failed_rule=existing.failed_rule if existing else None,
                    score=existing.score if existing else None,
                    reason=(
                        existing.reason
                        if existing and existing.reason
                        else f"HR override: {cleaned_note}"
                    ),
                    missing_skills=(
                        existing.missing_skills if existing else ()
                    ),
                    model_name=existing.model_name if existing else None,
                    prompt_version=(
                        existing.prompt_version if existing else None
                    ),
                )
            )
            override = OverrideRecord(
                id=uuid4(),
                tenant_id=context.tenant_id,
                candidate_id=candidate_id,
                hr_user=context.user_id,
                old_status=old_status,
                new_status=new_status,
                note=cleaned_note,
                overridden_at=now,
            )
            uow.overrides.add(override)
            uow.commit()

        logger.info(
            "candidate_status_overridden",
            tenant_id=context.tenant_id,
            candidate_id=str(candidate_id),
            old_status=old_status.value,
            new_status=new_status.value,
            hr_user=context.user_id,
        )
        return override
