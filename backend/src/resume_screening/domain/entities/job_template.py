"""Job template entity holding configurable competency requirements."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class JobTemplate:
    """Configurable screening criteria for a job opening."""

    id: UUID
    tenant_id: str
    title: str
    must_have_competencies: tuple[str, ...] = field(default_factory=tuple)
    nice_to_have_competencies: tuple[str, ...] = field(default_factory=tuple)
    source_excel_key: str | None = None
    source_sheet_name: str | None = None
    source_header_row: int | None = None
    source_filename: str | None = None
    created_at: datetime | None = None
