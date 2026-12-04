"""Excel reader port and parsed workbook data structures."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from resume_screening.domain.column_mapping import ColumnField


class ExcelParseError(Exception):
    """Raised when an uploaded workbook cannot be parsed as expected."""


@dataclass(frozen=True)
class ExcelPreviewData:
    """Preview snapshot extracted from an uploaded Excel workbook."""

    sheet_names: tuple[str, ...]
    selected_sheet: str
    header_row_index: int
    headers: tuple[str, ...]
    sample_rows: tuple[dict[str, str], ...]


@dataclass(frozen=True)
class ExcelCandidateRow:
    """Normalized candidate row extracted from a confirmed Excel mapping."""

    excel_row_number: int
    resume_url: str
    name: str | None = None
    email: str | None = None
    phone: str | None = None


@dataclass(frozen=True)
class ExcelReadResult:
    """Candidate rows and exact headers read from a target worksheet."""

    headers: tuple[str, ...]
    candidates: tuple[ExcelCandidateRow, ...]


class ExcelReader(Protocol):
    """Port for reading candidate sheets and hyperlinks from Excel files."""

    def preview(
        self,
        workbook_bytes: bytes,
        *,
        sheet_name: str | None = None,
        sample_limit: int = 5,
    ) -> ExcelPreviewData:
        """Inspect sheets, detect header row, and return sample rows."""
        ...

    def read_candidates(
        self,
        workbook_bytes: bytes,
        *,
        sheet_name: str,
        header_row_index: int,
        mapping: Mapping[ColumnField, str],
    ) -> ExcelReadResult:
        """Extract mapped candidate rows including hyperlink URL targets."""
        ...
