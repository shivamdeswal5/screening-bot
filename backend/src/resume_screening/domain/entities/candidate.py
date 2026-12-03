"""Candidate domain entities and contact models."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class CandidateContact:
    """Contact details provided for a candidate."""

    phone: str | None = None
    email: str | None = None


@dataclass(frozen=True)
class Candidate:
    """Represents a candidate imported for a screening job."""

    id: UUID
    tenant_id: str
    job_id: UUID
    resume_url: str
    excel_row_number: int
    name: str | None = None
    contact: CandidateContact = CandidateContact()
