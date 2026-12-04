"""Unit tests for M5 screening pipeline, batching, and 250-resume isolation."""

from collections.abc import Sequence
from datetime import UTC, datetime
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

from resume_screening.application.ports import (
    FetchedResume,
    ParsedResume,
    ResumeExtractRecord,
)
from resume_screening.application.use_cases import (
    FetchAndParseResume,
    ScreenCandidate,
    StartScreeningBatch,
)
from resume_screening.domain.entities import (
    BatchRun,
    BatchRunStatus,
    Candidate,
    CandidateContact,
    GithubCheckStatus,
    GithubEvidence,
    JobTemplate,
    LinkAccessStatus,
    LinkCheckResult,
    ScreeningOutcomeRecord,
    ScreeningStatus,
    TenantContext,
)


class _MemJobRepo:
    def __init__(self) -> None:
        self.items: dict[tuple[str, UUID], JobTemplate] = {}

    def get_by_id(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        return self.items.get((tenant_id, job_id))

    def list_all(self, tenant_id: str) -> tuple[JobTemplate, ...]:
        return tuple(
            j for (tid, _), j in self.items.items() if tid == tenant_id
        )

    def add(self, job: JobTemplate) -> None:
        self.items[(job.tenant_id, job.id)] = job

    def update(self, job: JobTemplate) -> JobTemplate | None:
        self.items[(job.tenant_id, job.id)] = job
        return job

    def delete(self, tenant_id: str, job_id: UUID) -> JobTemplate | None:
        return self.items.pop((tenant_id, job_id), None)

    def list_expired(
        self,
        tenant_id: str,
        cutoff: datetime,
    ) -> tuple[JobTemplate, ...]:
        del tenant_id, cutoff
        return ()


class _MemCandidateRepo:
    def __init__(
        self,
        outcomes: dict[UUID, ScreeningOutcomeRecord],
    ) -> None:
        self.items: dict[UUID, Candidate] = {}
        self._outcomes = outcomes

    def add_many(self, candidates: Sequence[Candidate]) -> None:
        for c in candidates:
            self.items[c.id] = c

    def get_by_id(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> Candidate | None:
        c = self.items.get(candidate_id)
        return c if c is not None and c.tenant_id == tenant_id else None

    def list_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[Candidate, ...]:
        return tuple(
            c
            for c in self.items.values()
            if c.tenant_id == tenant_id and c.job_id == job_id
        )

    def list_unscreened_ids_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[UUID, ...]:
        return tuple(
            c.id
            for c in self.items.values()
            if c.tenant_id == tenant_id
            and c.job_id == job_id
            and c.id not in self._outcomes
        )


class _MemExtractRepo:
    def __init__(self) -> None:
        self.records: dict[UUID, ResumeExtractRecord] = {}

    def get_by_content_hash(
        self,
        tenant_id: str,
        content_hash: str,
    ) -> ResumeExtractRecord | None:
        for r in self.records.values():
            if r.tenant_id == tenant_id and r.content_hash == content_hash:
                return r
        return None

    def upsert_for_candidate(self, record: ResumeExtractRecord) -> None:
        self.records[record.candidate_id] = record


class _MemResultRepo:
    def __init__(
        self,
        candidates: dict[UUID, Candidate],
    ) -> None:
        self.outcomes: dict[UUID, ScreeningOutcomeRecord] = {}
        self._candidates = candidates

    def upsert_result(self, outcome: ScreeningOutcomeRecord) -> None:
        self.outcomes[outcome.candidate_id] = outcome

    def get_candidate_result(
        self,
        tenant_id: str,
        candidate_id: UUID,
    ) -> object:
        del tenant_id, candidate_id
        return None

    def list_results_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
        *,
        status: ScreeningStatus | None = None,
        min_score: int | None = None,
        search: str | None = None,
    ) -> tuple[object, ...]:
        del tenant_id, job_id, status, min_score, search
        return ()

    def list_export_records_by_job(
        self,
        tenant_id: str,
        job_id: UUID,
    ) -> tuple[object, ...]:
        del tenant_id, job_id
        return ()


class _MemBatchRunRepo:
    def __init__(
        self,
        candidates: dict[UUID, Candidate],
        outcomes: dict[UUID, ScreeningOutcomeRecord],
    ) -> None:
        self.batches: dict[UUID, BatchRun] = {}
        self._candidates = candidates
        self._outcomes = outcomes

    def add(self, batch_run: BatchRun) -> None:
        self.batches[batch_run.id] = batch_run

    def get_by_id(self, tenant_id: str, batch_run_id: UUID) -> BatchRun | None:
        b = self.batches.get(batch_run_id)
        return b if b is not None and b.tenant_id == tenant_id else None

    def sync_progress(
        self,
        tenant_id: str,
        batch_run_id: UUID,
    ) -> BatchRun | None:
        batch = self.get_by_id(tenant_id, batch_run_id)
        if batch is None:
            return None

        job_outcomes = [
            o
            for cid, o in self._outcomes.items()
            if o.tenant_id == tenant_id
            and self._candidates[cid].job_id == batch.job_id
        ]
        processed = len(job_outcomes)
        rec = sum(
            1 for o in job_outcomes if o.status is ScreeningStatus.RECOMMENDED
        )
        rej = sum(
            1 for o in job_outcomes if o.status is ScreeningStatus.REJECTED
        )
        rev = sum(
            1 for o in job_outcomes if o.status is ScreeningStatus.NEEDS_REVIEW
        )
        now = datetime.now(UTC)
        status = (
            BatchRunStatus.COMPLETED
            if processed >= batch.total_candidates
            else BatchRunStatus.RUNNING
        )
        updated = BatchRun(
            id=batch.id,
            tenant_id=batch.tenant_id,
            job_id=batch.job_id,
            status=status,
            total_candidates=batch.total_candidates,
            processed_count=processed,
            recommended_count=rec,
            rejected_count=rej,
            needs_review_count=rev,
            started_at=batch.started_at or now,
            completed_at=now if status is BatchRunStatus.COMPLETED else None,
        )
        self.batches[batch.id] = updated
        return updated


class _MemUnusedRepo:
    pass


class _MemUnitOfWork:
    def __init__(self) -> None:
        self.jobs = _MemJobRepo()
        self.screening_results = _MemResultRepo({})
        self.candidates = _MemCandidateRepo(self.screening_results.outcomes)
        self.screening_results._candidates = self.candidates.items
        self.column_mappings = _MemUnusedRepo()
        self.resume_extracts = _MemExtractRepo()
        self.batch_runs = _MemBatchRunRepo(
            self.candidates.items,
            self.screening_results.outcomes,
        )
        self.overrides = _MemUnusedRepo()
        self.commits = 0

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        del exc_type, exc_val, exc_tb

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        pass


class _RoutingFetcher:
    def fetch(self, url: str) -> FetchedResume:
        if "crash" in url:
            raise RuntimeError("corrupt external stream")
        if "private" in url:
            return FetchedResume(
                source_url=url,
                link_status=LinkAccessStatus.NO_ACCESS,
            )
        if "timeout" in url:
            return FetchedResume(
                source_url=url,
                link_status=LinkAccessStatus.TIMEOUT,
            )
        return FetchedResume(
            source_url=url,
            link_status=LinkAccessStatus.OK,
            content_bytes=url.encode("utf-8"),
            content_type="application/pdf",
            content_hash=f"hash-{url}",
        )


class _RoutingParser:
    def parse(
        self,
        content_bytes: bytes,
        *,
        content_type: str | None = None,
    ) -> ParsedResume:
        del content_type
        marker = content_bytes.decode("utf-8")
        if "scanned" in marker:
            return ParsedResume(is_readable=False, page_count=1)
        if "long" in marker:
            return ParsedResume(
                is_readable=True,
                extracted_text="Skills\nPython, SQL, Git",
                page_count=4,
            )
        if "github-only" in marker:
            return ParsedResume(
                is_readable=True,
                extracted_text=(
                    "Skills\nJava, Spring Boot, SQL, REST APIs, Git, OOP, DSA"
                ),
                page_count=1,
                github_url="https://github.com/fakecandidate",
                github_at_top=True,
                has_projects=False,
                listed_projects_count=0,
            )
        return ParsedResume(
            is_readable=True,
            extracted_text=(
                "Skills\nPython, FastAPI, PostgreSQL, REST APIs, Git, OOP, "
                "DSA\n"
                "Projects\nTask API - https://github.com/fake/tasks"
            ),
            page_count=1,
            project_urls=("https://github.com/fake/tasks",),
            has_projects=True,
            listed_projects_count=1,
        )


class _SpyLinkChecker:
    def __init__(self) -> None:
        self.calls = 0

    def check_url(self, url: str) -> LinkCheckResult:
        self.calls += 1
        return LinkCheckResult(url=url, status=LinkAccessStatus.OK)

    def check_urls(
        self,
        urls: Sequence[str],
    ) -> tuple[LinkCheckResult, ...]:
        self.calls += 1
        return tuple(
            LinkCheckResult(url=u, status=LinkAccessStatus.OK) for u in urls
        )


class _SpyGithubClient:
    def __init__(self) -> None:
        self.calls = 0

    def check_profile(
        self,
        profile_url: str,
        *,
        at_top: bool = False,
    ) -> GithubEvidence:
        self.calls += 1
        return GithubEvidence(
            profile_url=profile_url,
            at_top=at_top,
            check_status=GithubCheckStatus.OK,
            public_repos_count=4,
            non_fork_repos_count=3,
            has_recent_activity=True,
        )


class _RecordingDispatcher:
    def __init__(self, uow: _MemUnitOfWork) -> None:
        self._uow = uow
        self.committed_before_dispatch = False
        self.dispatched: list[tuple[str, UUID, tuple[UUID, ...]]] = []

    def dispatch_candidate_screening(
        self,
        *,
        tenant_id: str,
        batch_run_id: UUID,
        candidate_ids: Sequence[UUID],
    ) -> None:
        self.committed_before_dispatch = self._uow.commits > 0
        self.dispatched.append((tenant_id, batch_run_id, tuple(candidate_ids)))


def _sample_job(job_id: UUID) -> JobTemplate:
    return JobTemplate(
        id=job_id,
        tenant_id="zemonk",
        title="Backend Intern",
        must_have_competencies=(
            "One backend language",
            "Any backend framework",
            "SQL or database basics",
            "REST APIs",
            "Git",
            "OOP and DSA basics",
        ),
    )


def test_screen_candidate_short_circuits_early_and_is_idempotent() -> None:
    uow = _MemUnitOfWork()
    job_id = uuid4()
    uow.jobs.add(_sample_job(job_id))
    long_id = uuid4()
    gh_id = uuid4()
    uow.candidates.add_many(
        (
            Candidate(
                id=long_id,
                tenant_id="zemonk",
                job_id=job_id,
                resume_url="https://drive.google.com/file/d/long-cv/view",
                excel_row_number=2,
                contact=CandidateContact(email="long@example.org"),
            ),
            Candidate(
                id=gh_id,
                tenant_id="zemonk",
                job_id=job_id,
                resume_url="https://drive.google.com/file/d/github-only/view",
                excel_row_number=3,
                contact=CandidateContact(email="gh@example.org"),
            ),
        )
    )
    link_checker = _SpyLinkChecker()
    github_client = _SpyGithubClient()
    fetch_parse = FetchAndParseResume(
        _RoutingFetcher(),
        _RoutingParser(),
        uow,  # type: ignore[arg-type]
    )
    pipeline = ScreenCandidate(
        uow=uow,  # type: ignore[arg-type]
        fetch_and_parse=fetch_parse,
        link_checker=link_checker,
        github_client=github_client,
    )
    ctx = TenantContext(tenant_id="zemonk", user_id="hr-default")

    early_rej = pipeline.execute(ctx, candidate_id=long_id)
    assert early_rej.status is ScreeningStatus.REJECTED
    assert link_checker.calls == 0
    assert github_client.calls == 0

    gh_pass_1 = pipeline.execute(ctx, candidate_id=gh_id)
    gh_pass_2 = pipeline.execute(ctx, candidate_id=gh_id)
    assert gh_pass_1.status is ScreeningStatus.RECOMMENDED
    assert gh_pass_2.status is ScreeningStatus.RECOMMENDED
    assert github_client.calls == 2
    assert len(uow.screening_results.outcomes) == 2


def test_batch_of_250_fake_resumes_completes_with_failure_isolation() -> None:
    uow = _MemUnitOfWork()
    job_id = uuid4()
    uow.jobs.add(_sample_job(job_id))

    candidates: list[Candidate] = []
    for idx in range(250):
        if idx in {12, 87, 211}:
            url = f"https://drive.google.com/file/d/crash-{idx}/view"
        elif idx % 10 == 0:
            url = f"https://drive.google.com/file/d/private-{idx}/view"
        elif idx % 10 == 1:
            url = f"https://drive.google.com/file/d/scanned-{idx}/view"
        elif idx % 10 == 2:
            url = f"https://drive.google.com/file/d/timeout-{idx}/view"
        elif idx % 10 == 3:
            url = f"https://drive.google.com/file/d/long-{idx}/view"
        else:
            url = f"https://drive.google.com/file/d/pass-{idx}/view"

        candidates.append(
            Candidate(
                id=uuid4(),
                tenant_id="zemonk",
                job_id=job_id,
                resume_url=url,
                excel_row_number=idx + 2,
                name=f"Fake Student {idx}",
                contact=CandidateContact(email=f"fake{idx}@example.org"),
            )
        )
    uow.candidates.add_many(candidates)

    dispatcher = _RecordingDispatcher(uow)
    starter = StartScreeningBatch(uow, dispatcher)  # type: ignore[arg-type]
    ctx = TenantContext(tenant_id="zemonk", user_id="hr-default")
    batch = starter.execute(ctx, job_id=job_id)

    assert dispatcher.committed_before_dispatch is True
    assert batch.total_candidates == 250
    assert len(dispatcher.dispatched) == 1
    _, batch_id, queued_ids = dispatcher.dispatched[0]
    assert len(queued_ids) == 250

    pipeline = ScreenCandidate(
        uow=uow,  # type: ignore[arg-type]
        fetch_and_parse=FetchAndParseResume(
            _RoutingFetcher(),
            _RoutingParser(),
            uow,  # type: ignore[arg-type]
        ),
        link_checker=_SpyLinkChecker(),
        github_client=_SpyGithubClient(),
    )
    for cid in queued_ids:
        pipeline.execute(ctx, candidate_id=cid, batch_run_id=batch_id)

    final_batch = uow.batch_runs.get_by_id("zemonk", batch_id)
    assert final_batch is not None
    assert final_batch.status is BatchRunStatus.COMPLETED
    assert final_batch.processed_count == 250
    assert (
        final_batch.recommended_count
        + final_batch.rejected_count
        + final_batch.needs_review_count
    ) == 250
    for crash_idx in (12, 87, 211):
        crash_outcome = uow.screening_results.outcomes[candidates[crash_idx].id]
        assert crash_outcome.status is ScreeningStatus.NEEDS_REVIEW
        assert crash_outcome.failed_rule == "pipeline_error"

    resumed_batch = starter.execute(ctx, job_id=job_id, resume_only=True)
    assert resumed_batch.status is BatchRunStatus.COMPLETED
    assert len(dispatcher.dispatched) == 1
