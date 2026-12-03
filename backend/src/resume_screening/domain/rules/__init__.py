"""Domain screening rules package."""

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
from resume_screening.domain.rules.rule_engine import (
    RuleEngine,
    build_default_rules,
)

__all__ = [
    "ContactRule",
    "GithubLinkRule",
    "MustHaveSkillsRule",
    "PageLimitRule",
    "ProjectLinksRule",
    "ReadableTextRule",
    "ResumeLinkRule",
    "Rule",
    "RuleEngine",
    "build_default_rules",
]
