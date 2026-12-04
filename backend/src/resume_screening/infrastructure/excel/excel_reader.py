"""Openpyxl-based Anti-Corruption Layer for reading campus Excel sheets."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from io import BytesIO
from zipfile import BadZipFile

import openpyxl
from openpyxl.cell.cell import Cell
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.worksheet import Worksheet

from resume_screening.application.ports.excel_reader import (
    ExcelCandidateRow,
    ExcelParseError,
    ExcelPreviewData,
    ExcelReadResult,
)
from resume_screening.domain.column_mapping import (
    ColumnField,
    detect_column_mapping,
)

_MAX_HEADER_SCAN_ROWS = 25
_HYPERLINK_FORMULA_RE = re.compile(
    r'^\s*=\s*HYPERLINK\s*\(\s*"([^"]+)"',
    re.IGNORECASE,
)


def _cell_to_text(cell: Cell) -> str | None:
    """Convert an openpyxl cell value into a stripped string or None."""
    value = cell.value
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    if isinstance(value, int):
        return str(value)
    text = str(value).strip()
    return text or None


def _cell_to_url_or_text(cell: Cell) -> str | None:
    """Extract hyperlink target first, then HYPERLINK formula, then text."""
    hyperlink = cell.hyperlink
    if hyperlink is not None and hyperlink.target:
        target = str(hyperlink.target).strip()
        if target:
            location = (
                str(hyperlink.location).strip() if hyperlink.location else ""
            )
            if location and "#" not in target:
                return f"{target}#{location}"
            return target

    if isinstance(cell.value, str):
        match = _HYPERLINK_FORMULA_RE.match(cell.value)
        if match:
            url = match.group(1).strip()
            if url:
                return url

    return _cell_to_text(cell)


def _extract_row_headers(
    ws: Worksheet,
    row_index: int,
) -> dict[int, str]:
    """Return {col_index: header_text} for non-empty cells in a row."""
    headers: dict[int, str] = {}
    for col_idx in range(1, ws.max_column + 1):
        cell = ws.cell(row=row_index, column=col_idx)
        text = _cell_to_text(cell)
        if text is not None:
            headers[col_idx] = text
    return headers


def _has_non_empty_row_below(ws: Worksheet, row_index: int) -> bool:
    """Return True if at least one non-empty row exists below row_index."""
    for next_row in range(row_index + 1, ws.max_row + 1):
        for col_idx in range(1, ws.max_column + 1):
            if _cell_to_text(ws.cell(row=next_row, column=col_idx)) is not None:
                return True
    return False


def _score_header_candidate(
    ws: Worksheet,
    row_index: int,
) -> tuple[int, int, int, int, int] | None:
    """Score a candidate header row; higher tuple wins."""
    headers = _extract_row_headers(ws, row_index)
    if not headers:
        return None

    header_values = list(headers.values())
    mapping = detect_column_mapping(header_values)
    matched_count = len(mapping.mappings)
    has_resume_url = int(ColumnField.RESUME_URL in mapping.mappings)

    if len(headers) < 2 and matched_count == 0:
        return None

    has_data_below = int(_has_non_empty_row_below(ws, row_index))
    return (
        has_resume_url,
        matched_count,
        has_data_below,
        len(headers),
        -row_index,
    )


def _detect_header_row(ws: Worksheet) -> tuple[int, dict[int, str]]:
    """Find the most likely header row index (1-based) and its columns."""
    max_scan = min(ws.max_row, _MAX_HEADER_SCAN_ROWS)
    best_score: tuple[int, int, int, int, int] | None = None
    best_row_idx: int | None = None

    for row_idx in range(1, max_scan + 1):
        score = _score_header_candidate(ws, row_idx)
        if score is not None and (best_score is None or score > best_score):
            best_score = score
            best_row_idx = row_idx

    if best_row_idx is None:
        for row_idx in range(1, max_scan + 1):
            fallback_headers = _extract_row_headers(ws, row_idx)
            if fallback_headers:
                return row_idx, fallback_headers
        msg = f"Sheet '{ws.title}' has no header row or data"
        raise ExcelParseError(msg)

    return best_row_idx, _extract_row_headers(ws, best_row_idx)


def _load_workbook(workbook_bytes: bytes) -> openpyxl.Workbook:
    """Load an .xlsx workbook from bytes or raise ExcelParseError."""
    if not workbook_bytes:
        msg = "Uploaded Excel file is empty"
        raise ExcelParseError(msg)
    try:
        return openpyxl.load_workbook(BytesIO(workbook_bytes), data_only=False)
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
        msg = "Unable to read Excel workbook"
        raise ExcelParseError(msg) from exc


class OpenpyxlExcelReader:
    """Reads campus Excel sheets, detects headers, and resolves hyperlinks."""

    def preview(
        self,
        workbook_bytes: bytes,
        *,
        sheet_name: str | None = None,
        sample_limit: int = 5,
    ) -> ExcelPreviewData:
        """Inspect sheets, detect header row, and extract sample rows."""
        workbook = _load_workbook(workbook_bytes)
        try:
            sheet_names = tuple(workbook.sheetnames)
            if not sheet_names:
                msg = "Workbook contains no worksheets"
                raise ExcelParseError(msg)

            ws, header_row_idx, header_map = self._select_sheet(
                workbook,
                sheet_name=sheet_name,
            )
            headers = tuple(header_map.values())
            sample_rows = self._read_sample_rows(
                ws,
                header_row_idx=header_row_idx,
                header_map=header_map,
                sample_limit=sample_limit,
            )
            return ExcelPreviewData(
                sheet_names=sheet_names,
                selected_sheet=ws.title,
                header_row_index=header_row_idx,
                headers=headers,
                sample_rows=sample_rows,
            )
        finally:
            workbook.close()

    def read_candidates(
        self,
        workbook_bytes: bytes,
        *,
        sheet_name: str,
        header_row_index: int,
        mapping: Mapping[ColumnField, str],
    ) -> ExcelReadResult:
        """Extract candidate rows from a sheet using the confirmed mapping."""
        if ColumnField.RESUME_URL not in mapping:
            msg = "Column mapping must include resume_url"
            raise ExcelParseError(msg)
        if header_row_index < 1:
            msg = f"Invalid header_row_index: {header_row_index}"
            raise ExcelParseError(msg)

        workbook = _load_workbook(workbook_bytes)
        try:
            if sheet_name not in workbook.sheetnames:
                msg = f"Sheet '{sheet_name}' not found in workbook"
                raise ExcelParseError(msg)

            ws = workbook[sheet_name]
            header_map = _extract_row_headers(ws, header_row_index)
            header_to_col: dict[str, int] = {}
            for col_idx, header_name in header_map.items():
                header_to_col.setdefault(header_name, col_idx)

            field_cols: dict[ColumnField, int] = {}
            for field_name, header_name in mapping.items():
                if header_name not in header_to_col:
                    msg = (
                        f"Mapped header '{header_name}' not found on row "
                        f"{header_row_index} of sheet '{sheet_name}'"
                    )
                    raise ExcelParseError(msg)
                field_cols[field_name] = header_to_col[header_name]

            rows: list[ExcelCandidateRow] = []
            for row_idx in range(header_row_index + 1, ws.max_row + 1):
                if self._is_row_empty(ws, row_idx, header_map):
                    continue

                resume_cell = ws.cell(
                    row=row_idx,
                    column=field_cols[ColumnField.RESUME_URL],
                )
                resume_url = _cell_to_url_or_text(resume_cell) or ""

                name = self._read_optional_text(
                    ws,
                    row_idx,
                    field_cols.get(ColumnField.NAME),
                )
                email = self._read_optional_text(
                    ws,
                    row_idx,
                    field_cols.get(ColumnField.EMAIL),
                )
                phone = self._read_optional_text(
                    ws,
                    row_idx,
                    field_cols.get(ColumnField.PHONE),
                )
                rows.append(
                    ExcelCandidateRow(
                        excel_row_number=row_idx,
                        resume_url=resume_url,
                        name=name,
                        email=email,
                        phone=phone,
                    )
                )

            return ExcelReadResult(
                headers=tuple(header_map.values()),
                candidates=tuple(rows),
            )
        finally:
            workbook.close()

    def _select_sheet(
        self,
        workbook: openpyxl.Workbook,
        *,
        sheet_name: str | None,
    ) -> tuple[Worksheet, int, dict[int, str]]:
        """Select explicit sheet or best candidate sheet automatically."""
        if sheet_name is not None:
            if sheet_name not in workbook.sheetnames:
                msg = f"Sheet '{sheet_name}' not found in workbook"
                raise ExcelParseError(msg)
            ws = workbook[sheet_name]
            header_row_idx, header_map = _detect_header_row(ws)
            return ws, header_row_idx, header_map

        best_choice: (
            tuple[
                tuple[int, int, int, int, int, int],
                Worksheet,
                int,
                dict[int, str],
            ]
            | None
        ) = None

        for idx, name in enumerate(workbook.sheetnames):
            ws = workbook[name]
            try:
                header_row_idx, header_map = _detect_header_row(ws)
            except ExcelParseError:
                continue

            row_score = _score_header_candidate(ws, header_row_idx)
            if row_score is None:
                row_score = (0, 0, 0, len(header_map), -header_row_idx)

            is_visible = int(ws.sheet_state == "visible")
            sheet_rank = (
                is_visible,
                row_score[0],
                row_score[1],
                row_score[2],
                row_score[3],
                -idx,
            )
            if best_choice is None or sheet_rank > best_choice[0]:
                best_choice = (sheet_rank, ws, header_row_idx, header_map)

        if best_choice is None:
            msg = "Workbook contains no readable header row or candidate data"
            raise ExcelParseError(msg)

        _, ws, header_row_idx, header_map = best_choice
        return ws, header_row_idx, header_map

    def _read_sample_rows(
        self,
        ws: Worksheet,
        *,
        header_row_idx: int,
        header_map: dict[int, str],
        sample_limit: int,
    ) -> tuple[dict[str, str], ...]:
        """Extract up to sample_limit non-empty preview rows."""
        if sample_limit <= 0:
            return ()

        samples: list[dict[str, str]] = []
        for row_idx in range(header_row_idx + 1, ws.max_row + 1):
            if self._is_row_empty(ws, row_idx, header_map):
                continue

            row_dict: dict[str, str] = {}
            for col_idx, header_name in header_map.items():
                cell = ws.cell(row=row_idx, column=col_idx)
                value = _cell_to_url_or_text(cell)
                if value is not None:
                    row_dict[header_name] = value
            samples.append(row_dict)
            if len(samples) >= sample_limit:
                break

        return tuple(samples)

    @staticmethod
    def _is_row_empty(
        ws: Worksheet,
        row_idx: int,
        header_map: dict[int, str],
    ) -> bool:
        """Return True if all headered cells in row_idx are empty."""
        for col_idx in header_map:
            cell = ws.cell(row=row_idx, column=col_idx)
            if _cell_to_url_or_text(cell) is not None:
                return False
        return True

    @staticmethod
    def _read_optional_text(
        ws: Worksheet,
        row_idx: int,
        col_idx: int | None,
    ) -> str | None:
        """Read an optional cell as stripped text."""
        if col_idx is None:
            return None
        return _cell_to_text(ws.cell(row=row_idx, column=col_idx))
