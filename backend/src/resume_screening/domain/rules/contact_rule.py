"""Rule 4: Verify at least a phone number or email exists."""

import re

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import ResumeEvidence
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_PHONE_CANDIDATE_RE = re.compile(r"(?:\+?\d[\d\s\-().]{8,}\d)")


def _has_email(value: str | None) -> bool:
    """Return True if value contains a valid-looking email address."""
    return bool(value and _EMAIL_RE.search(value))


def _has_phone(value: str | None) -> bool:
    """Return True if value contains a 10-to-15 digit phone number."""
    if not value:
        return False
    for match in _PHONE_CANDIDATE_RE.findall(value):
        digits = re.sub(r"\D", "", match)
        if 10 <= len(digits) <= 15:
            return True
    return False


class ContactRule:
    """Rejects candidates lacking both email and phone in Excel and CV."""

    name: str = "contact_details"

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Check Excel row and extracted CV text for email or phone."""
        del job
        found_sources: list[str] = []

        if _has_email(evidence.excel_email):
            found_sources.append("excel_email")
        if _has_phone(evidence.excel_phone):
            found_sources.append("excel_phone")
        if _has_email(evidence.extracted_text):
            found_sources.append("cv_email")
        if _has_phone(evidence.extracted_text):
            found_sources.append("cv_phone")

        if found_sources:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.PASS,
                reason="Contact details found",
                evidence=tuple(found_sources),
            )

        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.REJECTED,
            reason="No contact details",
        )
