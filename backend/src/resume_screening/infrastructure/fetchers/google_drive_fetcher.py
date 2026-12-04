"""Google Drive REST API v3 fetcher adapter implementing ResumeFetcher."""

import hashlib
import json
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, quote, urlsplit

import httpx

from resume_screening.application.ports.resume_fetcher import FetchedResume
from resume_screening.domain.entities.resume_evidence import LinkAccessStatus
from resume_screening.infrastructure.fetchers.safe_http_client import (
    BlockedUrlError,
    HttpResolutionError,
    HttpResponseData,
    ResponseTooLargeError,
    SafeHttpClient,
)

DRIVE_ALLOWED_HOSTS: frozenset[str] = frozenset(
    {
        "www.googleapis.com",
        "drive.google.com",
        "docs.google.com",
    }
)
DRIVE_ALLOWED_SUFFIXES: tuple[str, ...] = (".googleusercontent.com",)

_DRIVE_FILE_RE = re.compile(r"^/file/d/([a-zA-Z0-9_-]+)")
_DOCS_FILE_RE = re.compile(r"^/document/d/([a-zA-Z0-9_-]+)")
_FILE_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{10,}$")

_GOOGLE_DOC_MIME = "application/vnd.google-apps.document"
_PDF_MIME = "application/pdf"
_DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
_SUPPORTED_BINARY_MIMES = frozenset(
    {
        _PDF_MIME,
        _DOCX_MIME,
        "application/octet-stream",
    }
)
_RATE_LIMIT_REASONS = frozenset(
    {
        "rateLimitExceeded",
        "userRateLimitExceeded",
        "dailyLimitExceeded",
        "sharingRateLimitExceeded",
    }
)


class DriveConfigurationError(RuntimeError):
    """Raised when Google Drive API fetching is invoked without an API key."""


@dataclass(frozen=True)
class GoogleDriveTarget:
    """Normalized Google Drive or Google Docs file target."""

    file_id: str
    is_google_doc: bool


def parse_google_drive_url(url: str) -> GoogleDriveTarget | None:
    """Extract Drive file ID from supported Google Drive or Docs URLs.

    Returns None for unsupported hosts, folder URLs, or unrecognized paths.
    """
    cleaned = url.strip()
    if not cleaned:
        return None
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        return None

    host = (parsed.hostname or "").lower()
    path = parsed.path

    if host == "docs.google.com":
        match = _DOCS_FILE_RE.match(path)
        if match and _FILE_ID_RE.match(match.group(1)):
            return GoogleDriveTarget(
                file_id=match.group(1),
                is_google_doc=True,
            )
        return None

    if host == "drive.google.com":
        match = _DRIVE_FILE_RE.match(path)
        if match and _FILE_ID_RE.match(match.group(1)):
            return GoogleDriveTarget(
                file_id=match.group(1),
                is_google_doc=False,
            )
        if path in {"/open", "/uc"}:
            query_ids = parse_qs(parsed.query).get("id", [])
            if query_ids and _FILE_ID_RE.match(query_ids[0]):
                return GoogleDriveTarget(
                    file_id=query_ids[0],
                    is_google_doc=False,
                )
        return None

    return None


def _extract_drive_error_reasons(content: bytes) -> set[str]:
    """Parse Drive JSON error reasons safely."""
    try:
        payload = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return set()
    error_obj = payload.get("error")
    if not isinstance(error_obj, dict):
        return set()
    errors = error_obj.get("errors")
    if not isinstance(errors, list):
        return set()
    reasons: set[str] = set()
    for item in errors:
        if isinstance(item, dict) and isinstance(item.get("reason"), str):
            reasons.add(item["reason"])
    return reasons


def _map_http_error(response: HttpResponseData) -> LinkAccessStatus:
    """Translate HTTP status and Drive JSON payload into LinkAccessStatus."""
    code = response.status_code
    if code == 404:
        return LinkAccessStatus.NOT_FOUND
    if code == 429:
        return LinkAccessStatus.RATE_LIMITED
    if code in {401, 403}:
        reasons = _extract_drive_error_reasons(response.content)
        if reasons & _RATE_LIMIT_REASONS:
            return LinkAccessStatus.RATE_LIMITED
        return LinkAccessStatus.NO_ACCESS
    if code >= 500:
        return LinkAccessStatus.SERVER_ERROR
    return LinkAccessStatus.BROKEN


class GoogleDriveFetcher:
    """Fetches public Drive files and Google Docs via Drive REST API v3."""

    def __init__(
        self,
        *,
        api_key: str | None,
        http_client: SafeHttpClient,
        max_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        """Initialize with Drive API key, SSRF-safe HTTP client, and cap."""
        self._api_key = (api_key or "").strip()
        self._http = http_client
        self._max_bytes = max_bytes

    def fetch(self, url: str) -> FetchedResume:
        """Fetch resume bytes from Google Drive or flag unsupported hosts."""
        target = parse_google_drive_url(url)
        if target is None:
            return FetchedResume(
                source_url=url,
                link_status=LinkAccessStatus.UNSUPPORTED_HOST,
                detail="Only public Google Drive files and Google Docs are "
                "supported in v1",
            )

        if not self._api_key:
            msg = "GOOGLE_DRIVE_API_KEY is not configured"
            raise DriveConfigurationError(msg)

        encoded_key = quote(self._api_key, safe="")
        encoded_id = quote(target.file_id, safe="")
        metadata_url = (
            f"https://www.googleapis.com/drive/v3/files/{encoded_id}"
            f"?fields=id,name,mimeType,size&supportsAllDrives=true"
            f"&key={encoded_key}"
        )

        meta_resp, failure = self._safe_get(url, metadata_url)
        if failure is not None:
            return failure
        assert meta_resp is not None

        if meta_resp.status_code != 200:
            return FetchedResume(
                source_url=url,
                link_status=_map_http_error(meta_resp),
                detail=f"Drive metadata HTTP {meta_resp.status_code}",
            )

        try:
            metadata = json.loads(meta_resp.content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return FetchedResume(
                source_url=url,
                link_status=LinkAccessStatus.SERVER_ERROR,
                detail="Invalid metadata JSON from Drive API",
            )

        mime_type = str(metadata.get("mimeType") or "").strip().lower()
        size_raw = metadata.get("size")
        if size_raw is not None:
            try:
                if int(size_raw) > self._max_bytes:
                    return FetchedResume(
                        source_url=url,
                        link_status=LinkAccessStatus.BROKEN,
                        detail="File exceeds maximum allowed size",
                    )
            except (TypeError, ValueError):
                pass

        if mime_type.startswith("image/"):
            return FetchedResume(
                source_url=url,
                link_status=LinkAccessStatus.OK,
                content_bytes=b"",
                content_type=mime_type,
                detail="Image resume cannot be text-extracted",
            )

        effective_mime: str | None
        if mime_type == _GOOGLE_DOC_MIME or target.is_google_doc:
            download_url = (
                f"https://www.googleapis.com/drive/v3/files/{encoded_id}"
                f"/export?mimeType=application/pdf&key={encoded_key}"
            )
            effective_mime = _PDF_MIME
        elif mime_type in _SUPPORTED_BINARY_MIMES or not mime_type:
            download_url = (
                f"https://www.googleapis.com/drive/v3/files/{encoded_id}"
                f"?alt=media&supportsAllDrives=true&key={encoded_key}"
            )
            effective_mime = mime_type or None
        else:
            return FetchedResume(
                source_url=url,
                link_status=LinkAccessStatus.UNSUPPORTED_HOST,
                detail=f"Unsupported Drive MIME type: {mime_type}",
            )

        file_resp, failure = self._safe_get(url, download_url)
        if failure is not None:
            return failure
        assert file_resp is not None

        if file_resp.status_code != 200:
            return FetchedResume(
                source_url=url,
                link_status=_map_http_error(file_resp),
                detail=f"Drive download HTTP {file_resp.status_code}",
            )

        resp_type = file_resp.headers.get("content-type", "").split(";")[0]
        final_type = effective_mime or resp_type.strip().lower() or None
        content_hash = hashlib.sha256(file_resp.content).hexdigest()
        return FetchedResume(
            source_url=url,
            link_status=LinkAccessStatus.OK,
            content_bytes=file_resp.content,
            content_type=final_type,
            content_hash=content_hash,
        )

    def _safe_get(
        self,
        source_url: str,
        api_url: str,
    ) -> tuple[HttpResponseData | None, FetchedResume | None]:
        """Execute SafeHttpClient.get and translate transport failures."""
        try:
            return self._http.get(api_url), None
        except httpx.TimeoutException:
            return None, FetchedResume(
                source_url=source_url,
                link_status=LinkAccessStatus.TIMEOUT,
                detail="Request to Google Drive timed out",
            )
        except ResponseTooLargeError:
            return None, FetchedResume(
                source_url=source_url,
                link_status=LinkAccessStatus.BROKEN,
                detail="File exceeds maximum allowed size",
            )
        except BlockedUrlError as exc:
            return None, FetchedResume(
                source_url=source_url,
                link_status=LinkAccessStatus.UNSUPPORTED_HOST,
                detail=str(exc),
            )
        except (HttpResolutionError, httpx.TransportError):
            return None, FetchedResume(
                source_url=source_url,
                link_status=LinkAccessStatus.SERVER_ERROR,
                detail="Network error reaching Google Drive",
            )
