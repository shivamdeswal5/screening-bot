"""GitHub profile verification port."""

from typing import Protocol

from resume_screening.domain.entities.resume_evidence import GithubEvidence


class GithubClient(Protocol):
    """Port for verifying candidate GitHub profiles and public repositories."""

    def check_profile(
        self,
        profile_url: str,
        *,
        at_top: bool = False,
    ) -> GithubEvidence:
        """Verify GitHub account existence, public repos, and activity."""
        ...
