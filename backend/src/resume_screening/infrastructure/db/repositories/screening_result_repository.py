"""SQLAlchemy repository for screening results and read projections."""

from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from resume_screening.domain.entities.screening_result import (
    CandidateExportRecord,
    CandidateResultView,
    ScreeningOutcomeRecord,
    ScreeningStatus,
)
from resume_screening.infrastructure.db.models.candidate import CandidateModel
from resume_screening.infrastructure.db.models.screening_result import (
    ScreeningResultModel,
)


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcard characters."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SqlAlchemyScreeningResultRepository:
    """Tenant-scoped repository returning lightweight result projections."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def upsert_result(self, outcome: ScreeningOutcomeRecord) -> None:
        """Insert or replace a candidate's screening result idempotently."""
        stmt = select(ScreeningResultModel).where(
            ScreeningResultModel.tenant_id == outcome.tenant_id,
            ScreeningResultModel.candidate_id == outcome.candidate_id,
        )
        existing = self._session.scalars(stmt).first()

        if existing is not None:
            existing.status = outcome.status.value
            existing.failed_rule = outcome.failed_rule
            existing.score = outcome.score
            existing.reason = outcome.reason
            existing.missing_skills = list(outcome.missing_skills)
            existing.model_name = outcome.model_name
            existing.prompt_version = outcome.prompt_version
            self._session.flush()
            return

        model = ScreeningResultModel(
            tenant_id=outcome.tenant_id,
            candidate_id=outcome.candidate_id,
            status=outcome.status.value,
            failed_rule=outcome.failed_rule,
            score=outcome.score,
            reason=outcome.reason,
            missing_skills=list(outcome.missing_skills),
            model_name=outcome.model_name,
            prompt_version=outcome.prompt_version,
        )
        self._session.add(model)
        self._session.flush()

    def get_candidate_result(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> CandidateResultView | None:
        """Return lightweight result projection for a single candidate."""
        stmt = (
            select(
                CandidateModel.id,
                CandidateModel.job_id,
                CandidateModel.excel_row_number,
                CandidateModel.name,
                CandidateModel.email,
                CandidateModel.phone,
                CandidateModel.resume_url,
                ScreeningResultModel.status,
                ScreeningResultModel.failed_rule,
                ScreeningResultModel.score,
                ScreeningResultModel.reason,
                ScreeningResultModel.missing_skills,
                ScreeningResultModel.model_name,
                ScreeningResultModel.prompt_version,
                ScreeningResultModel.updated_at,
            )
            .outerjoin(
                ScreeningResultModel,
                and_(
                    ScreeningResultModel.candidate_id == CandidateModel.id,
                    ScreeningResultModel.tenant_id == tenant_id,
                ),
            )
            .where(
                CandidateModel.tenant_id == tenant_id,
                CandidateModel.id == candidate_id,
            )
        )
        row = self._session.execute(stmt).first()
        if row is None:
            return None
        return CandidateResultView(
            candidate_id=row.id,
            job_id=row.job_id,
            excel_row_number=row.excel_row_number,
            name=row.name,
            email=row.email,
            phone=row.phone,
            resume_url=row.resume_url,
            status=(
                ScreeningStatus(row.status) if row.status is not None else None
            ),
            failed_rule=row.failed_rule,
            score=row.score,
            reason=row.reason,
            missing_skills=tuple(row.missing_skills or ()),
            model_name=row.model_name,
            prompt_version=row.prompt_version,
            updated_at=row.updated_at,
        )

    def list_results_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
        *,
        status: ScreeningStatus | None = None,
        min_score: int | None = None,
        search: str | None = None,
    ) -> tuple[CandidateResultView, ...]:
        """Return ranked, filtered candidate projections without text blob."""
        stmt = (
            select(
                CandidateModel.id,
                CandidateModel.job_id,
                CandidateModel.excel_row_number,
                CandidateModel.name,
                CandidateModel.email,
                CandidateModel.phone,
                CandidateModel.resume_url,
                ScreeningResultModel.status,
                ScreeningResultModel.failed_rule,
                ScreeningResultModel.score,
                ScreeningResultModel.reason,
                ScreeningResultModel.missing_skills,
                ScreeningResultModel.model_name,
                ScreeningResultModel.prompt_version,
                ScreeningResultModel.updated_at,
            )
            .outerjoin(
                ScreeningResultModel,
                and_(
                    ScreeningResultModel.candidate_id == CandidateModel.id,
                    ScreeningResultModel.tenant_id == tenant_id,
                ),
            )
            .where(
                CandidateModel.tenant_id == tenant_id,
                CandidateModel.job_id == job_id,
            )
        )

        if status is not None:
            stmt = stmt.where(ScreeningResultModel.status == status.value)
        if min_score is not None:
            stmt = stmt.where(ScreeningResultModel.score >= min_score)
        if search and search.strip():
            pattern = f"%{_escape_like(search.strip())}%"
            stmt = stmt.where(
                or_(
                    CandidateModel.name.ilike(pattern, escape="\\"),
                    CandidateModel.email.ilike(pattern, escape="\\"),
                    ScreeningResultModel.reason.ilike(pattern, escape="\\"),
                )
            )

        stmt = stmt.order_by(
            ScreeningResultModel.score.desc().nulls_last(),
            CandidateModel.excel_row_number.asc(),
        )
        rows = self._session.execute(stmt).all()
        return tuple(
            CandidateResultView(
                candidate_id=row.id,
                job_id=row.job_id,
                excel_row_number=row.excel_row_number,
                name=row.name,
                email=row.email,
                phone=row.phone,
                resume_url=row.resume_url,
                status=(
                    ScreeningStatus(row.status)
                    if row.status is not None
                    else None
                ),
                failed_rule=row.failed_rule,
                score=row.score,
                reason=row.reason,
                missing_skills=tuple(row.missing_skills or ()),
                model_name=row.model_name,
                prompt_version=row.prompt_version,
                updated_at=row.updated_at,
            )
            for row in rows
        )

    def list_export_records_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[CandidateExportRecord, ...]:
        """Select only export columns joined by candidate and tenant_id."""
        stmt = (
            select(
                CandidateModel.id,
                CandidateModel.excel_row_number,
                ScreeningResultModel.status,
                ScreeningResultModel.score,
                ScreeningResultModel.missing_skills,
                ScreeningResultModel.reason,
            )
            .outerjoin(
                ScreeningResultModel,
                and_(
                    ScreeningResultModel.candidate_id == CandidateModel.id,
                    ScreeningResultModel.tenant_id == tenant_id,
                ),
            )
            .where(
                CandidateModel.tenant_id == tenant_id,
                CandidateModel.job_id == job_id,
            )
            .order_by(CandidateModel.excel_row_number.asc())
        )
        rows = self._session.execute(stmt).all()
        return tuple(
            CandidateExportRecord(
                candidate_id=row.id,
                excel_row_number=row.excel_row_number,
                status=(
                    ScreeningStatus(row.status)
                    if row.status is not None
                    else None
                ),
                score=row.score,
                missing_skills=tuple(row.missing_skills or ()),
                reason=row.reason,
            )
            for row in rows
        )
