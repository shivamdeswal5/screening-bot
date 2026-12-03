"""Domain entities package exports."""

from resume_screening.domain.entities.candidate import (
    Candidate,
    CandidateContact,
)
from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import (
    GithubCheckStatus,
    GithubEvidence,
    LinkAccessStatus,
    LinkCheckResult,
    ResumeEvidence,
)
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
    Score,
    ScreeningDecision,
    ScreeningStatus,
)
from resume_screening.domain.entities.tenant_context import TenantContext

__all__ = [
    "Candidate",
    "CandidateContact",
    "GithubCheckStatus",
    "GithubEvidence",
    "JobTemplate",
    "LinkAccessStatus",
    "LinkCheckResult",
    "ResumeEvidence",
    "RuleOutcome",
    "RuleResult",
    "Score",
    "ScreeningDecision",
    "ScreeningStatus",
    "TenantContext",
]
