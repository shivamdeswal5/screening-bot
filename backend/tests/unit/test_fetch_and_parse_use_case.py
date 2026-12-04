"""Unit tests for FetchAndParseResume Cache-Aside and failure handling."""

from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

from resume_screening.application.ports import (
    FetchedResume,
    ParsedResume,
    ResumeExtractRecord,
)
from resume_screening.application.use_cases import FetchAndParseResume
from resume_screening.domain.entities import LinkAccessStatus, TenantContext


class _FakeFetcher:
    def __init__(self, result: FetchedResume) -> None:
        self._result = result

    def fetch(self, url: str) -> FetchedResume:
        del url
        return self._result


class _CountingParser:
    def __init__(self, parsed: ParsedResume) -> None:
        self._parsed = parsed
        self.calls = 0

    def parse(
        self,
        content_bytes: bytes,
        *,
        content_type: str | None = None,
    ) -> ParsedResume:
        del content_bytes, content_type
        self.calls += 1
        return self._parsed


class _FakeExtractRepo:
    def __init__(self) -> None:
        self.records: dict[UUID, ResumeExtractRecord] = {}

    def get_by_content_hash(
        self,
        tenant_id: str,
        content_hash: str,
    ) -> ResumeExtractRecord | None:
        for record in self.records.values():
            if (
                record.tenant_id == tenant_id
                and record.content_hash == content_hash
            ):
                return record
        return None

    def upsert_for_candidate(self, record: ResumeExtractRecord) -> None:
        self.records[record.candidate_id] = record


class _FakeUnusedRepo:
    pass


class _FakeUoW:
    def __init__(self) -> None:
        self.jobs = _FakeUnusedRepo()
        self.candidates = _FakeUnusedRepo()
        self.column_mappings = _FakeUnusedRepo()
        self.screening_results = _FakeUnusedRepo()
        self.resume_extracts = _FakeExtractRepo()
        self.batch_runs = _FakeUnusedRepo()
        self.overrides = _FakeUnusedRepo()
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


def test_fetch_and_parse_uses_sha256_cache_per_tenant() -> None:
    uow = _FakeUoW()
    fetcher = _FakeFetcher(
        FetchedResume(
            source_url="https://drive.google.com/file/d/fake/view",
            link_status=LinkAccessStatus.OK,
            content_bytes=b"%PDF-1.4 fake",
            content_type="application/pdf",
            content_hash="abc123",
        )
    )
    parser = _CountingParser(
        ParsedResume(
            is_readable=True,
            extracted_text=(
                "Fake Candidate\n"
                "https://github.com/fakeuser\n"
                "Skills\nPython, SQL, Git\n"
            ),
            page_count=1,
            github_url="https://github.com/fakeuser",
            github_at_top=True,
        )
    )
    use_case = FetchAndParseResume(fetcher, parser, uow)  # type: ignore[arg-type]
    ctx_a = TenantContext(tenant_id="zemonk", user_id="hr-default")
    ctx_b = TenantContext(tenant_id="other-co", user_id="hr-other")

    first = use_case.execute(
        ctx_a,
        candidate_id=uuid4(),
        resume_url="https://drive.google.com/file/d/fake/view",
    )
    assert first.cache_hit is False
    assert parser.calls == 1

    second = use_case.execute(
        ctx_a,
        candidate_id=uuid4(),
        resume_url="https://drive.google.com/file/d/fake/view",
    )
    assert second.cache_hit is True
    assert second.parsed is not None
    assert second.parsed.github_url == "https://github.com/fakeuser"
    assert parser.calls == 1

    other_tenant = use_case.execute(
        ctx_b,
        candidate_id=uuid4(),
        resume_url="https://drive.google.com/file/d/fake/view",
    )
    assert other_tenant.cache_hit is False
    assert parser.calls == 2


def test_fetch_and_parse_skips_parser_when_link_fails() -> None:
    uow = _FakeUoW()
    fetcher = _FakeFetcher(
        FetchedResume(
            source_url="https://drive.google.com/file/d/priv/view",
            link_status=LinkAccessStatus.NO_ACCESS,
            detail="Private",
        )
    )
    parser = _CountingParser(ParsedResume(is_readable=True))
    use_case = FetchAndParseResume(fetcher, parser, uow)  # type: ignore[arg-type]

    result = use_case.execute(
        TenantContext(tenant_id="zemonk", user_id="hr-default"),
        candidate_id=uuid4(),
        resume_url="https://drive.google.com/file/d/priv/view",
    )

    assert result.link_status is LinkAccessStatus.NO_ACCESS
    assert result.parsed is None
    assert parser.calls == 0
    assert uow.commits == 0
