"""Job template entity holding configurable competency requirements."""

from dataclasses import dataclass, field
from uuid import UUID


@dataclass(frozen=True)
class JobTemplate:
    """Configurable screening criteria for a job opening."""

    id: UUID
    tenant_id: str
    title: str
    must_have_competencies: tuple[str, ...] = field(default_factory=tuple)
    nice_to_have_competencies: tuple[str, ...] = field(default_factory=tuple)
