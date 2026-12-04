"""Screening result value objects and status state definitions."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class ScreeningStatus(StrEnum):
    """Final candidate screening statuses defined by product rules."""

    RECOMMENDED = "recommended"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


class RuleOutcome(StrEnum):
    """Outcome produced by evaluating an individual screening rule."""

    PASS = "pass"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


@dataclass(frozen=True)
class Score:
    """Bounded 0-100 match score assigned after passing hard rules."""

    value: int

    def __post_init__(self) -> None:
        """Validate that score stays within 0 to 100 inclusive."""
        if not 0 <= self.value <= 100:
            msg = f"Score must be between 0 and 100, got {self.value}"
            raise ValueError(msg)


@dataclass(frozen=True)
class RuleResult:
    """Structured outcome returned by a single hard rule."""

    rule_name: str
    outcome: RuleOutcome
    reason: str
    evidence: tuple[str, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)
    missing_skills: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ScreeningDecision:
    """Aggregated outcome from running the ordered hard-rule engine."""

    status: ScreeningStatus
    failed_rule: str | None = None
    reason: str | None = None
    missing_skills: tuple[str, ...] = field(default_factory=tuple)
    notes: tuple[str, ...] = field(default_factory=tuple)
    rule_results: tuple[RuleResult, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CandidateExportRecord:
    """Lightweight read projection of a candidate's screening outcome."""

    candidate_id: UUID
    excel_row_number: int
    status: ScreeningStatus | None = None
    score: int | None = None
    missing_skills: tuple[str, ...] = field(default_factory=tuple)
    reason: str | None = None


@dataclass(frozen=True)
class ScreeningOutcomeRecord:
    """Persisted candidate screening outcome written idempotently."""

    candidate_id: UUID
    tenant_id: str
    status: ScreeningStatus
    failed_rule: str | None = None
    score: int | None = None
    reason: str | None = None
    missing_skills: tuple[str, ...] = field(default_factory=tuple)
    model_name: str | None = None
    prompt_version: str | None = None


@dataclass(frozen=True)
class CandidateResultView:
    """Lightweight read projection of a candidate and screening outcome."""

    candidate_id: UUID
    job_id: UUID
    excel_row_number: int
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    resume_url: str = ""
    status: ScreeningStatus | None = None
    failed_rule: str | None = None
    score: int | None = None
    reason: str | None = None
    missing_skills: tuple[str, ...] = field(default_factory=tuple)
    model_name: str | None = None
    prompt_version: str | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class OverrideRecord:
    """Audit log entry recording an HR status override."""

    id: UUID
    tenant_id: str
    candidate_id: UUID
    hr_user: str
    old_status: ScreeningStatus
    new_status: ScreeningStatus
    note: str
    overridden_at: datetime | None = None
