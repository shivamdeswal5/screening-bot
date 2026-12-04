"""GitHub REST API v3 client implementing the GithubClient port."""

import json
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import quote, urlsplit

import httpx
import structlog

from resume_screening.application.ports.ttl_cache import TtlCache
from resume_screening.domain.entities.resume_evidence import (
    GithubCheckStatus,
    GithubEvidence,
)
from resume_screening.infrastructure.fetchers.safe_http_client import (
    BlockedUrlError,
    HttpResolutionError,
    HttpResponseData,
    SafeHttpClient,
)

GITHUB_ALLOWED_HOSTS: frozenset[str] = frozenset({"api.github.com"})
_GITHUB_WEB_HOSTS = frozenset({"github.com", "www.github.com"})
_USERNAME_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$")
_RESERVED_USERNAMES = frozenset(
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
_CACHEABLE_STATUSES = frozenset(
    {GithubCheckStatus.OK, GithubCheckStatus.NOT_FOUND}
)
_RECENT_ACTIVITY_DAYS = 180
logger = structlog.get_logger(__name__)


def parse_github_username(profile_url: str) -> str | None:
    """Extract a valid GitHub username from a profile URL, or return None."""
    cleaned = profile_url.strip()
    if not cleaned:
        return None
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        return None
    host = (parsed.hostname or "").lower()
    if host not in _GITHUB_WEB_HOSTS:
        return None

    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 1:
        return None

    username = parts[0]
    if username.lower() in _RESERVED_USERNAMES:
        return None
    if not _USERNAME_RE.match(username):
        return None
    return username


def _is_github_rate_limit(response: HttpResponseData) -> bool:
    """Return True if a GitHub API response indicates rate limiting."""
    if response.status_code == 429:
        return True
    if response.status_code == 403:
        remaining = response.headers.get("x-ratelimit-remaining")
        if remaining == "0":
            return True
        body_lower = response.content.decode("utf-8", errors="ignore").lower()
        return "rate limit" in body_lower
    return False


def _parse_iso_timestamp(value: object) -> datetime | None:
    """Parse a GitHub ISO-8601 UTC timestamp string safely."""
    if not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class GithubApiClient:
    """Verifies GitHub accounts, non-fork repos, and activity with caching."""

    def __init__(
        self,
        *,
        http_client: SafeHttpClient,
        github_token: str | None = None,
        cache: TtlCache | None = None,
        cache_ttl_seconds: int = 3600,
    ) -> None:
        """Initialize with SSRF-safe HTTP client, optional PAT, and cache."""
        self._http = http_client
        self._token = (github_token or "").strip()
        self._cache = cache
        self._cache_ttl_seconds = cache_ttl_seconds

    def check_profile(
        self,
        profile_url: str,
        *,
        at_top: bool = False,
    ) -> GithubEvidence:
        """Check GitHub profile via REST API with optional TTL caching."""
        username = parse_github_username(profile_url)
        if username is None:
            return GithubEvidence(
                profile_url=profile_url,
                at_top=at_top,
                check_status=GithubCheckStatus.INVALID_URL,
            )

        cache_key = f"github:profile:{username.lower()}"
        if self._cache is not None:
            cached = self._read_cache(
                cache_key,
                profile_url=profile_url,
                at_top=at_top,
            )
            if cached is not None:
                logger.info(
                    "github_check_cache_hit",
                    check_status=cached.check_status.value
                    if cached.check_status
                    else None,
                )
                return cached

        headers = self._build_headers()
        encoded_user = quote(username, safe="")
        user_url = f"https://api.github.com/users/{encoded_user}"
        user_resp, failure_status = self._safe_get(user_url, headers=headers)
        if failure_status is not None:
            return GithubEvidence(
                profile_url=profile_url,
                at_top=at_top,
                check_status=failure_status,
            )
        assert user_resp is not None

        if user_resp.status_code == 404:
            evidence = GithubEvidence(
                profile_url=profile_url,
                at_top=at_top,
                check_status=GithubCheckStatus.NOT_FOUND,
            )
            self._write_cache(cache_key, evidence)
            return evidence

        if _is_github_rate_limit(user_resp) or user_resp.status_code == 403:
            return GithubEvidence(
                profile_url=profile_url,
                at_top=at_top,
                check_status=GithubCheckStatus.RATE_LIMITED,
            )

        if user_resp.status_code >= 500 or user_resp.status_code != 200:
            return GithubEvidence(
                profile_url=profile_url,
                at_top=at_top,
                check_status=GithubCheckStatus.SERVER_ERROR,
            )

        try:
            user_data = json.loads(user_resp.content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return GithubEvidence(
                profile_url=profile_url,
                at_top=at_top,
                check_status=GithubCheckStatus.SERVER_ERROR,
            )

        public_repos = int(user_data.get("public_repos") or 0)
        non_fork_count = 0
        has_recent_activity = False
        last_activity_at: datetime | None = None

        if public_repos > 0:
            (
                non_fork_count,
                has_recent_activity,
                last_activity_at,
            ) = self._inspect_repos(encoded_user, headers=headers)

        evidence = GithubEvidence(
            profile_url=profile_url,
            at_top=at_top,
            check_status=GithubCheckStatus.OK,
            public_repos_count=public_repos,
            non_fork_repos_count=non_fork_count,
            has_recent_activity=has_recent_activity,
            last_activity_at=last_activity_at,
        )
        self._write_cache(cache_key, evidence)
        logger.info(
            "github_check_completed",
            check_status=GithubCheckStatus.OK.value,
            public_repos_count=public_repos,
            non_fork_repos_count=non_fork_count,
        )
        return evidence

    def _inspect_repos(
        self,
        encoded_user: str,
        *,
        headers: dict[str, str],
    ) -> tuple[int, bool, datetime | None]:
        """Fetch owner repositories to count non-forks and recent pushes."""
        repos_url = (
            f"https://api.github.com/users/{encoded_user}/repos"
            "?type=owner&sort=pushed&per_page=100"
        )
        repos_resp, failure_status = self._safe_get(repos_url, headers=headers)
        if (
            failure_status is not None
            or repos_resp is None
            or repos_resp.status_code != 200
        ):
            return 0, False, None

        try:
            repos_payload = json.loads(repos_resp.content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return 0, False, None

        if not isinstance(repos_payload, list):
            return 0, False, None

        non_fork_count = 0
        latest_push: datetime | None = None
        for repo in repos_payload:
            if not isinstance(repo, dict):
                continue
            if not repo.get("fork", False):
                non_fork_count += 1
            pushed = _parse_iso_timestamp(repo.get("pushed_at"))
            if pushed is not None and (
                latest_push is None or pushed > latest_push
            ):
                latest_push = pushed

        cutoff = datetime.now(UTC) - timedelta(days=_RECENT_ACTIVITY_DAYS)
        recent = latest_push is not None and latest_push >= cutoff
        return non_fork_count, recent, latest_push

    def _build_headers(self) -> dict[str, str]:
        """Build GitHub REST API request headers."""
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "resume-screening-bot/0.1",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _safe_get(
        self,
        url: str,
        *,
        headers: dict[str, str],
    ) -> tuple[HttpResponseData | None, GithubCheckStatus | None]:
        """Execute HTTP GET and normalize transport failures."""
        try:
            return self._http.get(url, headers=headers), None
        except httpx.TimeoutException:
            return None, GithubCheckStatus.TIMEOUT
        except BlockedUrlError:
            return None, GithubCheckStatus.INVALID_URL
        except (HttpResolutionError, httpx.TransportError):
            return None, GithubCheckStatus.SERVER_ERROR

    def _read_cache(
        self,
        cache_key: str,
        *,
        profile_url: str,
        at_top: bool,
    ) -> GithubEvidence | None:
        """Deserialize cached GitHub API outcome if present."""
        if self._cache is None:
            return None
        raw = self._cache.get(cache_key)
        if raw is None:
            return None
        try:
            data = json.loads(raw)
            status = GithubCheckStatus(data["check_status"])
        except (ValueError, KeyError, TypeError):
            return None

        return GithubEvidence(
            profile_url=profile_url,
            at_top=at_top,
            check_status=status,
            public_repos_count=int(data.get("public_repos_count", 0)),
            non_fork_repos_count=int(data.get("non_fork_repos_count", 0)),
            has_recent_activity=bool(data.get("has_recent_activity", False)),
            last_activity_at=_parse_iso_timestamp(data.get("last_activity_at")),
        )

    def _write_cache(self, cache_key: str, evidence: GithubEvidence) -> None:
        """Store conclusive GitHub outcomes in TTL cache."""
        if (
            self._cache is None
            or evidence.check_status not in _CACHEABLE_STATUSES
        ):
            return
        payload = json.dumps(
            {
                "check_status": evidence.check_status.value,
                "public_repos_count": evidence.public_repos_count,
                "non_fork_repos_count": evidence.non_fork_repos_count,
                "has_recent_activity": evidence.has_recent_activity,
                "last_activity_at": (
                    evidence.last_activity_at.isoformat()
                    if evidence.last_activity_at is not None
                    else None
                ),
            }
        )
        self._cache.set(
            cache_key,
            payload,
            ttl_seconds=self._cache_ttl_seconds,
        )
