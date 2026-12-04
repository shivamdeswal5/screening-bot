"""SQLAlchemy repository for cached and per-candidate resume extracts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from resume_screening.application.ports.resume_extract_repository import (
    ResumeExtractRecord,
)
from resume_screening.infrastructure.db.models.resume_extract import (
    ResumeExtractModel,
)


def _to_record(model: ResumeExtractModel) -> ResumeExtractRecord:
    """Translate ORM row into a ResumeExtractRecord DTO."""
    return ResumeExtractRecord(
        candidate_id=model.candidate_id,
        tenant_id=model.tenant_id,
        content_hash=model.content_hash,
        page_count=model.page_count,
        extracted_text=model.extracted_text,
        skills_found=tuple(model.skills_found),
        project_links=tuple(model.project_links),
        github_url=model.github_url,
        fetched_at=model.fetched_at,
    )


class SqlAlchemyResumeExtractRepository:
    """Tenant-scoped SQLAlchemy repository for resume_extracts."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def get_by_content_hash(
        self,
        tenant_id: str,
        content_hash: str,
    ) -> ResumeExtractRecord | None:
        """Return most recent cached extract matching tenant and SHA-256."""
        stmt = (
            select(ResumeExtractModel)
            .where(
                ResumeExtractModel.tenant_id == tenant_id,
                ResumeExtractModel.content_hash == content_hash,
            )
            .order_by(ResumeExtractModel.created_at.desc())
        )
        row = self._session.scalars(stmt).first()
        return _to_record(row) if row is not None else None

    def upsert_for_candidate(self, record: ResumeExtractRecord) -> None:
        """Insert or update a candidate's parsed extract idempotently."""
        stmt = select(ResumeExtractModel).where(
            ResumeExtractModel.tenant_id == record.tenant_id,
            ResumeExtractModel.candidate_id == record.candidate_id,
        )
        existing = self._session.scalars(stmt).first()

        if existing is not None:
            existing.content_hash = record.content_hash
            existing.page_count = record.page_count
            existing.extracted_text = record.extracted_text
            existing.skills_found = list(record.skills_found)
            existing.project_links = list(record.project_links)
            existing.github_url = record.github_url
            existing.fetched_at = record.fetched_at
            self._session.flush()
            return

        model = ResumeExtractModel(
            tenant_id=record.tenant_id,
            candidate_id=record.candidate_id,
            content_hash=record.content_hash,
            page_count=record.page_count,
            extracted_text=record.extracted_text,
            skills_found=list(record.skills_found),
            project_links=list(record.project_links),
            github_url=record.github_url,
            fetched_at=record.fetched_at,
        )
        self._session.add(model)
        self._session.flush()
