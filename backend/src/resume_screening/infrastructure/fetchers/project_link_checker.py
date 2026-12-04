"""SSRF-guarded, TTL-cached HTTP verifier for candidate project links."""

import hashlib
import json
from collections.abc import Sequence

import httpx

from resume_screening.application.ports.ttl_cache import TtlCache
from resume_screening.domain.entities.resume_evidence import (
    LinkAccessStatus,
    LinkCheckResult,
)
from resume_screening.infrastructure.fetchers.safe_http_client import (
    BlockedUrlError,
    HttpResolutionError,
    SafeHttpClient,
)

_CACHEABLE_LINK_STATUSES = frozenset(
    {
        LinkAccessStatus.OK,
        LinkAccessStatus.NOT_FOUND,
        LinkAccessStatus.NO_ACCESS,
        LinkAccessStatus.BROKEN,
    }
)


def _map_probe_status(status_code: int) -> LinkAccessStatus:
    """Translate HTTP status code from a project site into LinkAccessStatus."""
    if 200 <= status_code < 400:
        return LinkAccessStatus.OK
    if status_code in {404, 410}:
        return LinkAccessStatus.NOT_FOUND
    if status_code in {401, 403}:
        return LinkAccessStatus.NO_ACCESS
    if status_code == 429:
        return LinkAccessStatus.RATE_LIMITED
    if status_code >= 500:
        return LinkAccessStatus.SERVER_ERROR
    return LinkAccessStatus.BROKEN


class HttpProjectLinkChecker:
    """Probes candidate project URLs with long timeout, 1 retry, and cache."""

    def __init__(
        self,
        *,
        http_client: SafeHttpClient,
        cache: TtlCache | None = None,
        cache_ttl_seconds: int = 1800,
    ) -> None:
        """Initialize with public-host SafeHttpClient and optional TTL cache."""
        self._http = http_client
        self._cache = cache
        self._cache_ttl_seconds = cache_ttl_seconds

    def check_url(self, url: str) -> LinkCheckResult:
        """Verify reachability of a single project URL."""
        cleaned = url.strip()
        if not cleaned:
            return LinkCheckResult(
                url=url,
                status=LinkAccessStatus.BROKEN,
                detail="Empty project URL",
            )

        url_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        cache_key = f"link:probe:{url_hash}"
        if self._cache is not None:
            cached = self._read_cache(cache_key, url=cleaned)
            if cached is not None:
                return cached

        result = self._probe_uncached(cleaned)
        if (
            self._cache is not None
            and result.status in _CACHEABLE_LINK_STATUSES
        ):
            payload = json.dumps(
                {"status": result.status.value, "detail": result.detail}
            )
            self._cache.set(
                cache_key,
                payload,
                ttl_seconds=self._cache_ttl_seconds,
            )
        return result

    def check_urls(
        self,
        urls: Sequence[str],
    ) -> tuple[LinkCheckResult, ...]:
        """Verify project URLs while deduplicating repeated probes."""
        results: list[LinkCheckResult] = []
        seen: dict[str, LinkCheckResult] = {}
        for url in urls:
            cleaned = url.strip()
            if cleaned in seen:
                results.append(seen[cleaned])
                continue
            res = self.check_url(url)
            seen[cleaned] = res
            results.append(res)
        return tuple(results)

    def _probe_uncached(self, url: str) -> LinkCheckResult:
        """Probe URL with SSRF guard and convert errors to LinkCheckResult."""
        headers = {"User-Agent": "resume-screening-bot/0.1"}
        try:
            response = self._http.probe(url, headers=headers)
        except httpx.TimeoutException:
            return LinkCheckResult(
                url=url,
                status=LinkAccessStatus.TIMEOUT,
                detail="Project link timed out",
            )
        except BlockedUrlError as exc:
            return LinkCheckResult(
                url=url,
                status=LinkAccessStatus.UNSUPPORTED_HOST,
                detail=str(exc),
            )
        except (HttpResolutionError, httpx.TransportError):
            return LinkCheckResult(
                url=url,
                status=LinkAccessStatus.SERVER_ERROR,
                detail="Network error reaching project link",
            )

        status = _map_probe_status(response.status_code)
        detail = (
            None
            if status is LinkAccessStatus.OK
            else f"HTTP {response.status_code}"
        )
        return LinkCheckResult(url=url, status=status, detail=detail)

    def _read_cache(
        self,
        cache_key: str,
        *,
        url: str,
    ) -> LinkCheckResult | None:
        """Return cached LinkCheckResult if valid, else None."""
        if self._cache is None:
            return None
        raw = self._cache.get(cache_key)
        if raw is None:
            return None
        try:
            data = json.loads(raw)
            status = LinkAccessStatus(data["status"])
        except (ValueError, KeyError, TypeError):
            return None
        detail = data.get("detail")
        return LinkCheckResult(
            url=url,
            status=status,
            detail=str(detail) if detail is not None else None,
        )
