"""SQLAlchemy repository for imported candidates."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from resume_screening.domain.entities.candidate import (
    Candidate,
    CandidateContact,
)
from resume_screening.infrastructure.db.models.candidate import CandidateModel
from resume_screening.infrastructure.db.models.screening_result import (
    ScreeningResultModel,
)


class SqlAlchemyCandidateRepository:
    """Tenant-scoped SQLAlchemy implementation of CandidateRepository."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def add_many(self, candidates: Sequence[Candidate]) -> None:
        """Stage a batch of candidates for insertion."""
        models = [
            CandidateModel(
                id=candidate.id,
                tenant_id=candidate.tenant_id,
                job_id=candidate.job_id,
                name=candidate.name,
                phone=candidate.contact.phone,
                email=candidate.contact.email,
                resume_url=candidate.resume_url,
                excel_row_number=candidate.excel_row_number,
            )
            for candidate in candidates
        ]
        self._session.add_all(models)

    def get_by_id(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> Candidate | None:
        """Fetch a single candidate scoped by tenant_id."""
        stmt = select(CandidateModel).where(
            CandidateModel.tenant_id == tenant_id,
            CandidateModel.id == candidate_id,
        )
        row = self._session.scalars(stmt).first()
        if row is None:
            return None
        return Candidate(
            id=row.id,
            tenant_id=row.tenant_id,
            job_id=row.job_id,
            resume_url=row.resume_url,
            excel_row_number=row.excel_row_number,
            name=row.name,
            contact=CandidateContact(phone=row.phone, email=row.email),
        )

    def list_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[Candidate, ...]:
        """List all candidates for a job ordered by original Excel row."""
        stmt = (
            select(CandidateModel)
            .where(
                CandidateModel.tenant_id == tenant_id,
                CandidateModel.job_id == job_id,
            )
            .order_by(CandidateModel.excel_row_number.asc())
        )
        rows = self._session.scalars(stmt).all()
        return tuple(
            Candidate(
                id=row.id,
                tenant_id=row.tenant_id,
                job_id=row.job_id,
                resume_url=row.resume_url,
                excel_row_number=row.excel_row_number,
                name=row.name,
                contact=CandidateContact(phone=row.phone, email=row.email),
            )
            for row in rows
        )

    def list_unscreened_ids_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[UUID, ...]:
        """Return candidate IDs for a job lacking a screening result."""
        has_result = exists().where(
            ScreeningResultModel.candidate_id == CandidateModel.id,
            ScreeningResultModel.tenant_id == tenant_id,
        )
        stmt = (
            select(CandidateModel.id)
            .where(
                CandidateModel.tenant_id == tenant_id,
                CandidateModel.job_id == job_id,
                ~has_result,
            )
            .order_by(CandidateModel.excel_row_number.asc())
        )
        return tuple(self._session.scalars(stmt).all())
