"""Use case for importing candidates and saving confirmed Excel mappings."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

import structlog

from resume_screening.application.ports.excel_reader import ExcelReader
from resume_screening.application.ports.file_storage import FileStorage
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.domain.column_mapping import (
    ColumnField,
    compute_layout_signature,
)
from resume_screening.domain.entities.candidate import (
    Candidate,
    CandidateContact,
)
from resume_screening.domain.entities.column_mapping_template import (
    ColumnMappingTemplate,
)
from resume_screening.domain.entities.tenant_context import TenantContext

logger = structlog.get_logger(__name__)


class JobNotFoundError(Exception):
    """Raised when the target job does not exist for the active tenant."""


class InvalidMappingError(Exception):
    """Raised when a confirmed Excel column mapping is invalid."""


@dataclass(frozen=True)
class ImportCandidatesResult:
    """Summary returned after importing candidate rows from Excel."""

    job_id: UUID
    imported_count: int
    layout_signature: str
    mapping_saved: bool
    source_excel_key: str | None = None


class ImportCandidates:
    """Reads mapped Excel rows and persists candidates atomically."""

    def __init__(
        self,
        excel_reader: ExcelReader,
        uow: UnitOfWork,
        file_storage: FileStorage | None = None,
    ) -> None:
        """Initialize with Excel reader, Unit of Work, and optional storage."""
        self._excel_reader = excel_reader
        self._uow = uow
        self._file_storage = file_storage

    def execute(
        self,
        context: TenantContext,
        *,
        job_id: UUID,
        workbook_bytes: bytes,
        sheet_name: str,
        header_row_index: int,
        confirmed_mapping: Mapping[ColumnField, str],
        save_mapping: bool = True,
        mapping_name: str | None = None,
        source_filename: str | None = None,
    ) -> ImportCandidatesResult:
        """Validate mapping, parse workbook, and persist candidates."""
        _validate_mapping(confirmed_mapping)
        parsed = self._excel_reader.read_candidates(
            workbook_bytes,
            sheet_name=sheet_name,
            header_row_index=header_row_index,
            mapping=confirmed_mapping,
        )
        layout_signature = compute_layout_signature(parsed.headers)

        candidates = tuple(
            Candidate(
                id=uuid4(),
                tenant_id=context.tenant_id,
                job_id=job_id,
                resume_url=row.resume_url,
                excel_row_number=row.excel_row_number,
                name=row.name,
                contact=CandidateContact(phone=row.phone, email=row.email),
            )
            for row in parsed.candidates
        )

        stored_key: str | None = None
        with self._uow as uow:
            job = uow.jobs.get_by_id(context.tenant_id, job_id)
            if job is None:
                msg = f"Job {job_id} not found"
                raise JobNotFoundError(msg)

            if self._file_storage is not None:
                raw_key = f"{context.tenant_id}/{job_id}/source.xlsx"
                stored_key = self._file_storage.put_bytes(
                    raw_key,
                    workbook_bytes,
                )
                uow.jobs.update(
                    replace(
                        job,
                        source_excel_key=stored_key,
                        source_sheet_name=sheet_name,
                        source_header_row=header_row_index,
                        source_filename=source_filename or "candidates.xlsx",
                    )
                )

            uow.candidates.add_many(candidates)
            if save_mapping:
                uow.column_mappings.upsert(
                    ColumnMappingTemplate(
                        id=uuid4(),
                        tenant_id=context.tenant_id,
                        layout_signature=layout_signature,
                        mapping=dict(confirmed_mapping),
                        header_row_index=header_row_index,
                        sheet_name=sheet_name,
                        name=mapping_name,
                    )
                )
            uow.commit()

        logger.info(
            "candidates_imported",
            tenant_id=context.tenant_id,
            job_id=str(job_id),
            imported_count=len(candidates),
            layout_signature=layout_signature,
            mapping_saved=save_mapping,
            stored_source_excel=stored_key is not None,
        )
        return ImportCandidatesResult(
            job_id=job_id,
            imported_count=len(candidates),
            layout_signature=layout_signature,
            mapping_saved=save_mapping,
            source_excel_key=stored_key,
        )


def _validate_mapping(mapping: Mapping[ColumnField, str]) -> None:
    """Validate that required fields exist and headers are non-empty."""
    if ColumnField.RESUME_URL not in mapping:
        msg = "Confirmed mapping must include resume_url"
        raise InvalidMappingError(msg)

    seen_headers: set[str] = set()
    for field_name, header in mapping.items():
        if not header.strip():
            msg = f"Mapped header for {field_name.value} cannot be empty"
            raise InvalidMappingError(msg)
        if header in seen_headers:
            msg = f"Header '{header}' cannot be mapped to multiple fields"
            raise InvalidMappingError(msg)
        seen_headers.add(header)
