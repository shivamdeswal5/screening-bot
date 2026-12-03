"""Screening rule interface contract."""

from typing import Protocol

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import ResumeEvidence
from resume_screening.domain.entities.screening_result import RuleResult


class Rule(Protocol):
    """Contract implemented by every deterministic screening rule."""

    @property
    def name(self) -> str:
        """Return unique identifier for this rule."""
        ...

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Evaluate the rule against fetched resume evidence."""
        ...
