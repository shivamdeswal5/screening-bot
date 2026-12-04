"""GitHub REST API client adapters."""

from resume_screening.infrastructure.github.github_api_client import (
    GITHUB_ALLOWED_HOSTS,
    GithubApiClient,
    parse_github_username,
)

__all__ = [
    "GITHUB_ALLOWED_HOSTS",
    "GithubApiClient",
    "parse_github_username",
]
