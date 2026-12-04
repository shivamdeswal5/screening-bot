"""SQLAlchemy repository for HR status override audit logs."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from resume_screening.domain.entities.screening_result import (
    OverrideRecord,
    ScreeningStatus,
)
from resume_screening.infrastructure.db.models.override import OverrideModel


def _to_domain(row: OverrideModel) -> OverrideRecord:
    """Translate OverrideModel ORM row into an OverrideRecord entity."""
    return OverrideRecord(
        id=row.id,
        tenant_id=row.tenant_id,
        candidate_id=row.candidate_id,
        hr_user=row.hr_user,
        old_status=ScreeningStatus(row.old_status),
        new_status=ScreeningStatus(row.new_status),
        note=row.note,
        overridden_at=row.overridden_at,
    )


class SqlAlchemyOverrideRepository:
    """Tenant-scoped append-only repository for overrides."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def add(self, override: OverrideRecord) -> None:
        """Append an immutable HR override audit record."""
        model = OverrideModel(
            id=override.id,
            tenant_id=override.tenant_id,
            candidate_id=override.candidate_id,
            hr_user=override.hr_user,
            old_status=override.old_status.value,
            new_status=override.new_status.value,
            note=override.note,
            overridden_at=override.overridden_at or datetime.now(UTC),
        )
        self._session.add(model)
        self._session.flush()

    def list_by_candidate(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> tuple[OverrideRecord, ...]:
        """List override history for a candidate ordered newest-first."""
        stmt = (
            select(OverrideModel)
            .where(
                OverrideModel.tenant_id == tenant_id,
                OverrideModel.candidate_id == candidate_id,
            )
            .order_by(OverrideModel.overridden_at.desc())
        )
        return tuple(
            _to_domain(row) for row in self._session.scalars(stmt).all()
        )
