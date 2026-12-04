"""Use case for fetching, content-hash caching, and parsing a resume."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import structlog

from resume_screening.application.ports.resume_extract_repository import (
    ResumeExtractRecord,
)
from resume_screening.application.ports.resume_fetcher import ResumeFetcher
from resume_screening.application.ports.resume_parser import (
    ParsedResume,
    ResumeParser,
)
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.domain.entities.resume_evidence import LinkAccessStatus
from resume_screening.domain.entities.tenant_context import TenantContext
from resume_screening.infrastructure.parsing.url_extractor import (
    analyze_resume_structure,
)

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class FetchAndParseResult:
    """Outcome of fetching and parsing a candidate's resume."""

    link_status: LinkAccessStatus
    parsed: ParsedResume | None = None
    content_hash: str | None = None
    cache_hit: bool = False
    detail: str | None = None


def _restore_parsed_from_cache(cached: ResumeExtractRecord) -> ParsedResume:
    """Rebuild a ParsedResume snapshot from a cached database extract."""
    text = cached.extracted_text or ""
    if not text.strip():
        return ParsedResume(is_readable=False, page_count=cached.page_count)

    embedded = tuple(
        url for url in (*cached.project_links, cached.github_url) if url
    )
    summary = analyze_resume_structure(text, embedded_urls=embedded)
    return ParsedResume(
        is_readable=True,
        extracted_text=text,
        page_count=cached.page_count,
        skills_section_text=summary.skills_section_text,
        experience_projects_text=summary.experience_projects_text,
        extracted_urls=summary.extracted_urls,
        project_urls=cached.project_links or summary.project_urls,
        github_url=cached.github_url or summary.github_url,
        github_at_top=summary.github_at_top,
        has_projects=summary.has_projects or bool(cached.project_links),
        listed_projects_count=max(
            summary.listed_projects_count,
            len(cached.project_links),
        ),
    )


class FetchAndParseResume:
    """Fetches a resume URL, checks SHA-256 cache, and parses document bytes."""

    def __init__(
        self,
        fetcher: ResumeFetcher,
        parser: ResumeParser,
        uow: UnitOfWork,
    ) -> None:
        """Initialize with fetcher, parser, and Unit of Work ports."""
        self._fetcher = fetcher
        self._parser = parser
        self._uow = uow

    def execute(
        self,
        context: TenantContext,
        *,
        candidate_id: UUID,
        resume_url: str,
    ) -> FetchAndParseResult:
        """Fetch and parse a resume with tenant-scoped SHA-256 cache-aside."""
        fetched = self._fetcher.fetch(resume_url)
        if fetched.link_status is not LinkAccessStatus.OK:
            logger.info(
                "resume_fetch_failed",
                tenant_id=context.tenant_id,
                candidate_id=str(candidate_id),
                link_status=fetched.link_status.value,
            )
            return FetchAndParseResult(
                link_status=fetched.link_status,
                detail=fetched.detail,
            )

        now = datetime.now(UTC)
        parsed: ParsedResume | None = None
        cache_hit = False

        with self._uow as uow:
            if fetched.content_hash:
                cached = uow.resume_extracts.get_by_content_hash(
                    context.tenant_id,
                    fetched.content_hash,
                )
                if cached is not None:
                    parsed = _restore_parsed_from_cache(cached)
                    cache_hit = True

            if parsed is None:
                parsed = self._parser.parse(
                    fetched.content_bytes,
                    content_type=fetched.content_type,
                )

            uow.resume_extracts.upsert_for_candidate(
                ResumeExtractRecord(
                    candidate_id=candidate_id,
                    tenant_id=context.tenant_id,
                    content_hash=fetched.content_hash,
                    page_count=parsed.page_count,
                    extracted_text=parsed.extracted_text or None,
                    skills_found=(),
                    project_links=parsed.project_urls,
                    github_url=parsed.github_url,
                    fetched_at=now,
                )
            )
            uow.commit()

        logger.info(
            "resume_fetched_and_parsed",
            tenant_id=context.tenant_id,
            candidate_id=str(candidate_id),
            cache_hit=cache_hit,
            is_readable=parsed.is_readable,
            page_count=parsed.page_count,
        )
        return FetchAndParseResult(
            link_status=LinkAccessStatus.OK,
            parsed=parsed,
            content_hash=fetched.content_hash,
            cache_hit=cache_hit,
            detail=fetched.detail,
        )
