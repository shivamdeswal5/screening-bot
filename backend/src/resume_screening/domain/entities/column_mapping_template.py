"""Domain entity representing a saved Excel column mapping template."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from uuid import UUID

from resume_screening.domain.column_mapping import ColumnField


@dataclass(frozen=True)
class ColumnMappingTemplate:
    """Saved mapping between canonical fields and raw Excel headers."""

    id: UUID
    tenant_id: str
    layout_signature: str
    mapping: Mapping[ColumnField, str] = field(default_factory=dict)
    header_row_index: int = 1
    sheet_name: str | None = None
    name: str | None = None
