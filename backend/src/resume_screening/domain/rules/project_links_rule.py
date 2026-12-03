"""Rule 6: Verify every listed project has a working link."""

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import (
    LinkAccessStatus,
    ResumeEvidence,
)
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)

_BROKEN_STATUSES = frozenset(
    {
        LinkAccessStatus.BROKEN,
        LinkAccessStatus.NOT_FOUND,
        LinkAccessStatus.NO_ACCESS,
    }
)
_TRANSIENT_STATUSES = frozenset(
    {
        LinkAccessStatus.TIMEOUT,
        LinkAccessStatus.SERVER_ERROR,
        LinkAccessStatus.RATE_LIMITED,
        LinkAccessStatus.UNSUPPORTED_HOST,
    }
)


class ProjectLinksRule:
    """Rejects missing/broken project links; flags timeouts as needs-review."""

    name: str = "project_links"

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Verify all listed projects have reachable links."""
        del job
        projects_present = (
            evidence.has_projects or evidence.listed_projects_count > 0
        )
        if not projects_present and not evidence.project_links:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.PASS,
                reason="No projects listed",
            )

        if projects_present and (
            not evidence.project_links
            or len(evidence.project_links) < evidence.listed_projects_count
        ):
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason="Project link missing",
            )

        broken_urls = tuple(
            link.url
            for link in evidence.project_links
            if link.status in _BROKEN_STATUSES
        )
        if broken_urls:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason="Project link broken",
                evidence=broken_urls,
            )

        timed_out_urls = tuple(
            link.url
            for link in evidence.project_links
            if link.status in _TRANSIENT_STATUSES
        )
        if timed_out_urls:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.NEEDS_REVIEW,
                reason="Project link timed out or unreachable",
                evidence=timed_out_urls,
            )

        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.PASS,
            reason="All project links are working",
        )
