"""Openpyxl-based Excel writer appending screening columns safely."""

import xml.etree.ElementTree as ET
from collections.abc import Sequence
from io import BytesIO
from zipfile import BadZipFile

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.worksheet import Worksheet

from resume_screening.application.ports.excel_reader import ExcelParseError
from resume_screening.application.ports.excel_writer import ExportResultRow

_EXPORT_HEADERS: tuple[str, ...] = (
    "Status",
    "Score",
    "Missing skills",
    "Reason",
)
_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@")


def sanitize_excel_cell(value: str | None) -> str:
    """Escape leading formula characters to prevent Excel formula injection."""
    if value is None:
        return ""
    stripped = value.lstrip()
    if stripped.startswith(_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def _find_last_used_column(ws: Worksheet) -> int:
    """Return the rightmost column index containing any non-empty cell."""
    last_col = 0
    for row in ws.iter_rows(
        min_row=1,
        max_row=ws.max_row,
        min_col=1,
        max_col=ws.max_column,
    ):
        for cell in row:
            if (
                cell.value is not None
                and str(cell.value).strip() != ""
                and cell.column is not None
                and cell.column > last_col
            ):
                last_col = cell.column
    return last_col


class OpenpyxlExcelWriter:
    """Writes screening outcomes onto the original Excel workbook."""

    def write_results(
        self,
        workbook_bytes: bytes,
        *,
        sheet_name: str,
        header_row_index: int,
        rows: Sequence[ExportResultRow],
    ) -> bytes:
        """Preserve original sheets/columns and append screening columns."""
        if not workbook_bytes:
            msg = "Source Excel workbook is empty"
            raise ExcelParseError(msg)
        if header_row_index < 1:
            msg = f"Invalid header_row_index: {header_row_index}"
            raise ExcelParseError(msg)

        try:
            workbook = openpyxl.load_workbook(BytesIO(workbook_bytes))
        except (
            InvalidFileException,
            BadZipFile,
            OSError,
            EOFError,
            ValueError,
            KeyError,
            TypeError,
            ET.ParseError,
        ) as exc:
            msg = "Unable to open source Excel workbook for export"
            raise ExcelParseError(msg) from exc

        try:
            if sheet_name not in workbook.sheetnames:
                msg = f"Sheet '{sheet_name}' not found in workbook"
                raise ExcelParseError(msg)

            ws = workbook[sheet_name]
            start_col = _find_last_used_column(ws) + 1

            for offset, header in enumerate(_EXPORT_HEADERS):
                ws.cell(
                    row=header_row_index,
                    column=start_col + offset,
                    value=header,
                )

            for row in rows:
                if row.excel_row_number <= header_row_index:
                    msg = (
                        f"Invalid export row {row.excel_row_number} "
                        f"(must be after header row {header_row_index})"
                    )
                    raise ExcelParseError(msg)

                missing_text = ", ".join(row.missing_skills)
                ws.cell(
                    row=row.excel_row_number,
                    column=start_col,
                    value=sanitize_excel_cell(row.status_label),
                )
                ws.cell(
                    row=row.excel_row_number,
                    column=start_col + 1,
                    value=row.score,
                )
                ws.cell(
                    row=row.excel_row_number,
                    column=start_col + 2,
                    value=sanitize_excel_cell(missing_text),
                )
                ws.cell(
                    row=row.excel_row_number,
                    column=start_col + 3,
                    value=sanitize_excel_cell(row.reason),
                )

            output = BytesIO()
            workbook.save(output)
            return output.getvalue()
        finally:
            workbook.close()
