"""Pydantic schemas for job templates, Excel mapping preview, and import."""

from datetime import datetime
from uuid import UUID

from pydantic import Field

from resume_screening.domain.column_mapping import ColumnField
from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.interfaces.api.schemas.base import CamelSchema


class JobCreateRequest(CamelSchema):
    """Payload to create a configurable job screening template."""

    title: str = Field(min_length=1, max_length=200)
    must_have_competencies: list[str] = Field(default_factory=list)
    nice_to_have_competencies: list[str] = Field(default_factory=list)


class JobUpdateRequest(CamelSchema):
    """Partial update payload for a job template."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    must_have_competencies: list[str] | None = None
    nice_to_have_competencies: list[str] | None = None


class JobResponse(CamelSchema):
    """Job template representation returned by the API."""

    id: UUID
    title: str
    must_have_competencies: list[str]
    nice_to_have_competencies: list[str]
    has_source_excel: bool
    source_filename: str | None = None
    created_at: datetime | None = None

    @classmethod
    def from_domain(cls, job: JobTemplate) -> "JobResponse":
        """Build API schema from a JobTemplate domain entity."""
        return cls(
            id=job.id,
            title=job.title,
            must_have_competencies=list(job.must_have_competencies),
            nice_to_have_competencies=list(job.nice_to_have_competencies),
            has_source_excel=bool(job.source_excel_key),
            source_filename=job.source_filename,
            created_at=job.created_at,
        )


class MappingPreviewResponse(CamelSchema):
    """Preview of detected sheets, headers, sample rows, and mapping."""

    sheet_names: list[str]
    selected_sheet: str
    header_row_index: int
    headers: list[str]
    sample_rows: list[dict[str, str]]
    layout_signature: str
    suggested_mapping: dict[ColumnField, str]
    unmapped_headers: list[str]
    missing_required: list[ColumnField]
    saved_mapping_applied: bool
    saved_mapping_name: str | None = None


class ImportCandidatesResponse(CamelSchema):
    """Summary returned after importing candidate rows from Excel."""

    job_id: UUID
    imported_count: int
    layout_signature: str
    mapping_saved: bool


class ColumnMappingResponse(CamelSchema):
    """Saved Excel column mapping template."""

    id: UUID
    layout_signature: str
    name: str | None = None
    sheet_name: str | None = None
    header_row_index: int
    mapping: dict[ColumnField, str]
