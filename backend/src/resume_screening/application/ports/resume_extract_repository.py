"""Repository port for persisting and caching parsed resume extracts."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class ResumeExtractRecord:
    """Stored parsed resume snapshot scoped to a tenant and candidate."""

    candidate_id: UUID
    tenant_id: str
    content_hash: str | None = None
    page_count: int | None = None
    extracted_text: str | None = None
    skills_found: tuple[str, ...] = field(default_factory=tuple)
    project_links: tuple[str, ...] = field(default_factory=tuple)
    github_url: str | None = None
    fetched_at: datetime | None = None


class ResumeExtractRepository(Protocol):
    """Tenant-scoped persistence and Cache-Aside port for resume extracts."""

    def get_by_content_hash(
        self,
        tenant_id: str,
        content_hash: str,
    ) -> ResumeExtractRecord | None:
        """Return a cached extract matching tenant_id and SHA-256 hash."""
        ...

    def upsert_for_candidate(self, record: ResumeExtractRecord) -> None:
        """Insert or replace the parsed extract for a candidate."""
        ...
