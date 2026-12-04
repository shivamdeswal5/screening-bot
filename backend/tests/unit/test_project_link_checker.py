"""Unit tests for HttpProjectLinkChecker timeout/retry, SSRF, and cache."""

import httpx
from tenacity import wait_none

from resume_screening.domain.entities.resume_evidence import LinkAccessStatus
from resume_screening.infrastructure.fetchers import (
    HttpProjectLinkChecker,
    SafeHttpClient,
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
    return ["93.184.216.34"]


def _make_checker(
    handler: object,
    *,
    cache: _InMemoryTtlCache | None = None,
) -> HttpProjectLinkChecker:
    http = SafeHttpClient(
        allowed_hosts=None,
        allowed_schemes=frozenset({"http", "https"}),
        timeout_seconds=20.0,
        max_attempts=2,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(handler),  # type: ignore[arg-type]
        dns_resolver=_public_dns,
    )
    return HttpProjectLinkChecker(
        http_client=http,
        cache=cache,
        cache_ttl_seconds=1800,
    )


def test_project_link_checker_retries_once_for_slow_free_tier_host() -> None:
    cache = _InMemoryTtlCache()
    attempts = 0

    def _cold_start(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        del request
        attempts += 1
        if attempts == 1:
            raise httpx.ReadTimeout("free tier waking up")
        return httpx.Response(200, content=b"<html>ok</html>")

    checker = _make_checker(_cold_start, cache=cache)
    res = checker.check_url("https://student-app.onrender.com")

    assert res.status is LinkAccessStatus.OK
    assert attempts == 2

    cached = checker.check_url("https://student-app.onrender.com")
    assert cached.status is LinkAccessStatus.OK
    assert attempts == 2


def test_project_link_checker_maps_broken_timeout_and_ssrf_redirects() -> None:
    cache = _InMemoryTtlCache()

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "ssrf.example.com":
            return httpx.Response(
                302,
                headers={"Location": "http://127.0.0.1:8000/internal"},
            )
        if request.url.host == "missing.example.com":
            return httpx.Response(404)
        if request.url.host == "slow.example.com":
            raise httpx.ReadTimeout("still sleeping")
        return httpx.Response(429)

    checker = _make_checker(_handler, cache=cache)

    ssrf = checker.check_url("https://ssrf.example.com/demo")
    assert ssrf.status is LinkAccessStatus.UNSUPPORTED_HOST

    not_found = checker.check_url("https://missing.example.com/demo")
    assert not_found.status is LinkAccessStatus.NOT_FOUND
    assert len(cache.store) == 1

    timeout = checker.check_url("https://slow.example.com/demo")
    assert timeout.status is LinkAccessStatus.TIMEOUT
    assert len(cache.store) == 1

    rate_limited = checker.check_url("https://busy.example.com/demo")
    assert rate_limited.status is LinkAccessStatus.RATE_LIMITED
    assert len(cache.store) == 1


def test_project_link_checker_deduplicates_within_check_urls() -> None:
    calls = 0

    def _ok(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200)

    checker = _make_checker(_ok)
    results = checker.check_urls(
        [
            "https://github.com/fake/proj-a",
            "https://github.com/fake/proj-a",
            "https://github.com/fake/proj-b",
        ]
    )

    assert len(results) == 3
    assert all(r.status is LinkAccessStatus.OK for r in results)
    assert calls == 2
