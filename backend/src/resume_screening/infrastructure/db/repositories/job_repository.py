"""SQLAlchemy repository for job templates."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.infrastructure.db.models.job import JobModel


def _to_domain(row: JobModel) -> JobTemplate:
    """Translate JobModel ORM row into a JobTemplate domain entity."""
    return JobTemplate(
        id=row.id,
        tenant_id=row.tenant_id,
        title=row.title,
        must_have_competencies=tuple(row.must_have_competencies),
        nice_to_have_competencies=tuple(row.nice_to_have_competencies),
        source_excel_key=row.source_excel_key,
        source_sheet_name=row.source_sheet_name,
        source_header_row=row.source_header_row,
        source_filename=row.source_filename,
        created_at=row.created_at,
    )


class SqlAlchemyJobRepository:
    """Tenant-scoped SQLAlchemy implementation of JobRepository."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def get_by_id(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        """Fetch a job template owned by tenant_id."""
        stmt = select(JobModel).where(
            JobModel.tenant_id == tenant_id,
            JobModel.id == job_id,
        )
        row = self._session.scalars(stmt).first()
        return _to_domain(row) if row is not None else None

    def list_all(self, tenant_id: str) -> tuple[JobTemplate, ...]:
        """List all jobs for tenant_id ordered newest-first."""
        stmt = (
            select(JobModel)
            .where(JobModel.tenant_id == tenant_id)
            .order_by(JobModel.created_at.desc())
        )
        return tuple(
            _to_domain(row) for row in self._session.scalars(stmt).all()
        )

    def add(self, job: JobTemplate) -> None:
        """Stage a new job template in the session and flush."""
        model = JobModel(
            id=job.id,
            tenant_id=job.tenant_id,
            title=job.title,
            must_have_competencies=list(job.must_have_competencies),
            nice_to_have_competencies=list(job.nice_to_have_competencies),
            source_excel_key=job.source_excel_key,
            source_sheet_name=job.source_sheet_name,
            source_header_row=job.source_header_row,
            source_filename=job.source_filename,
        )
        self._session.add(model)
        self._session.flush()

    def update(self, job: JobTemplate) -> JobTemplate | None:
        """Update job fields and optional source Excel metadata."""
        stmt = select(JobModel).where(
            JobModel.tenant_id == job.tenant_id,
            JobModel.id == job.id,
        )
        row = self._session.scalars(stmt).first()
        if row is None:
            return None

        row.title = job.title
        row.must_have_competencies = list(job.must_have_competencies)
        row.nice_to_have_competencies = list(job.nice_to_have_competencies)
        row.source_excel_key = job.source_excel_key
        row.source_sheet_name = job.source_sheet_name
        row.source_header_row = job.source_header_row
        row.source_filename = job.source_filename
        self._session.flush()
        return _to_domain(row)

    def delete(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        """Delete a job owned by tenant_id and return its metadata."""
        stmt = select(JobModel).where(
            JobModel.tenant_id == tenant_id,
            JobModel.id == job_id,
        )
        row = self._session.scalars(stmt).first()
        if row is None:
            return None
        snapshot = _to_domain(row)
        self._session.delete(row)
        self._session.flush()
        return snapshot

    def list_expired(
        self,
        tenant_id: str,
        cutoff: datetime,
    ) -> tuple[JobTemplate, ...]:
        """List jobs created before cutoff for retention purge."""
        stmt = select(JobModel).where(
            JobModel.tenant_id == tenant_id,
            JobModel.created_at < cutoff,
        )
        return tuple(
            _to_domain(row) for row in self._session.scalars(stmt).all()
        )
