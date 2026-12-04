"""LLM scoring port and structured scoring request/response types."""

from dataclasses import dataclass, field
from typing import Protocol

from resume_screening.domain.entities.screening_result import Score


class LlmScoringError(Exception):
    """Raised when LLM scoring fails, times out, or produces bad output."""


@dataclass(frozen=True)
class QuotedReason:
    """Single LLM evaluation point backed by a verbatim CV quote."""

    claim: str
    quote: str


@dataclass(frozen=True)
class LlmScoringRequest:
    """Inputs supplied to the LLM scoring pipeline."""

    job_title: str
    must_have_competencies: tuple[str, ...]
    nice_to_have_competencies: tuple[str, ...]
    resume_text: str
    candidate_name: str | None = None
    candidate_email: str | None = None
    candidate_phone: str | None = None
    content_hash: str | None = None
    page_count: int | None = None
    github_non_fork_repos: int = 0
    github_recent_activity: bool = False
    rule_notes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class LlmScoringResult:
    """Validated LLM match score and quote-verified explanation."""

    score: Score
    reasons: tuple[QuotedReason, ...] = field(default_factory=tuple)
    missing_nice_to_have: tuple[str, ...] = field(default_factory=tuple)
    tie_breaker_notes: tuple[str, ...] = field(default_factory=tuple)
    model_name: str = ""
    prompt_version: str = ""


class LlmClient(Protocol):
    """Provider-agnostic interface for scoring resumes that pass hard rules."""

    @property
    def model_name(self) -> str:
        """Return configured LLM model identifier."""
        ...

    @property
    def prompt_version(self) -> str:
        """Return prompt template version identifier."""
        ...

    def score_resume(self, request: LlmScoringRequest) -> LlmScoringResult:
        """Score a candidate resume against job competencies."""
        ...
