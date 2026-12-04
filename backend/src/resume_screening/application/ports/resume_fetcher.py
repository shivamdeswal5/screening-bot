"""Resume fetcher port and fetched payload data structure."""

from dataclasses import dataclass
from typing import Protocol

from resume_screening.domain.entities.resume_evidence import LinkAccessStatus


@dataclass(frozen=True)
class FetchedResume:
    """Outcome of downloading a candidate's resume from an external URL."""

    source_url: str
    link_status: LinkAccessStatus
    content_bytes: bytes = b""
    content_type: str | None = None
    content_hash: str | None = None
    detail: str | None = None


class ResumeFetcher(Protocol):
    """Port for fetching public resume bytes from supported link hosts."""

    def fetch(self, url: str) -> FetchedResume:
        """Fetch a resume URL and return bytes plus normalized access status."""
        ...
