"""External resume fetcher adapters and SSRF-safe HTTP client."""

from resume_screening.infrastructure.fetchers.google_drive_fetcher import (
    DRIVE_ALLOWED_HOSTS,
    DRIVE_ALLOWED_SUFFIXES,
    DriveConfigurationError,
    GoogleDriveFetcher,
    GoogleDriveTarget,
    parse_google_drive_url,
)
from resume_screening.infrastructure.fetchers.project_link_checker import (
    HttpProjectLinkChecker,
)
from resume_screening.infrastructure.fetchers.safe_http_client import (
    BlockedUrlError,
    HttpResolutionError,
    HttpResponseData,
    ResponseTooLargeError,
    SafeHttpClient,
    SafeHttpError,
    validate_url_target,
)

__all__ = [
    "BlockedUrlError",
    "DRIVE_ALLOWED_HOSTS",
    "DRIVE_ALLOWED_SUFFIXES",
    "DriveConfigurationError",
    "GoogleDriveFetcher",
    "GoogleDriveTarget",
    "HttpProjectLinkChecker",
    "HttpResolutionError",
    "HttpResponseData",
    "ResponseTooLargeError",
    "SafeHttpClient",
    "SafeHttpError",
    "parse_google_drive_url",
    "validate_url_target",
]
