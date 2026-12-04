"""Immutable evidence snapshots gathered from I/O layers for pure rules."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class LinkAccessStatus(StrEnum):
    """Result of probing an external resume or project URL."""

    OK = "ok"
    NO_ACCESS = "no_access"
    NOT_FOUND = "not_found"
    BROKEN = "broken"
    UNSUPPORTED_HOST = "unsupported_host"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    SERVER_ERROR = "server_error"


class GithubCheckStatus(StrEnum):
    """Outcome of verifying a candidate GitHub profile via the GitHub API."""

    OK = "ok"
    NOT_FOUND = "not_found"
    INVALID_URL = "invalid_url"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    SERVER_ERROR = "server_error"


@dataclass(frozen=True)
class LinkCheckResult:
    """Status of a single checked project URL."""

    url: str
    status: LinkAccessStatus
    detail: str | None = None


@dataclass(frozen=True)
class GithubEvidence:
    """GitHub profile verification data extracted before rule evaluation."""

    profile_url: str | None = None
    at_top: bool = False
    check_status: GithubCheckStatus | None = None
    public_repos_count: int = 0
    non_fork_repos_count: int = 0
    has_recent_activity: bool = False
    last_activity_at: datetime | None = None


@dataclass(frozen=True)
class ResumeEvidence:
    """Pure snapshot of fetched and parsed resume data for rule checks."""

    resume_url: str
    link_status: LinkAccessStatus = LinkAccessStatus.OK
    is_readable: bool = True
    extracted_text: str = ""
    page_count: int | None = None
    skills_section_text: str | None = None
    experience_projects_text: str | None = None
    excel_phone: str | None = None
    excel_email: str | None = None
    has_projects: bool = False
    listed_projects_count: int = 0
    project_links: tuple[LinkCheckResult, ...] = field(default_factory=tuple)
    github: GithubEvidence = GithubEvidence()
