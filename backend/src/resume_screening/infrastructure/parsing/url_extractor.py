"""Pure resume URL extraction and section structure analysis helpers."""

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from resume_screening.domain.skill_matching import split_resume_sections

_HTTP_URL_RE = re.compile(r"https?://[^\s<>()\"'\]]+", re.IGNORECASE)
_BARE_GITHUB_RE = re.compile(
    r"(?<![/\w])(?:www\.)?github\.com/[a-zA-Z0-9-]+(?:/[a-zA-Z0-9._-]+)?",
    re.IGNORECASE,
)
_PROJECTS_HEADING_RE = re.compile(
    r"^\s*(?:projects?|personal\s+projects?|academic\s+projects?|"
    r"key\s+projects?)\s*:?\s*$",
    re.IGNORECASE,
)
_SECTION_HEADING_RE = re.compile(
    r"^\s*(?:technical\s+skills|core\s+competencies|skills|tech\s+stack|"
    r"technologies|tools\s*(?:&|and)\s*technologies|"
    r"experience|work\s+experience|internships?|employment|"
    r"education|certifications?|achievements?|summary|objective|"
    r"publications?|coursework|extracurriculars?)\s*:?\s*$",
    re.IGNORECASE,
)
_NUMBERED_ITEM_RE = re.compile(r"^\s*\d+[.)]\s+\S+")

_RESERVED_GITHUB_ROOTS = frozenset(
    {
        "about",
        "collections",
        "contact",
        "enterprise",
        "events",
        "explore",
        "features",
        "issues",
        "login",
        "marketplace",
        "new",
        "notifications",
        "orgs",
        "pricing",
        "pulls",
        "search",
        "security",
        "settings",
        "signup",
        "sponsors",
        "topics",
        "trending",
    }
)
_NON_PROJECT_HOSTS = frozenset(
    {
        "linkedin.com",
        "www.linkedin.com",
        "twitter.com",
        "x.com",
        "leetcode.com",
        "hackerrank.com",
        "codechef.com",
        "codeforces.com",
        "geeksforgeeks.org",
        "auth.geeksforgeeks.org",
        "drive.google.com",
        "docs.google.com",
    }
)


@dataclass(frozen=True)
class ResumeStructureSummary:
    """Extracted links, GitHub metadata, and section splits from resume text."""

    skills_section_text: str
    experience_projects_text: str
    extracted_urls: tuple[str, ...] = field(default_factory=tuple)
    project_urls: tuple[str, ...] = field(default_factory=tuple)
    github_url: str | None = None
    github_at_top: bool = False
    has_projects: bool = False
    listed_projects_count: int = 0


def _clean_url(raw_url: str) -> str:
    """Trim trailing punctuation from regex-matched URLs."""
    cleaned = raw_url.strip().rstrip(".,;:!?)\"]'")
    lowered = cleaned.lower()
    if lowered.startswith(("github.com/", "www.github.com/")):
        cleaned = f"https://{cleaned}"
    return cleaned


def extract_urls(
    text: str,
    embedded_urls: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Combine embedded document hyperlinks and text URLs without duplicates."""
    ordered: list[str] = []
    seen: set[str] = set()

    def _add(candidate: str) -> None:
        cleaned = _clean_url(candidate)
        if not cleaned or cleaned.lower().startswith("mailto:"):
            return
        parsed = urlsplit(cleaned)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            return
        if cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)

    for url in embedded_urls:
        _add(url)
    for match in _HTTP_URL_RE.findall(text):
        _add(match)
    for match in _BARE_GITHUB_RE.findall(text):
        _add(match)

    return tuple(ordered)


def _is_github_profile_url(url: str) -> bool:
    """Return True if URL points to a GitHub user profile root."""
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host not in {"github.com", "www.github.com"}:
        return False
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 1:
        return False
    return parts[0].lower() not in _RESERVED_GITHUB_ROOTS


def _is_github_repo_url(url: str) -> bool:
    """Return True if URL points to a specific GitHub repository."""
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host not in {"github.com", "www.github.com"}:
        return False
    parts = [part for part in parsed.path.split("/") if part]
    return len(parts) >= 2 and parts[0].lower() not in _RESERVED_GITHUB_ROOTS


def _extract_projects_section(text: str) -> str:
    """Extract text belonging to the Projects section, if present."""
    lines: list[str] = []
    in_projects = False
    for line in text.splitlines():
        if _PROJECTS_HEADING_RE.match(line):
            in_projects = True
            continue
        if in_projects and _SECTION_HEADING_RE.match(line):
            break
        if in_projects:
            lines.append(line)
    return "\n".join(lines).strip()


def _is_top_header_block(
    text: str,
    github_url: str,
    *,
    is_embedded: bool = False,
) -> bool:
    """Check if GitHub profile appears in the top header block of the CV."""
    top_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if _PROJECTS_HEADING_RE.match(stripped) or _SECTION_HEADING_RE.match(
            stripped
        ):
            break
        top_lines.append(stripped)
        if len(top_lines) >= 12:
            break

    top_block = "\n".join(top_lines).lower()
    parsed = urlsplit(github_url)
    needle = f"github.com{parsed.path}".lower().rstrip("/")
    if needle in top_block:
        return True
    return is_embedded and ("github" in top_block or needle not in text.lower())


def analyze_resume_structure(
    text: str,
    embedded_urls: tuple[str, ...] = (),
) -> ResumeStructureSummary:
    """Analyze resume text and links into structured evidence fields."""
    sections = split_resume_sections(text)
    all_urls = extract_urls(text, embedded_urls)

    embedded_url_set = set(extract_urls("", embedded_urls))

    github_profile_url: str | None = None
    for url in all_urls:
        if _is_github_profile_url(url):
            github_profile_url = url
            break

    github_at_top = (
        _is_top_header_block(
            text,
            github_profile_url,
            is_embedded=github_profile_url in embedded_url_set,
        )
        if github_profile_url is not None
        else False
    )

    projects_text = _extract_projects_section(text)
    project_section_urls = extract_urls(projects_text) if projects_text else ()
    has_projects_section = bool(projects_text)

    project_urls: list[str] = []
    for url in all_urls:
        if url == github_profile_url:
            continue
        host = (urlsplit(url).hostname or "").lower()
        if host in _NON_PROJECT_HOSTS:
            continue
        if (
            _is_github_repo_url(url)
            or url in project_section_urls
            or (has_projects_section and url in embedded_url_set)
        ) and url not in project_urls:
            project_urls.append(url)

    numbered_items = sum(
        1
        for line in projects_text.splitlines()
        if _NUMBERED_ITEM_RE.match(line)
    )
    has_projects = has_projects_section or bool(project_urls)
    listed_projects_count = 0
    if has_projects:
        listed_projects_count = max(
            len(project_urls),
            numbered_items,
            1 if projects_text else 0,
        )

    return ResumeStructureSummary(
        skills_section_text=sections.skills_text,
        experience_projects_text=sections.other_text,
        extracted_urls=all_urls,
        project_urls=tuple(project_urls),
        github_url=github_profile_url,
        github_at_top=github_at_top,
        has_projects=has_projects,
        listed_projects_count=listed_projects_count,
    )
