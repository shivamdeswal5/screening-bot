from uuid import uuid4

import pytest

from resume_screening.domain.entities import (
    GithubCheckStatus,
    GithubEvidence,
    JobTemplate,
    LinkAccessStatus,
    LinkCheckResult,
    ResumeEvidence,
    RuleOutcome,
    Score,
    ScreeningStatus,
)
from resume_screening.domain.rules import (
    ContactRule,
    GithubLinkRule,
    MustHaveSkillsRule,
    PageLimitRule,
    ProjectLinksRule,
    ReadableTextRule,
    ResumeLinkRule,
    RuleEngine,
)


def _sample_job() -> JobTemplate:
    return JobTemplate(
        id=uuid4(),
        tenant_id="zemonk",
        title="Backend Intern",
        must_have_competencies=(
            "One backend language",
            "Any backend framework",
            "SQL or database basics",
            "REST APIs",
            "Git",
            "OOP and DSA basics",
        ),
        nice_to_have_competencies=("Node.js", "Express", "MongoDB"),
    )


def _passing_evidence() -> ResumeEvidence:
    cv_text = (
        "Skills\n"
        "Java, Spring Boot, MySQL, RESTful API, Git, OOP, DSA\n\n"
        "Projects\n"
        "Task API - https://github.com/candidate/task-api\n"
    )
    return ResumeEvidence(
        resume_url="https://drive.google.com/file/d/abc/view",
        link_status=LinkAccessStatus.OK,
        is_readable=True,
        extracted_text=cv_text,
        page_count=1,
        excel_email="candidate@example.com",
        has_projects=True,
        listed_projects_count=1,
        project_links=(
            LinkCheckResult(
                url="https://github.com/candidate/task-api",
                status=LinkAccessStatus.OK,
            ),
        ),
    )


def test_score_when_out_of_bounds_raises_value_error() -> None:
    assert Score(0).value == 0
    assert Score(100).value == 100
    with pytest.raises(ValueError):
        Score(-1)
    with pytest.raises(ValueError):
        Score(101)


def test_resume_link_rule_when_private_rejects() -> None:
    rule = ResumeLinkRule()
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/priv/view",
        link_status=LinkAccessStatus.NO_ACCESS,
    )

    result = rule.evaluate(evidence, _sample_job())

    assert result.outcome is RuleOutcome.REJECTED
    assert result.reason == "Link not public"


def test_resume_link_rule_when_timeout_or_unsupported_flags_review() -> None:
    rule = ResumeLinkRule()
    for status in (
        LinkAccessStatus.TIMEOUT,
        LinkAccessStatus.SERVER_ERROR,
        LinkAccessStatus.RATE_LIMITED,
        LinkAccessStatus.UNSUPPORTED_HOST,
    ):
        evidence = ResumeEvidence(
            resume_url="https://example.com/resume.pdf",
            link_status=status,
        )
        result = rule.evaluate(evidence, _sample_job())
        assert result.outcome is RuleOutcome.NEEDS_REVIEW


def test_readable_text_rule_when_scanned_flags_needs_review() -> None:
    rule = ReadableTextRule()
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/scan/view",
        is_readable=False,
        extracted_text="",
    )

    result = rule.evaluate(evidence, _sample_job())

    assert result.outcome is RuleOutcome.NEEDS_REVIEW
    assert result.reason == "File unreadable"


def test_page_limit_rule_when_over_two_pages_rejects() -> None:
    rule = PageLimitRule(max_pages=2)
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/long/view",
        page_count=3,
    )

    result = rule.evaluate(evidence, _sample_job())

    assert result.outcome is RuleOutcome.REJECTED
    assert "More than 2 pages" in result.reason


def test_page_limit_rule_when_page_count_unknown_flags_needs_review() -> None:
    rule = PageLimitRule(max_pages=2)
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/docx/view",
        page_count=None,
    )

    result = rule.evaluate(evidence, _sample_job())

    assert result.outcome is RuleOutcome.NEEDS_REVIEW


def test_contact_rule_when_email_or_phone_in_cv_or_excel_passes() -> None:
    rule = ContactRule()
    job = _sample_job()

    cv_email_only = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/1/view",
        extracted_text="Reach me at dev.student@example.org",
    )
    excel_phone_only = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/2/view",
        extracted_text="No contact inside CV",
        excel_phone="+91 98765 43210",
    )
    neither = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/3/view",
        extracted_text="Graduated 2021-2025 with B.Tech",
    )

    assert rule.evaluate(cv_email_only, job).outcome is RuleOutcome.PASS
    assert rule.evaluate(excel_phone_only, job).outcome is RuleOutcome.PASS
    assert rule.evaluate(neither, job).outcome is RuleOutcome.REJECTED


def test_must_have_skills_rule_when_missing_names_skills() -> None:
    rule = MustHaveSkillsRule()
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/1/view",
        extracted_text="Skills\nPython, SQL",
    )

    result = rule.evaluate(evidence, _sample_job())

    assert result.outcome is RuleOutcome.REJECTED
    assert "Git" in result.missing_skills
    assert "Git" in result.reason


def test_must_have_skills_rule_respects_explicit_empty_projects_section() -> (
    None
):
    rule = MustHaveSkillsRule()
    job = JobTemplate(
        id=uuid4(),
        tenant_id="zemonk",
        title="Backend Intern",
        must_have_competencies=("Git",),
    )
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/1/view",
        extracted_text="Skills\nPython\nProjects\nGit",
        skills_section_text="Python",
        experience_projects_text="",
    )

    result = rule.evaluate(evidence, job)

    assert result.outcome is RuleOutcome.REJECTED
    assert result.missing_skills == ("Git",)


def test_project_links_rule_when_missing_broken_or_timed_out() -> None:
    rule = ProjectLinksRule()
    job = _sample_job()

    missing = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/1/view",
        has_projects=True,
        listed_projects_count=2,
        project_links=(
            LinkCheckResult("https://github.com/a/b", LinkAccessStatus.OK),
        ),
    )
    broken = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/2/view",
        has_projects=True,
        listed_projects_count=1,
        project_links=(
            LinkCheckResult(
                "https://github.com/a/404", LinkAccessStatus.NOT_FOUND
            ),
        ),
    )
    timed_out = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/3/view",
        has_projects=True,
        listed_projects_count=1,
        project_links=(
            LinkCheckResult(
                "https://slow-render.example.com", LinkAccessStatus.TIMEOUT
            ),
        ),
    )

    assert rule.evaluate(missing, job).outcome is RuleOutcome.REJECTED
    assert rule.evaluate(broken, job).outcome is RuleOutcome.REJECTED
    assert rule.evaluate(timed_out, job).outcome is RuleOutcome.NEEDS_REVIEW


def test_github_link_rule_when_no_projects_checks_top_profile_and_repos() -> (
    None
):
    rule = GithubLinkRule()
    job = _sample_job()

    no_github = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/1/view",
        has_projects=False,
    )
    not_at_top = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/2/view",
        has_projects=False,
        github=GithubEvidence(
            profile_url="https://github.com/candidate",
            at_top=False,
            check_status=GithubCheckStatus.OK,
            public_repos_count=5,
        ),
    )
    zero_repos = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/3/view",
        has_projects=False,
        github=GithubEvidence(
            profile_url="https://github.com/candidate",
            at_top=True,
            check_status=GithubCheckStatus.OK,
            public_repos_count=0,
        ),
    )
    rate_limited = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/4/view",
        has_projects=False,
        github=GithubEvidence(
            profile_url="https://github.com/candidate",
            at_top=True,
            check_status=GithubCheckStatus.RATE_LIMITED,
        ),
    )
    valid = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/5/view",
        has_projects=False,
        github=GithubEvidence(
            profile_url="https://github.com/candidate",
            at_top=True,
            check_status=GithubCheckStatus.OK,
            public_repos_count=3,
        ),
    )

    assert rule.evaluate(no_github, job).outcome is RuleOutcome.REJECTED
    assert rule.evaluate(not_at_top, job).outcome is RuleOutcome.REJECTED
    assert rule.evaluate(zero_repos, job).outcome is RuleOutcome.REJECTED
    assert rule.evaluate(rate_limited, job).outcome is RuleOutcome.NEEDS_REVIEW
    assert rule.evaluate(valid, job).outcome is RuleOutcome.PASS


def test_rule_engine_when_all_rules_pass_returns_recommended_with_notes() -> (
    None
):
    engine = RuleEngine()
    decision = engine.evaluate(_passing_evidence(), _sample_job())

    assert decision.status is ScreeningStatus.RECOMMENDED
    assert decision.failed_rule is None
    assert len(decision.rule_results) == 7
    assert "1-page resume bonus eligible" in decision.notes


def test_rule_engine_when_early_rule_fails_short_circuits() -> None:
    engine = RuleEngine()
    evidence = ResumeEvidence(
        resume_url="https://drive.google.com/file/d/abc/view",
        link_status=LinkAccessStatus.NO_ACCESS,
        page_count=5,
    )

    decision = engine.evaluate(evidence, _sample_job())

    assert decision.status is ScreeningStatus.REJECTED
    assert decision.failed_rule == "resume_link"
    assert len(decision.rule_results) == 1
