"""Unit tests for GithubApiClient ACL, rate-limit handling, and caching."""

from datetime import UTC, datetime, timedelta

import httpx
from tenacity import wait_none

from resume_screening.domain.entities.resume_evidence import GithubCheckStatus
from resume_screening.infrastructure.fetchers import SafeHttpClient
from resume_screening.infrastructure.github import (
    GITHUB_ALLOWED_HOSTS,
    GithubApiClient,
    parse_github_username,
)


class _InMemoryTtlCache:
    def __init__(self) -> None:
        self.store: dict[str, tuple[str, int]] = {}

    def get(self, key: str) -> str | None:
        item = self.store.get(key)
        return item[0] if item is not None else None

    def set(self, key: str, value: str, *, ttl_seconds: int) -> None:
        self.store[key] = (value, ttl_seconds)


def _public_dns(_host: str) -> list[str]:
    return ["140.82.121.6"]


def _make_client(
    handler: object,
    *,
    cache: _InMemoryTtlCache | None = None,
    token: str | None = None,
) -> GithubApiClient:
    http = SafeHttpClient(
        allowed_hosts=GITHUB_ALLOWED_HOSTS,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(handler),  # type: ignore[arg-type]
        dns_resolver=_public_dns,
    )
    return GithubApiClient(
        http_client=http,
        github_token=token,
        cache=cache,
        cache_ttl_seconds=3600,
    )


def test_parse_github_username_handles_valid_and_invalid_urls() -> None:
    assert (
        parse_github_username("https://github.com/fake-student-01")
        == "fake-student-01"
    )
    assert (
        parse_github_username("https://www.github.com/FakeUser/") == "FakeUser"
    )
    assert parse_github_username("https://github.com/fake-student/repo") is None
    assert parse_github_username("https://github.com/explore") is None
    assert parse_github_username("https://gitlab.com/fakeuser") is None


def test_github_client_counts_non_fork_repos_activity_and_caches() -> None:
    cache = _InMemoryTtlCache()
    calls = 0
    recent_iso = (datetime.now(UTC) - timedelta(days=5)).isoformat()

    def _handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.headers.get("authorization") == "Bearer fake-token"
        if request.url.path == "/users/fakestudent":
            return httpx.Response(200, json={"public_repos": 3})
        return httpx.Response(
            200,
            json=[
                {"fork": False, "pushed_at": recent_iso},
                {"fork": True, "pushed_at": recent_iso},
                {"fork": False, "pushed_at": "2022-01-01T00:00:00Z"},
            ],
        )

    client = _make_client(_handler, cache=cache, token="fake-token")
    first = client.check_profile(
        "https://github.com/fakestudent",
        at_top=True,
    )

    assert first.check_status is GithubCheckStatus.OK
    assert first.at_top is True
    assert first.public_repos_count == 3
    assert first.non_fork_repos_count == 2
    assert first.has_recent_activity is True
    assert calls == 2

    second = client.check_profile(
        "https://github.com/fakestudent",
        at_top=False,
    )
    assert second.check_status is GithubCheckStatus.OK
    assert second.at_top is False
    assert second.non_fork_repos_count == 2
    assert calls == 2


def test_github_client_does_not_cache_rate_limits_or_timeouts() -> None:
    cache = _InMemoryTtlCache()

    rate_limited_client = _make_client(
        lambda _: httpx.Response(
            403,
            headers={"x-ratelimit-remaining": "0"},
            json={"message": "API rate limit exceeded"},
        ),
        cache=cache,
    )
    rate_res = rate_limited_client.check_profile(
        "https://github.com/fakestudent",
        at_top=True,
    )
    assert rate_res.check_status is GithubCheckStatus.RATE_LIMITED
    assert cache.store == {}

    def _timeout(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_client = _make_client(_timeout, cache=cache)
    timeout_res = timeout_client.check_profile(
        "https://github.com/fakestudent",
        at_top=True,
    )
    assert timeout_res.check_status is GithubCheckStatus.TIMEOUT
    assert cache.store == {}


def test_github_client_caches_not_found_and_flags_invalid_url() -> None:
    cache = _InMemoryTtlCache()
    calls = 0

    def _not_found(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(404, json={"message": "Not Found"})

    client = _make_client(_not_found, cache=cache)
    res_1 = client.check_profile("https://github.com/ghost-user-999")
    res_2 = client.check_profile("https://github.com/ghost-user-999")

    assert res_1.check_status is GithubCheckStatus.NOT_FOUND
    assert res_2.check_status is GithubCheckStatus.NOT_FOUND
    assert calls == 1

    invalid = client.check_profile("https://github.com/ghost/repo")
    assert invalid.check_status is GithubCheckStatus.INVALID_URL
