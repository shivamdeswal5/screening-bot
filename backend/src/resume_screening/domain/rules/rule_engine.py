"""Ordered rule engine executing hard rules with short-circuiting."""

from collections.abc import Sequence

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import ResumeEvidence
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
    ScreeningDecision,
    ScreeningStatus,
)
from resume_screening.domain.rules.contact_rule import ContactRule
from resume_screening.domain.rules.github_link_rule import GithubLinkRule
from resume_screening.domain.rules.must_have_skills_rule import (
    MustHaveSkillsRule,
)
from resume_screening.domain.rules.page_limit_rule import PageLimitRule
from resume_screening.domain.rules.project_links_rule import ProjectLinksRule
from resume_screening.domain.rules.readable_text_rule import ReadableTextRule
from resume_screening.domain.rules.resume_link_rule import ResumeLinkRule
from resume_screening.domain.rules.rule import Rule


def build_default_rules() -> tuple[Rule, ...]:
    """Return the ordered list of hard screening rules from the brief."""
    return (
        ResumeLinkRule(),
        ReadableTextRule(),
        PageLimitRule(max_pages=2),
        ContactRule(),
        MustHaveSkillsRule(),
        ProjectLinksRule(),
        GithubLinkRule(),
    )


class RuleEngine:
    """Runs screening rules in order and stops at the first failure."""

    def __init__(self, rules: Sequence[Rule] | None = None) -> None:
        """Initialize the engine with ordered rules.

        Args:
            rules: Custom ordered rules; defaults to the 7 standard hard rules.
        """
        self._rules: tuple[Rule, ...] = (
            tuple(rules) if rules is not None else build_default_rules()
        )

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> ScreeningDecision:
        """Evaluate rules sequentially until one rejects or flags review."""
        results: list[RuleResult] = []
        notes: list[str] = []

        for rule in self._rules:
            result = rule.evaluate(evidence, job)
            results.append(result)
            notes.extend(result.notes)

            if result.outcome is RuleOutcome.REJECTED:
                return ScreeningDecision(
                    status=ScreeningStatus.REJECTED,
                    failed_rule=result.rule_name,
                    reason=result.reason,
                    missing_skills=result.missing_skills,
                    notes=tuple(notes),
                    rule_results=tuple(results),
                )

            if result.outcome is RuleOutcome.NEEDS_REVIEW:
                return ScreeningDecision(
                    status=ScreeningStatus.NEEDS_REVIEW,
                    failed_rule=result.rule_name,
                    reason=result.reason,
                    missing_skills=result.missing_skills,
                    notes=tuple(notes),
                    rule_results=tuple(results),
                )

        return ScreeningDecision(
            status=ScreeningStatus.RECOMMENDED,
            notes=tuple(notes),
            rule_results=tuple(results),
        )
