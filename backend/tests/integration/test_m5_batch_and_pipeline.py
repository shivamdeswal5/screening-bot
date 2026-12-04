"""Integration tests for M5 batch_runs migration, progress sync, and worker."""

import os
from uuid import UUID, uuid4

import pytest
from sqlalchemy import inspect

from resume_screening.application.ports import FetchedResume, ParsedResume
from resume_screening.application.use_cases import (
    FetchAndParseResume,
    ScreenCandidate,
    StartScreeningBatch,
)
from resume_screening.domain.entities import (
    BatchRunStatus,
    Candidate,
    CandidateContact,
    GithubCheckStatus,
    GithubEvidence,
    JobTemplate,
    LinkAccessStatus,
    LinkCheckResult,
    ScreeningStatus,
    TenantContext,
)
from resume_screening.infrastructure.db.models import JobModel
from resume_screening.infrastructure.db.session import (
    create_db_engine,
    create_session_factory,
)
from resume_screening.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork


def _live_database_url() -> str:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        pytest.skip("DATABASE_URL required for integration tests")
    return database_url


class _StubFetcher:
    def fetch(self, url: str) -> FetchedResume:
        return FetchedResume(
            source_url=url,
            link_status=LinkAccessStatus.OK,
            content_bytes=b"%PDF-1.4 ok",
            content_type="application/pdf",
            content_hash=f"hash-{url}",
        )


class _StubParser:
    def parse(
        self,
        content_bytes: bytes,
        *,
        content_type: str | None = None,
    ) -> ParsedResume:
        del content_bytes, content_type
        return ParsedResume(
            is_readable=True,
            extracted_text=(
                "Skills\nPython, FastAPI, SQL, REST APIs, Git, OOP, DSA\n"
                "Projects\nAPI - https://github.com/fake/api"
            ),
            page_count=1,
            project_urls=("https://github.com/fake/api",),
            has_projects=True,
            listed_projects_count=1,
        )


class _StubLinkChecker:
    def check_url(self, url: str) -> LinkCheckResult:
        return LinkCheckResult(url=url, status=LinkAccessStatus.OK)

    def check_urls(
        self,
        urls: object,
    ) -> tuple[LinkCheckResult, ...]:
        return tuple(
            LinkCheckResult(url=str(u), status=LinkAccessStatus.OK)
            for u in urls  # type: ignore[attr-defined]
        )


class _StubGithubClient:
    def check_profile(
        self,
        profile_url: str,
        *,
        at_top: bool = False,
    ) -> GithubEvidence:
        return GithubEvidence(
            profile_url=profile_url,
            at_top=at_top,
            check_status=GithubCheckStatus.OK,
            public_repos_count=2,
        )


class _CaptureDispatcher:
    def __init__(self) -> None:
        self.queued: list[UUID] = []

    def dispatch_candidate_screening(
        self,
        *,
        tenant_id: str,
        batch_run_id: UUID,
        candidate_ids: object,
    ) -> None:
        del tenant_id, batch_run_id
        self.queued.extend(candidate_ids)  # type: ignore[arg-type]


@pytest.mark.integration
def test_batch_runs_table_exists_and_progress_syncs_in_postgres() -> None:
    engine = create_db_engine(_live_database_url())
    inspector = inspect(engine)
    assert "batch_runs" in set(inspector.get_table_names())
    cols = {c["name"] for c in inspector.get_columns("batch_runs")}
    assert {"tenant_id", "created_at", "updated_at"}.issubset(cols)

    session_factory = create_session_factory(engine)
    uow = SqlAlchemyUnitOfWork(session_factory)
    tenant_id = f"test-m5-{uuid4().hex[:8]}"
    ctx = TenantContext(tenant_id=tenant_id, user_id="hr-test")
    job_id = uuid4()
    c1, c2 = uuid4(), uuid4()

    try:
        with uow as tx:
            tx.jobs.add(
                JobTemplate(
                    id=job_id,
                    tenant_id=tenant_id,
                    title="M5 Backend",
                    must_have_competencies=("Python", "Git"),
                )
            )
            tx.candidates.add_many(
                (
                    Candidate(
                        id=c1,
                        tenant_id=tenant_id,
                        job_id=job_id,
                        resume_url="https://drive.google.com/file/d/m5_1/view",
                        excel_row_number=2,
                        contact=CandidateContact(email="c1@example.org"),
                    ),
                    Candidate(
                        id=c2,
                        tenant_id=tenant_id,
                        job_id=job_id,
                        resume_url="",
                        excel_row_number=3,
                        contact=CandidateContact(email="c2@example.org"),
                    ),
                )
            )
            tx.commit()

        dispatcher = _CaptureDispatcher()
        batch = StartScreeningBatch(uow, dispatcher).execute(ctx, job_id=job_id)
        assert batch.total_candidates == 2
        assert len(dispatcher.queued) == 2

        pipeline = ScreenCandidate(
            uow=uow,
            fetch_and_parse=FetchAndParseResume(
                _StubFetcher(),
                _StubParser(),
                uow,
            ),
            link_checker=_StubLinkChecker(),
            github_client=_StubGithubClient(),
        )
        o1 = pipeline.execute(ctx, candidate_id=c1, batch_run_id=batch.id)
        o2 = pipeline.execute(ctx, candidate_id=c2, batch_run_id=batch.id)
        assert o1.status is ScreeningStatus.RECOMMENDED
        assert o2.status is ScreeningStatus.REJECTED

        with uow as tx:
            final_batch = tx.batch_runs.get_by_id(tenant_id, batch.id)
        assert final_batch is not None
        assert final_batch.status is BatchRunStatus.COMPLETED
        assert final_batch.processed_count == 2
        assert final_batch.recommended_count == 1
        assert final_batch.rejected_count == 1
    finally:
        with session_factory() as session:
            session.query(JobModel).filter_by(tenant_id=tenant_id).delete()
            session.commit()
        engine.dispose()
