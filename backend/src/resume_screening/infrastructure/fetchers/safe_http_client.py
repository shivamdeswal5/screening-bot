"""SSRF-guarded, size-capped, retrying HTTP client wrapper."""

import ipaddress
import socket
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx
from tenacity import (
    RetryCallState,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from tenacity.wait import wait_base

_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_TRANSIENT_STATUSES = frozenset({429, 500, 502, 503, 504})
_DEFAULT_CHUNK_SIZE = 65536


class SafeHttpError(Exception):
    """Base error raised by SafeHttpClient."""


class BlockedUrlError(SafeHttpError):
    """Raised when a URL fails scheme, allowlist, or public-IP checks."""


class HttpResolutionError(SafeHttpError):
    """Raised when DNS resolution for a target host fails."""


class ResponseTooLargeError(SafeHttpError):
    """Raised when response body exceeds the configured byte limit."""


class _TransientHttpStatusError(SafeHttpError):
    """Internal error triggering tenacity retries for 429/5xx responses."""

    def __init__(self, response: "HttpResponseData") -> None:
        super().__init__(f"Transient HTTP status {response.status_code}")
        self.response = response


@dataclass(frozen=True)
class HttpResponseData:
    """Bounded HTTP response payload returned by SafeHttpClient."""

    status_code: int
    headers: Mapping[str, str]
    content: bytes


DnsResolver = Callable[[str], list[str]]


def _default_dns_resolver(host: str) -> list[str]:
    """Resolve hostname to unique IPv4/IPv6 addresses via system DNS."""
    infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        ip = str(sockaddr[0])
        if ip not in ips:
            ips.append(ip)
    return ips


def _is_public_ip(ip_str: str) -> bool:
    """Return True only if ip_str is a globally routable public IP."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False

    return not (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    )


def _host_matches_allowlist(
    host: str,
    allowed_hosts: frozenset[str] | None,
    allowed_suffixes: tuple[str, ...],
) -> bool:
    """Check whether host matches exact allowlist or safe domain suffixes."""
    if allowed_hosts is None:
        return True
    if host in allowed_hosts:
        return True
    for suffix in allowed_suffixes:
        normalized = suffix.lower().lstrip(".")
        if host == normalized or host.endswith(f".{normalized}"):
            return True
    return False


def validate_url_target(
    url: str,
    *,
    allowed_hosts: frozenset[str] | None,
    allowed_host_suffixes: tuple[str, ...] = (),
    allowed_schemes: frozenset[str] = frozenset({"https"}),
    dns_resolver: DnsResolver = _default_dns_resolver,
) -> None:
    """Validate URL scheme, allowlist, and resolved non-private IPs."""
    parsed = urlsplit(url.strip())
    scheme = parsed.scheme.lower()
    if scheme not in allowed_schemes:
        msg = f"Disallowed URL scheme: {scheme or '<empty>'}"
        raise BlockedUrlError(msg)

    host = (parsed.hostname or "").lower()
    if not host:
        msg = "URL is missing hostname"
        raise BlockedUrlError(msg)

    if not _host_matches_allowlist(host, allowed_hosts, allowed_host_suffixes):
        msg = f"Host '{host}' is not in allowlist"
        raise BlockedUrlError(msg)

    try:
        ipaddress.ip_address(host)
    except ValueError:
        try:
            resolved_ips = dns_resolver(host)
        except OSError as exc:
            msg = f"Failed to resolve host '{host}'"
            raise HttpResolutionError(msg) from exc
    else:
        resolved_ips = [host]

    if not resolved_ips:
        msg = f"No IP addresses resolved for host '{host}'"
        raise HttpResolutionError(msg)

    for ip_str in resolved_ips:
        if not _is_public_ip(ip_str):
            msg = f"Blocked non-public IP address for host '{host}'"
            raise BlockedUrlError(msg)


class SafeHttpClient:
    """HTTP GET client enforcing SSRF checks, byte caps, and retries."""

    def __init__(
        self,
        *,
        allowed_hosts: frozenset[str] | None = None,
        allowed_host_suffixes: tuple[str, ...] = (),
        allowed_schemes: frozenset[str] = frozenset({"https"}),
        timeout_seconds: float = 15.0,
        max_bytes: int = 10 * 1024 * 1024,
        max_attempts: int = 3,
        max_redirects: int = 5,
        retry_wait: wait_base | None = None,
        transport: httpx.BaseTransport | None = None,
        dns_resolver: DnsResolver = _default_dns_resolver,
    ) -> None:
        """Configure SSRF rules, limits, retries, and optional test fakes."""
        self._allowed_hosts = allowed_hosts
        self._allowed_host_suffixes = allowed_host_suffixes
        self._allowed_schemes = allowed_schemes
        self._timeout_seconds = timeout_seconds
        self._max_bytes = max_bytes
        self._max_attempts = max_attempts
        self._max_redirects = max_redirects
        self._retry_wait = (
            retry_wait
            if retry_wait is not None
            else wait_exponential(multiplier=0.5, min=0.5, max=4.0)
        )
        self._transport = transport
        self._dns_resolver = dns_resolver

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponseData:
        """Perform a bounded, SSRF-validated GET with backoff retries."""
        return self._execute_with_retry(url, headers=headers, read_body=True)

    def probe(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> HttpResponseData:
        """Check URL reachability without downloading full response body."""
        return self._execute_with_retry(url, headers=headers, read_body=False)

    def _execute_with_retry(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None,
        read_body: bool,
    ) -> HttpResponseData:
        """Run _get_with_redirects with tenacity retry on transient faults."""
        retrying = Retrying(
            stop=stop_after_attempt(self._max_attempts),
            wait=self._retry_wait,
            retry=retry_if_exception_type(
                (
                    httpx.TimeoutException,
                    httpx.TransportError,
                    _TransientHttpStatusError,
                )
            ),
            reraise=False,
            retry_error_callback=_return_last_transient_response,
        )
        return retrying(
            self._get_with_redirects,
            url,
            headers=headers,
            read_body=read_body,
        )

    def _get_with_redirects(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        read_body: bool = True,
    ) -> HttpResponseData:
        """Follow redirects manually, validating every hop before request."""
        current_url = url
        with httpx.Client(
            timeout=self._timeout_seconds,
            follow_redirects=False,
            transport=self._transport,
        ) as client:
            for _ in range(self._max_redirects + 1):
                validate_url_target(
                    current_url,
                    allowed_hosts=self._allowed_hosts,
                    allowed_host_suffixes=self._allowed_host_suffixes,
                    allowed_schemes=self._allowed_schemes,
                    dns_resolver=self._dns_resolver,
                )
                with client.stream(
                    "GET",
                    current_url,
                    headers=headers,
                ) as response:
                    if response.status_code in _REDIRECT_STATUSES:
                        location = response.headers.get("location")
                        if not location:
                            msg = "Redirect response missing Location header"
                            raise BlockedUrlError(msg)
                        current_url = urljoin(current_url, location)
                        continue

                    body = (
                        self._read_bounded_body(response) if read_body else b""
                    )
                    result = HttpResponseData(
                        status_code=response.status_code,
                        headers={
                            k.lower(): v for k, v in response.headers.items()
                        },
                        content=body,
                    )
                    if response.status_code in _TRANSIENT_STATUSES:
                        raise _TransientHttpStatusError(result)
                    return result

        msg = "Exceeded maximum redirect hops"
        raise BlockedUrlError(msg)

    def _read_bounded_body(self, response: httpx.Response) -> bytes:
        """Stream response body while enforcing max_bytes limit."""
        content_length_raw = response.headers.get("content-length")
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw)
            except ValueError:
                content_length = 0
            if content_length > self._max_bytes:
                msg = (
                    f"Response content-length {content_length} exceeds "
                    f"limit {self._max_bytes}"
                )
                raise ResponseTooLargeError(msg)

        buffer = bytearray()
        for chunk in response.iter_bytes(chunk_size=_DEFAULT_CHUNK_SIZE):
            buffer.extend(chunk)
            if len(buffer) > self._max_bytes:
                msg = f"Response body exceeded limit {self._max_bytes} bytes"
                raise ResponseTooLargeError(msg)
        return bytes(buffer)


def _return_last_transient_response(
    retry_state: RetryCallState,
) -> HttpResponseData:
    """Return final 429/5xx response after retries or re-raise exception."""
    outcome = retry_state.outcome
    assert outcome is not None
    exc = outcome.exception()
    if isinstance(exc, _TransientHttpStatusError):
        return exc.response
    assert exc is not None
    raise exc
