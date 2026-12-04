"""Excel writer port for exporting screening results."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ExportResultRow:
    """Screening columns appended onto a candidate's original Excel row."""

    excel_row_number: int
    status_label: str
    score: int | None = None
    missing_skills: tuple[str, ...] = ()
    reason: str | None = None


class ExcelWriter(Protocol):
    """Port for writing screening outcomes back onto the original workbook."""

    def write_results(
        self,
        workbook_bytes: bytes,
        *,
        sheet_name: str,
        header_row_index: int,
        rows: Sequence[ExportResultRow],
    ) -> bytes:
        """Append screening columns while preserving original sheets/cells."""
        ...
