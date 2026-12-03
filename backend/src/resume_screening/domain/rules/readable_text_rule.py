"""Rule 2: Verify resume text can be extracted cleanly."""

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import ResumeEvidence
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)


class ReadableTextRule:
    """Flags unreadable or scanned resumes as needs-review, never rejected."""

    name: str = "readable_text"

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Check that extracted resume text is non-empty and readable."""
        del job
        if not evidence.is_readable or not evidence.extracted_text.strip():
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.NEEDS_REVIEW,
                reason="File unreadable",
            )

        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.PASS,
            reason="Resume text extracted",
        )
