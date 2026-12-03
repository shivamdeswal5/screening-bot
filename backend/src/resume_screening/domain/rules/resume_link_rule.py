"""Rule 1: Verify the candidate resume link opens publicly."""

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import (
    LinkAccessStatus,
    ResumeEvidence,
)
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)

_NEEDS_REVIEW_STATUSES = frozenset(
    {
        LinkAccessStatus.TIMEOUT,
        LinkAccessStatus.SERVER_ERROR,
        LinkAccessStatus.RATE_LIMITED,
        LinkAccessStatus.UNSUPPORTED_HOST,
    }
)


class ResumeLinkRule:
    """Rejects private links and flags transient/unsupported link issues."""

    name: str = "resume_link"

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Check whether the resume URL opened publicly."""
        del job
        if not evidence.resume_url.strip():
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason="Resume link is missing",
            )

        status = evidence.link_status
        if status is LinkAccessStatus.OK:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.PASS,
                reason="Resume link is publicly accessible",
            )

        if status in _NEEDS_REVIEW_STATUSES:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.NEEDS_REVIEW,
                reason=f"Link problem: {status.value.replace('_', ' ')}",
                evidence=(evidence.resume_url,),
            )

        if status is LinkAccessStatus.NO_ACCESS:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason="Link not public",
                evidence=(evidence.resume_url,),
            )

        detail = status.value.replace("_", " ")
        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.REJECTED,
            reason=f"Resume link inaccessible: {detail}",
            evidence=(evidence.resume_url,),
        )
