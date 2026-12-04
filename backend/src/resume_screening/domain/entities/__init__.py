"""Domain entities package exports."""

from resume_screening.domain.entities.batch_run import (
    BatchRun,
    BatchRunStatus,
)
from resume_screening.domain.entities.candidate import (
    Candidate,
    CandidateContact,
)
from resume_screening.domain.entities.column_mapping_template import (
    ColumnMappingTemplate,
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
    CandidateExportRecord,
    CandidateResultView,
    OverrideRecord,
    RuleOutcome,
    RuleResult,
    Score,
    ScreeningDecision,
    ScreeningOutcomeRecord,
    ScreeningStatus,
)
from resume_screening.domain.entities.tenant_context import TenantContext

__all__ = [
    "BatchRun",
    "BatchRunStatus",
    "Candidate",
    "CandidateContact",
    "CandidateExportRecord",
    "CandidateResultView",
    "ColumnMappingTemplate",
    "GithubCheckStatus",
    "GithubEvidence",
    "JobTemplate",
    "LinkAccessStatus",
    "LinkCheckResult",
    "OverrideRecord",
    "ResumeEvidence",
    "RuleOutcome",
    "RuleResult",
    "Score",
    "ScreeningDecision",
    "ScreeningOutcomeRecord",
    "ScreeningStatus",
    "TenantContext",
]
