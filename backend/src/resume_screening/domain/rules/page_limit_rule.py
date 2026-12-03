"""Rule 3: Verify resume length does not exceed the page limit."""

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import ResumeEvidence
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)


class PageLimitRule:
    """Enforces maximum CV page count (default 2 pages)."""

    name: str = "page_limit"

    def __init__(self, max_pages: int = 2) -> None:
        """Initialize the page limit rule.

        Args:
            max_pages: Maximum allowed number of resume pages.
        """
        if max_pages < 1:
            msg = f"max_pages must be >= 1, got {max_pages}"
            raise ValueError(msg)
        self._max_pages = max_pages

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Reject resumes exceeding max_pages; flag unknown page count."""
        del job
        pages = evidence.page_count
        if pages is None or pages < 1:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.NEEDS_REVIEW,
                reason="Page count unavailable",
            )

        if pages > self._max_pages:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason=f"More than {self._max_pages} pages",
                evidence=(f"page_count={pages}",),
            )

        notes = ("1-page resume bonus eligible",) if pages == 1 else ()
        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.PASS,
            reason=f"Resume is {pages} page(s)",
            notes=notes,
        )
