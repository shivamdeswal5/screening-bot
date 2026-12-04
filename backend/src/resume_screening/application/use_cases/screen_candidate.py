"""Use case orchestrating deterministic screening and optional LLM scoring."""

from dataclasses import dataclass
from uuid import UUID

import structlog

from resume_screening.application.ports.github_client import GithubClient
from resume_screening.application.ports.llm_client import (
    LlmClient,
    LlmScoringError,
    LlmScoringRequest,
)
from resume_screening.application.ports.project_link_checker import (
    ProjectLinkChecker,
)
from resume_screening.application.ports.resume_parser import ParsedResume
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.application.use_cases.fetch_and_parse_resume import (
    FetchAndParseResume,
)
from resume_screening.application.use_cases.import_candidates import (
    JobNotFoundError,
)
from resume_screening.domain.entities.candidate import Candidate
from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import (
    GithubEvidence,
    LinkAccessStatus,
    LinkCheckResult,
    ResumeEvidence,
)
from resume_screening.domain.entities.screening_result import (
    ScreeningDecision,
    ScreeningOutcomeRecord,
    ScreeningStatus,
)
from resume_screening.domain.entities.tenant_context import TenantContext
from resume_screening.domain.rules import (
    ContactRule,
    MustHaveSkillsRule,
    PageLimitRule,
    ReadableTextRule,
    ResumeLinkRule,
    RuleEngine,
)

logger = structlog.get_logger(__name__)


class CandidateNotFoundError(Exception):
    """Raised when the target candidate does not exist for the tenant."""


@dataclass(frozen=True)
class _PipelineEvaluation:
    """Internal result carrying deterministic decision and scoring inputs."""

    decision: ScreeningDecision
    parsed: ParsedResume | None = None
    content_hash: str | None = None
    github: GithubEvidence = GithubEvidence()


def _build_early_rule_engine() -> RuleEngine:
    """Return rules 1-5 that run before external GitHub/project checks."""
    return RuleEngine(
        rules=(
            ResumeLinkRule(),
            ReadableTextRule(),
            PageLimitRule(max_pages=2),
            ContactRule(),
            MustHaveSkillsRule(),
        )
    )


def _format_decision_reason(decision: ScreeningDecision) -> str | None:
    """Build a concise stored reason from a rule engine decision."""
    if decision.reason:
        return decision.reason
    if decision.status is ScreeningStatus.RECOMMENDED:
        if decision.notes:
            return "; ".join(decision.notes)
        return "Passed all screening rules"
    return None


class ScreenCandidate:
    """Runs fetch, parse, hard rules, link/GitHub checks, and LLM scoring."""

    def __init__(
        self,
        *,
        uow: UnitOfWork,
        fetch_and_parse: FetchAndParseResume,
        link_checker: ProjectLinkChecker,
        github_client: GithubClient,
        llm_client: LlmClient | None = None,
        early_engine: RuleEngine | None = None,
        full_engine: RuleEngine | None = None,
    ) -> None:
        """Initialize pipeline dependencies, optional LLM, and rule engines."""
        self._uow = uow
        self._fetch_and_parse = fetch_and_parse
        self._link_checker = link_checker
        self._github_client = github_client
        self._llm_client = llm_client
        self._early_engine = early_engine or _build_early_rule_engine()
        self._full_engine = full_engine or RuleEngine()

    def execute(
        self,
        context: TenantContext,
        *,
        candidate_id: UUID,
        batch_run_id: UUID | None = None,
    ) -> ScreeningOutcomeRecord:
        """Screen one candidate idempotently and isolate unexpected errors."""
        with self._uow as uow:
            candidate = uow.candidates.get_by_id(
                context.tenant_id,
                candidate_id,
            )
            if candidate is None:
                msg = f"Candidate {candidate_id} not found"
                raise CandidateNotFoundError(msg)
            job = uow.jobs.get_by_id(context.tenant_id, candidate.job_id)
            if job is None:
                msg = f"Job {candidate.job_id} not found"
                raise JobNotFoundError(msg)

        try:
            evaluation = self._run_pipeline(
                context,
                candidate=candidate,
                job=job,
            )
            outcome = self._finalize_outcome(
                context=context,
                candidate=candidate,
                job=job,
                evaluation=evaluation,
            )
        except Exception as exc:
            logger.exception(
                "candidate_screening_unexpected_error",
                tenant_id=context.tenant_id,
                candidate_id=str(candidate_id),
                error_type=type(exc).__name__,
            )
            outcome = ScreeningOutcomeRecord(
                candidate_id=candidate.id,
                tenant_id=context.tenant_id,
                status=ScreeningStatus.NEEDS_REVIEW,
                failed_rule="pipeline_error",
                score=None,
                reason=f"Unexpected screening error: {type(exc).__name__}",
                missing_skills=(),
            )

        with self._uow as uow:
            uow.screening_results.upsert_result(outcome)
            if batch_run_id is not None:
                uow.batch_runs.sync_progress(context.tenant_id, batch_run_id)
            uow.commit()

        logger.info(
            "candidate_screened",
            tenant_id=context.tenant_id,
            candidate_id=str(candidate_id),
            status=outcome.status.value,
            failed_rule=outcome.failed_rule,
            scored=outcome.score is not None,
        )
        return outcome

    def _run_pipeline(
        self,
        context: TenantContext,
        *,
        candidate: Candidate,
        job: JobTemplate,
    ) -> _PipelineEvaluation:
        """Execute deterministic screening stages with early short-circuit."""
        if not candidate.resume_url.strip():
            decision = self._early_engine.evaluate(
                ResumeEvidence(resume_url=candidate.resume_url),
                job,
            )
            return _PipelineEvaluation(decision=decision)

        fetched = self._fetch_and_parse.execute(
            context,
            candidate_id=candidate.id,
            resume_url=candidate.resume_url,
        )
        if (
            fetched.link_status is not LinkAccessStatus.OK
            or fetched.parsed is None
        ):
            decision = self._early_engine.evaluate(
                ResumeEvidence(
                    resume_url=candidate.resume_url,
                    link_status=fetched.link_status,
                ),
                job,
            )
            return _PipelineEvaluation(decision=decision)

        parsed = fetched.parsed
        early_evidence = self._build_evidence(
            candidate=candidate,
            parsed=parsed,
            project_links=(),
            github=GithubEvidence(),
        )
        early_decision = self._early_engine.evaluate(early_evidence, job)
        if early_decision.status is not ScreeningStatus.RECOMMENDED:
            return _PipelineEvaluation(
                decision=early_decision,
                parsed=parsed,
                content_hash=fetched.content_hash,
            )

        project_links: tuple[LinkCheckResult, ...] = ()
        github = GithubEvidence(
            profile_url=parsed.github_url,
            at_top=parsed.github_at_top,
        )

        if parsed.has_projects or parsed.listed_projects_count > 0:
            if parsed.project_urls:
                project_links = self._link_checker.check_urls(
                    parsed.project_urls
                )
        elif parsed.github_url:
            github = self._github_client.check_profile(
                parsed.github_url,
                at_top=parsed.github_at_top,
            )

        full_evidence = self._build_evidence(
            candidate=candidate,
            parsed=parsed,
            project_links=project_links,
            github=github,
        )
        full_decision = self._full_engine.evaluate(full_evidence, job)
        return _PipelineEvaluation(
            decision=full_decision,
            parsed=parsed,
            content_hash=fetched.content_hash,
            github=github,
        )

    def _finalize_outcome(
        self,
        *,
        context: TenantContext,
        candidate: Candidate,
        job: JobTemplate,
        evaluation: _PipelineEvaluation,
    ) -> ScreeningOutcomeRecord:
        """Apply optional LLM scoring only when all hard rules pass."""
        decision = evaluation.decision
        if (
            decision.status is not ScreeningStatus.RECOMMENDED
            or self._llm_client is None
            or evaluation.parsed is None
        ):
            return ScreeningOutcomeRecord(
                candidate_id=candidate.id,
                tenant_id=context.tenant_id,
                status=decision.status,
                failed_rule=decision.failed_rule,
                score=None,
                reason=_format_decision_reason(decision),
                missing_skills=decision.missing_skills,
            )

        request = LlmScoringRequest(
            job_title=job.title,
            must_have_competencies=job.must_have_competencies,
            nice_to_have_competencies=job.nice_to_have_competencies,
            resume_text=evaluation.parsed.extracted_text,
            candidate_name=candidate.name,
            candidate_email=candidate.contact.email,
            candidate_phone=candidate.contact.phone,
            content_hash=evaluation.content_hash,
            page_count=evaluation.parsed.page_count,
            github_non_fork_repos=evaluation.github.non_fork_repos_count,
            github_recent_activity=evaluation.github.has_recent_activity,
            rule_notes=decision.notes,
        )
        try:
            scored = self._llm_client.score_resume(request)
        except LlmScoringError as exc:
            logger.warning(
                "llm_scoring_failed_flagged_review",
                tenant_id=context.tenant_id,
                candidate_id=str(candidate.id),
                error_type=type(exc).__name__,
            )
            return ScreeningOutcomeRecord(
                candidate_id=candidate.id,
                tenant_id=context.tenant_id,
                status=ScreeningStatus.NEEDS_REVIEW,
                failed_rule="llm_scoring",
                score=None,
                reason=f"LLM scoring unavailable: {type(exc).__name__}",
                missing_skills=(),
                model_name=self._llm_client.model_name,
                prompt_version=self._llm_client.prompt_version,
            )

        reason_parts = [
            f'{item.claim} ("{item.quote}")' for item in scored.reasons
        ]
        if decision.notes:
            reason_parts.extend(decision.notes)
        return ScreeningOutcomeRecord(
            candidate_id=candidate.id,
            tenant_id=context.tenant_id,
            status=ScreeningStatus.RECOMMENDED,
            failed_rule=None,
            score=scored.score.value,
            reason="; ".join(reason_parts) or "Recommended",
            missing_skills=scored.missing_nice_to_have,
            model_name=scored.model_name,
            prompt_version=scored.prompt_version,
        )

    @staticmethod
    def _build_evidence(
        *,
        candidate: Candidate,
        parsed: ParsedResume,
        project_links: tuple[LinkCheckResult, ...],
        github: GithubEvidence,
    ) -> ResumeEvidence:
        """Assemble pure domain ResumeEvidence snapshot from parsed data."""
        return ResumeEvidence(
            resume_url=candidate.resume_url,
            link_status=LinkAccessStatus.OK,
            is_readable=parsed.is_readable,
            extracted_text=parsed.extracted_text,
            page_count=parsed.page_count,
            skills_section_text=parsed.skills_section_text,
            experience_projects_text=parsed.experience_projects_text,
            excel_phone=candidate.contact.phone,
            excel_email=candidate.contact.email,
            has_projects=parsed.has_projects,
            listed_projects_count=parsed.listed_projects_count,
            project_links=project_links,
            github=github,
        )
