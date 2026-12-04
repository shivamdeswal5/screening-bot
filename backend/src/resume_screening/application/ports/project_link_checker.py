"""Project link verification port."""

from collections.abc import Sequence
from typing import Protocol

from resume_screening.domain.entities.resume_evidence import LinkCheckResult


class ProjectLinkChecker(Protocol):
    """Port for checking reachability of candidate project/demo URLs."""

    def check_url(self, url: str) -> LinkCheckResult:
        """Probe a single project URL and normalize its access status."""
        ...

    def check_urls(
        self,
        urls: Sequence[str],
    ) -> tuple[LinkCheckResult, ...]:
        """Probe a sequence of project URLs and return normalized results."""
        ...
