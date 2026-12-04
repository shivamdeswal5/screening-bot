"""Use case for previewing an uploaded Excel file and suggesting mappings."""

from dataclasses import dataclass, field

from resume_screening.application.ports.excel_reader import ExcelReader
from resume_screening.application.ports.unit_of_work import UnitOfWork
from resume_screening.domain.column_mapping import (
    REQUIRED_COLUMNS,
    ColumnField,
    compute_layout_signature,
    detect_column_mapping,
)
from resume_screening.domain.entities.tenant_context import TenantContext


@dataclass(frozen=True)
class MappingPreviewResult:
    """Preview response shown to HR before confirming candidate import."""

    sheet_names: tuple[str, ...]
    selected_sheet: str
    header_row_index: int
    headers: tuple[str, ...]
    sample_rows: tuple[dict[str, str], ...]
    layout_signature: str
    suggested_mapping: dict[ColumnField, str] = field(default_factory=dict)
    unmapped_headers: tuple[str, ...] = field(default_factory=tuple)
    missing_required: tuple[ColumnField, ...] = field(default_factory=tuple)
    saved_mapping_applied: bool = False
    saved_mapping_name: str | None = None


class PreviewExcelMapping:
    """Detects headers and applies saved or auto-detected column mappings."""

    def __init__(
        self,
        excel_reader: ExcelReader,
        uow: UnitOfWork,
    ) -> None:
        """Initialize with an Excel reader port and Unit of Work."""
        self._excel_reader = excel_reader
        self._uow = uow

    def execute(
        self,
        context: TenantContext,
        workbook_bytes: bytes,
        *,
        sheet_name: str | None = None,
        sample_limit: int = 5,
    ) -> MappingPreviewResult:
        """Inspect workbook, check saved templates, and return preview."""
        preview = self._excel_reader.preview(
            workbook_bytes,
            sheet_name=sheet_name,
            sample_limit=sample_limit,
        )
        layout_signature = compute_layout_signature(preview.headers)

        with self._uow as uow:
            saved = uow.column_mappings.get_by_signature(
                context.tenant_id,
                layout_signature,
            )

        header_set = set(preview.headers)
        if saved is not None and all(
            header in header_set for header in saved.mapping.values()
        ):
            suggested = dict(saved.mapping)
            used = set(suggested.values())
            unmapped = tuple(
                header for header in preview.headers if header not in used
            )
            missing = tuple(
                req for req in REQUIRED_COLUMNS if req not in suggested
            )
            return MappingPreviewResult(
                sheet_names=preview.sheet_names,
                selected_sheet=preview.selected_sheet,
                header_row_index=preview.header_row_index,
                headers=preview.headers,
                sample_rows=preview.sample_rows,
                layout_signature=layout_signature,
                suggested_mapping=suggested,
                unmapped_headers=unmapped,
                missing_required=missing,
                saved_mapping_applied=True,
                saved_mapping_name=saved.name,
            )

        detected = detect_column_mapping(preview.headers)
        return MappingPreviewResult(
            sheet_names=preview.sheet_names,
            selected_sheet=preview.selected_sheet,
            header_row_index=preview.header_row_index,
            headers=preview.headers,
            sample_rows=preview.sample_rows,
            layout_signature=detected.layout_signature,
            suggested_mapping=dict(detected.mappings),
            unmapped_headers=detected.unmapped_headers,
            missing_required=detected.missing_required,
            saved_mapping_applied=False,
            saved_mapping_name=None,
        )
