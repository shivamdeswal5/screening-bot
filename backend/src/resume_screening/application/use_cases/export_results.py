"""Use case for exporting screening outcomes back to the original Excel."""

from uuid import UUID

import structlog

from resume_screening.application.ports.excel_writer import (
    ExcelWriter,
    ExportResultRow,
)
from resume_screening.application.ports.file_storage import (
    FileStorage,
    StoredFileNotFoundError,
)
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.application.use_cases.import_candidates import (
    JobNotFoundError,
)
from resume_screening.domain.entities.screening_result import ScreeningStatus
from resume_screening.domain.entities.tenant_context import TenantContext

logger = structlog.get_logger(__name__)

_STATUS_EXPORT_LABELS: dict[ScreeningStatus, str] = {
    ScreeningStatus.RECOMMENDED: "Recommended",
    ScreeningStatus.REJECTED: "Rejected",
    ScreeningStatus.NEEDS_REVIEW: "Needs review",
}


class SourceWorkbookMissingError(Exception):
    """Raised when a job has no stored Excel workbook available for export."""


class ExportResults:
    """Appends screening statuses, scores, and reasons to the input sheet."""

    def __init__(
        self,
        excel_writer: ExcelWriter,
        uow: UnitOfWork,
        file_storage: FileStorage | None = None,
    ) -> None:
        """Initialize with Excel writer, Unit of Work, and optional storage."""
        self._excel_writer = excel_writer
        self._uow = uow
        self._file_storage = file_storage

    def execute(
        self,
        context: TenantContext,
        *,
        job_id: UUID,
        workbook_bytes: bytes | None = None,
        sheet_name: str | None = None,
        header_row_index: int | None = None,
    ) -> bytes:
        """Load job export projections and write columns into workbook."""
        with self._uow as uow:
            job = uow.jobs.get_by_id(context.tenant_id, job_id)
            if job is None:
                msg = f"Job {job_id} not found"
                raise JobNotFoundError(msg)
            records = uow.screening_results.list_export_records_by_job(
                context.tenant_id,
                job_id,
            )

        resolved_sheet = sheet_name or job.source_sheet_name
        resolved_header_row = header_row_index or job.source_header_row
        resolved_bytes = workbook_bytes

        if resolved_bytes is None:
            if (
                self._file_storage is None
                or not job.source_excel_key
                or not resolved_sheet
                or resolved_header_row is None
            ):
                msg = f"No uploaded Excel workbook stored for job {job_id}"
                raise SourceWorkbookMissingError(msg)
            try:
                resolved_bytes = self._file_storage.get_bytes(
                    job.source_excel_key
                )
            except StoredFileNotFoundError as exc:
                msg = f"Stored Excel workbook missing for job {job_id}"
                raise SourceWorkbookMissingError(msg) from exc

        if not resolved_sheet or resolved_header_row is None:
            msg = "sheet_name and header_row_index are required for export"
            raise SourceWorkbookMissingError(msg)

        export_rows = tuple(
            ExportResultRow(
                excel_row_number=record.excel_row_number,
                status_label=(
                    _STATUS_EXPORT_LABELS[record.status]
                    if record.status is not None
                    else "Pending"
                ),
                score=record.score,
                missing_skills=record.missing_skills,
                reason=record.reason,
            )
            for record in records
        )
        exported_bytes = self._excel_writer.write_results(
            resolved_bytes,
            sheet_name=resolved_sheet,
            header_row_index=resolved_header_row,
            rows=export_rows,
        )
        logger.info(
            "results_exported",
            tenant_id=context.tenant_id,
            job_id=str(job_id),
            exported_count=len(export_rows),
        )
        return exported_bytes
