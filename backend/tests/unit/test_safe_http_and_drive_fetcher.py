"""Unit tests for SafeHttpClient SSRF/limits/retries and GoogleDriveFetcher."""

import json

import httpx
import pytest
from tenacity import wait_none

from resume_screening.domain.entities.resume_evidence import LinkAccessStatus
from resume_screening.infrastructure.fetchers import (
    DRIVE_ALLOWED_HOSTS,
    DRIVE_ALLOWED_SUFFIXES,
    BlockedUrlError,
    DriveConfigurationError,
    GoogleDriveFetcher,
    ResponseTooLargeError,
    SafeHttpClient,
    parse_google_drive_url,
)


def _public_dns(_host: str) -> list[str]:
    return ["142.250.190.14"]


def _private_dns(_host: str) -> list[str]:
    return ["10.0.0.12"]


def test_safe_http_blocks_private_ip_unallowlisted_and_bad_redirects() -> None:
    def _redirect_to_localhost(request: httpx.Request) -> httpx.Response:
        if request.url.host == "drive.google.com":
            return httpx.Response(
                302,
                headers={"Location": "https://127.0.0.1/secret"},
            )
        return httpx.Response(200, content=b"should never reach")

    client = SafeHttpClient(
        allowed_hosts=DRIVE_ALLOWED_HOSTS,
        allowed_host_suffixes=DRIVE_ALLOWED_SUFFIXES,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(_redirect_to_localhost),
        dns_resolver=_public_dns,
    )

    with pytest.raises(BlockedUrlError):
        client.get("https://evil.example.org/resume.pdf")

    with pytest.raises(BlockedUrlError):
        client.get("http://drive.google.com/file/d/abc/view")

    with pytest.raises(BlockedUrlError):
        client.get("https://drive.google.com/file/d/abc/view")

    private_client = SafeHttpClient(
        allowed_hosts=DRIVE_ALLOWED_HOSTS,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(lambda _: httpx.Response(200)),
        dns_resolver=_private_dns,
    )
    with pytest.raises(BlockedUrlError):
        private_client.get("https://drive.google.com/file/d/abc/view")


def test_safe_http_enforces_max_bytes_and_retries_transient_errors() -> None:
    attempts = 0

    def _flaky_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, content=b"unavailable")
        return httpx.Response(200, content=b"%PDF-1.4 ok")

    client = SafeHttpClient(
        allowed_hosts=DRIVE_ALLOWED_HOSTS,
        max_bytes=64,
        max_attempts=3,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(_flaky_handler),
        dns_resolver=_public_dns,
    )
    res = client.get("https://www.googleapis.com/drive/v3/files/abc")
    assert res.status_code == 200
    assert attempts == 3

    oversized_client = SafeHttpClient(
        allowed_hosts=DRIVE_ALLOWED_HOSTS,
        max_bytes=10,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, content=b"0123456789ABCDEF")
        ),
        dns_resolver=_public_dns,
    )
    with pytest.raises(ResponseTooLargeError):
        oversized_client.get("https://www.googleapis.com/drive/v3/files/big")


def test_parse_google_drive_url_variants() -> None:
    file_target = parse_google_drive_url(
        "https://drive.google.com/file/d/1AbCdEfGhIjKlMnOp/view?usp=sharing"
    )
    assert file_target is not None
    assert file_target.file_id == "1AbCdEfGhIjKlMnOp"
    assert file_target.is_google_doc is False

    open_target = parse_google_drive_url(
        "https://drive.google.com/open?id=1AbCdEfGhIjKlMnOp"
    )
    assert open_target is not None
    assert open_target.file_id == "1AbCdEfGhIjKlMnOp"

    doc_target = parse_google_drive_url(
        "https://docs.google.com/document/d/1DocIdAbCdEfGhIj/edit"
    )
    assert doc_target is not None
    assert doc_target.is_google_doc is True

    assert (
        parse_google_drive_url("https://www.geeksforgeeks.org/user/fake")
        is None
    )
    assert (
        parse_google_drive_url(
            "https://drive.google.com/drive/folders/1234567890"
        )
        is None
    )


def _make_drive_fetcher(
    handler: object,
    *,
    api_key: str | None = "fake-test-key",
    max_bytes: int = 1024 * 1024,
) -> GoogleDriveFetcher:
    client = SafeHttpClient(
        allowed_hosts=DRIVE_ALLOWED_HOSTS,
        allowed_host_suffixes=DRIVE_ALLOWED_SUFFIXES,
        max_bytes=max_bytes,
        retry_wait=wait_none(),
        transport=httpx.MockTransport(handler),  # type: ignore[arg-type]
        dns_resolver=_public_dns,
    )
    return GoogleDriveFetcher(
        api_key=api_key,
        http_client=client,
        max_bytes=max_bytes,
    )


def test_drive_fetcher_unsupported_host_and_missing_api_key() -> None:
    fetcher = _make_drive_fetcher(lambda _: httpx.Response(200))
    res = fetcher.fetch("https://www.geeksforgeeks.org/user/candidate")
    assert res.link_status is LinkAccessStatus.UNSUPPORTED_HOST

    no_key_fetcher = _make_drive_fetcher(
        lambda _: httpx.Response(200),
        api_key="",
    )
    with pytest.raises(DriveConfigurationError):
        no_key_fetcher.fetch(
            "https://drive.google.com/file/d/1AbCdEfGhIjKl/view"
        )


def test_drive_fetcher_private_rate_limit_timeout_and_oversized() -> None:
    private_fetcher = _make_drive_fetcher(
        lambda _: httpx.Response(
            403,
            json={
                "error": {"errors": [{"reason": "insufficientFilePermissions"}]}
            },
        )
    )
    assert (
        private_fetcher.fetch(
            "https://drive.google.com/file/d/1AbCdEfGhIjKl/view"
        ).link_status
        is LinkAccessStatus.NO_ACCESS
    )

    rate_limited_fetcher = _make_drive_fetcher(
        lambda _: httpx.Response(
            403,
            json={"error": {"errors": [{"reason": "userRateLimitExceeded"}]}},
        )
    )
    assert (
        rate_limited_fetcher.fetch(
            "https://drive.google.com/file/d/1AbCdEfGhIjKl/view"
        ).link_status
        is LinkAccessStatus.RATE_LIMITED
    )

    def _timeout(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_fetcher = _make_drive_fetcher(_timeout)
    assert (
        timeout_fetcher.fetch(
            "https://drive.google.com/file/d/1AbCdEfGhIjKl/view"
        ).link_status
        is LinkAccessStatus.TIMEOUT
    )

    oversized_fetcher = _make_drive_fetcher(
        lambda _: httpx.Response(
            200,
            json={
                "id": "1AbCdEfGhIjKl",
                "mimeType": "application/pdf",
                "size": "99999999",
            },
        ),
        max_bytes=1024,
    )
    oversized = oversized_fetcher.fetch(
        "https://drive.google.com/file/d/1AbCdEfGhIjKl/view"
    )
    assert oversized.link_status is LinkAccessStatus.BROKEN


def test_drive_fetcher_downloads_pdf_and_exports_google_doc() -> None:
    seen_urls: list[str] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if "/export" in request.url.path:
            return httpx.Response(
                200,
                headers={"content-type": "application/pdf"},
                content=b"%PDF-1.4 exported-doc",
            )
        if "alt=media" in str(request.url):
            return httpx.Response(
                200,
                headers={"content-type": "application/pdf"},
                content=b"%PDF-1.4 binary-file",
            )
        if "Doc" in request.url.path:
            payload = {
                "id": "1DocIdAbCdEfGh",
                "mimeType": "application/vnd.google-apps.document",
            }
            return httpx.Response(200, content=json.dumps(payload).encode())
        payload = {
            "id": "1PdfIdAbCdEfGh",
            "mimeType": "application/pdf",
            "size": "19",
        }
        return httpx.Response(200, content=json.dumps(payload).encode())

    fetcher = _make_drive_fetcher(_handler)
    pdf_res = fetcher.fetch(
        "https://drive.google.com/file/d/1PdfIdAbCdEfGh/view"
    )
    assert pdf_res.link_status is LinkAccessStatus.OK
    assert pdf_res.content_bytes == b"%PDF-1.4 binary-file"
    assert pdf_res.content_hash is not None

    doc_res = fetcher.fetch(
        "https://docs.google.com/document/d/1DocIdAbCdEfGh/edit"
    )
    assert doc_res.link_status is LinkAccessStatus.OK
    assert doc_res.content_bytes == b"%PDF-1.4 exported-doc"
    assert any("/export" in url for url in seen_urls)
