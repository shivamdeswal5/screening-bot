"""Domain entities for tracking screening batch run progress."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class BatchRunStatus(StrEnum):
    """Lifecycle states of a screening batch execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"


@dataclass(frozen=True)
class BatchRun:
    """Progress snapshot of a job screening batch."""

    id: UUID
    tenant_id: str
    job_id: UUID
    status: BatchRunStatus = BatchRunStatus.PENDING
    total_candidates: int = 0
    processed_count: int = 0
    recommended_count: int = 0
    rejected_count: int = 0
    needs_review_count: int = 0
    started_at: datetime | None = None
    completed_at: datetime | None = None
