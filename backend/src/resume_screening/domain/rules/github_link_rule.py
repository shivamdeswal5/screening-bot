"""Rule 7: Require a valid top GitHub link when no projects are listed."""

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import (
    GithubCheckStatus,
    ResumeEvidence,
)
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)

_TRANSIENT_GITHUB_STATUSES = frozenset(
    {
        GithubCheckStatus.RATE_LIMITED,
        GithubCheckStatus.TIMEOUT,
        GithubCheckStatus.SERVER_ERROR,
    }
)


class GithubLinkRule:
    """Checks top GitHub link and public repos if no projects are listed."""

    name: str = "github_link"

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Require valid GitHub profile with public repos when no projects."""
        del job
        if evidence.has_projects or evidence.listed_projects_count > 0:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.PASS,
                reason="Projects listed; GitHub fallback rule not required",
            )

        github = evidence.github
        if not github.profile_url or not github.at_top:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason="No valid GitHub link",
            )

        if github.check_status is None:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.NEEDS_REVIEW,
                reason="GitHub check not completed",
                evidence=(github.profile_url,),
            )

        if github.check_status in _TRANSIENT_GITHUB_STATUSES:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.NEEDS_REVIEW,
                reason="GitHub check unavailable",
                evidence=(github.profile_url,),
            )

        if (
            github.check_status is not GithubCheckStatus.OK
            or github.public_repos_count <= 0
        ):
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason="No valid GitHub link",
                evidence=(github.profile_url,),
            )

        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.PASS,
            reason="Valid GitHub profile with public repositories",
            evidence=(github.profile_url,),
        )
