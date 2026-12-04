"""Integration tests for SqlAlchemyResumeExtractRepository and M3 cache."""

import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from resume_screening.application.ports import ResumeExtractRecord
from resume_screening.domain.entities import (
    Candidate,
    CandidateContact,
    JobTemplate,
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


@pytest.mark.integration
def test_resume_extract_upsert_and_sha256_cache_isolation() -> None:
    engine = create_db_engine(_live_database_url())
    session_factory = create_session_factory(engine)
    uow = SqlAlchemyUnitOfWork(session_factory)
    tenant_a = f"test-m3-a-{uuid4().hex[:8]}"
    tenant_b = f"test-m3-b-{uuid4().hex[:8]}"
    job_id = uuid4()
    cand_id = uuid4()
    sha = "deadbeef" * 8

    try:
        with uow as tx:
            tx.jobs.add(
                JobTemplate(id=job_id, tenant_id=tenant_a, title="M3 Backend")
            )
            tx.candidates.add_many(
                (
                    Candidate(
                        id=cand_id,
                        tenant_id=tenant_a,
                        job_id=job_id,
                        resume_url="https://drive.google.com/file/d/m3test/view",
                        excel_row_number=2,
                        name="Fake M3",
                        contact=CandidateContact(email="m3@example.org"),
                    ),
                )
            )
            tx.commit()

        with uow as tx:
            tx.resume_extracts.upsert_for_candidate(
                ResumeExtractRecord(
                    candidate_id=cand_id,
                    tenant_id=tenant_a,
                    content_hash=sha,
                    page_count=1,
                    extracted_text="Skills\nPython, SQL",
                    project_links=("https://github.com/fake/repo",),
                    github_url="https://github.com/fake",
                    fetched_at=datetime.now(UTC),
                )
            )
            tx.commit()

        with uow as tx:
            tx.resume_extracts.upsert_for_candidate(
                ResumeExtractRecord(
                    candidate_id=cand_id,
                    tenant_id=tenant_a,
                    content_hash=sha,
                    page_count=2,
                    extracted_text="Skills\nPython, SQL, Git",
                    project_links=("https://github.com/fake/repo",),
                    github_url="https://github.com/fake",
                    fetched_at=datetime.now(UTC),
                )
            )
            tx.commit()

        with uow as tx:
            cached_a = tx.resume_extracts.get_by_content_hash(tenant_a, sha)
            cached_b = tx.resume_extracts.get_by_content_hash(tenant_b, sha)

        assert cached_a is not None
        assert cached_a.page_count == 2
        assert cached_b is None
    finally:
        with session_factory() as session:
            session.query(JobModel).filter(
                JobModel.tenant_id.in_([tenant_a, tenant_b])
            ).delete()
            session.commit()
        engine.dispose()
