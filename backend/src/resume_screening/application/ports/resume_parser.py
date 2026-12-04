"""Resume parser port and parsed resume snapshot."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class ParsedResume:
    """Normalized text, metadata, and extracted links from a resume file."""

    is_readable: bool
    extracted_text: str = ""
    page_count: int | None = None
    skills_section_text: str | None = None
    experience_projects_text: str | None = None
    extracted_urls: tuple[str, ...] = field(default_factory=tuple)
    project_urls: tuple[str, ...] = field(default_factory=tuple)
    github_url: str | None = None
    github_at_top: bool = False
    has_projects: bool = False
    listed_projects_count: int = 0


class ResumeParser(Protocol):
    """Port for parsing PDF and DOCX resume payloads."""

    def parse(
        self,
        content_bytes: bytes,
        *,
        content_type: str | None = None,
    ) -> ParsedResume:
        """Parse raw document bytes into text, page count, and links."""
        ...
