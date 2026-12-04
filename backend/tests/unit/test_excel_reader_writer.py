"""Tests for Excel reader/writer adapters across 5 distinct workbook layouts."""

from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from resume_screening.application.ports.excel_reader import ExcelParseError
from resume_screening.application.ports.excel_writer import ExportResultRow
from resume_screening.domain.column_mapping import (
    ColumnField,
    detect_column_mapping,
)
from resume_screening.infrastructure.excel import (
    OpenpyxlExcelReader,
    OpenpyxlExcelWriter,
    sanitize_excel_cell,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "excel"


def _load_fixture_bytes(filename: str) -> bytes:
    return (FIXTURES_DIR / filename).read_bytes()


def test_layout_1_google_forms_standard_sheet() -> None:
    reader = OpenpyxlExcelReader()
    data = _load_fixture_bytes("layout_1_google_forms.xlsx")

    preview = reader.preview(data)
    detected = detect_column_mapping(preview.headers)
    read_result = reader.read_candidates(
        data,
        sheet_name=preview.selected_sheet,
        header_row_index=preview.header_row_index,
        mapping=detected.mappings,
    )

    assert preview.selected_sheet == "Form Responses 1"
    assert preview.header_row_index == 1
    assert detected.missing_required == ()
    assert len(read_result.candidates) == 3
    assert read_result.candidates[0].name == "Aarav Sharma"
    assert read_result.candidates[0].phone == "9876543210"
    assert (
        read_result.candidates[0].resume_url
        == "https://drive.google.com/file/d/fake_101/view"
    )


def test_layout_2_banner_rows_and_hyperlink_targets() -> None:
    reader = OpenpyxlExcelReader()
    data = _load_fixture_bytes("layout_2_banner_and_hyperlinks.xlsx")

    preview = reader.preview(data)
    detected = detect_column_mapping(preview.headers)
    read_result = reader.read_candidates(
        data,
        sheet_name=preview.selected_sheet,
        header_row_index=preview.header_row_index,
        mapping=detected.mappings,
    )

    assert preview.header_row_index == 4
    assert detected.missing_required == ()
    assert len(read_result.candidates) == 2
    assert read_result.candidates[0].excel_row_number == 5
    assert read_result.candidates[1].excel_row_number == 7
    assert (
        read_result.candidates[0].resume_url
        == "https://drive.google.com/file/d/fake_201/view"
    )
    assert (
        read_result.candidates[1].resume_url
        == "https://docs.google.com/document/d/fake_202/edit"
    )


def test_layout_3_multi_sheet_and_hyperlink_formulas() -> None:
    reader = OpenpyxlExcelReader()
    data = _load_fixture_bytes("layout_3_multi_sheet_and_formulas.xlsx")

    preview = reader.preview(data)
    detected = detect_column_mapping(preview.headers)
    read_result = reader.read_candidates(
        data,
        sheet_name=preview.selected_sheet,
        header_row_index=preview.header_row_index,
        mapping=detected.mappings,
    )

    assert "Instructions" in preview.sheet_names
    assert preview.selected_sheet == "Shortlist Candidates"
    assert preview.header_row_index == 2
    assert detected.missing_required == ()
    assert len(read_result.candidates) == 2
    assert (
        read_result.candidates[0].resume_url
        == "https://drive.google.com/file/d/fake_301/view"
    )
    assert read_result.candidates[1].email == "neha.verma@example.org"


def test_layout_4_nonstandard_headers_and_manual_mapping() -> None:
    reader = OpenpyxlExcelReader()
    data = _load_fixture_bytes("layout_4_nonstandard_headers.xlsx")

    preview = reader.preview(data)
    detected = detect_column_mapping(preview.headers)
    assert detected.missing_required == (ColumnField.RESUME_URL,)

    confirmed_mapping = {
        ColumnField.NAME: "Candidate Profile",
        ColumnField.EMAIL: "Reach Out",
        ColumnField.RESUME_URL: "Portfolio PDF",
    }
    read_result = reader.read_candidates(
        data,
        sheet_name=preview.selected_sheet,
        header_row_index=preview.header_row_index,
        mapping=confirmed_mapping,
    )

    assert len(read_result.candidates) == 2
    assert read_result.candidates[0].name == "=SUM(A1:A2)"
    assert (
        read_result.candidates[1].resume_url
        == "https://drive.google.com/file/d/fake_402/view"
    )


def test_layout_5_sparse_rows_missing_url_and_numeric_phone() -> None:
    reader = OpenpyxlExcelReader()
    data = _load_fixture_bytes("layout_5_sparse_missing_links.xlsx")

    preview = reader.preview(data)
    detected = detect_column_mapping(preview.headers)
    read_result = reader.read_candidates(
        data,
        sheet_name=preview.selected_sheet,
        header_row_index=preview.header_row_index,
        mapping=detected.mappings,
    )

    assert len(read_result.candidates) == 3
    assert read_result.candidates[0].phone == "9811122233"
    assert read_result.candidates[1].resume_url == ""
    assert read_result.candidates[2].email is None


def test_excel_writer_preserves_originals_and_escapes_formulas() -> None:
    writer = OpenpyxlExcelWriter()
    source_bytes = _load_fixture_bytes("layout_2_banner_and_hyperlinks.xlsx")

    exported = writer.write_results(
        source_bytes,
        sheet_name="Candidates",
        header_row_index=4,
        rows=(
            ExportResultRow(
                excel_row_number=5,
                status_label="Recommended",
                score=88,
                missing_skills=(),
                reason="Strong backend projects",
            ),
            ExportResultRow(
                excel_row_number=7,
                status_label="Rejected",
                score=None,
                missing_skills=("Git", "REST APIs"),
                reason='=HYPERLINK("http://evil.example", "Click")',
            ),
        ),
    )

    wb = openpyxl.load_workbook(BytesIO(exported))
    try:
        ws = wb["Candidates"]
        assert ws.cell(row=1, column=1).value == "Campus Drive 2026"
        assert ws.cell(row=4, column=1).value == "Applicant Name"
        assert ws.cell(row=4, column=5).value == "Status"
        assert ws.cell(row=4, column=6).value == "Score"
        assert ws.cell(row=4, column=7).value == "Missing skills"
        assert ws.cell(row=4, column=8).value == "Reason"

        assert ws.cell(row=5, column=5).value == "Recommended"
        assert ws.cell(row=5, column=6).value == 88
        assert ws.cell(row=5, column=7).value is None
        assert ws.cell(row=5, column=8).value == "Strong backend projects"

        assert ws.cell(row=7, column=5).value == "Rejected"
        assert ws.cell(row=7, column=6).value is None
        assert ws.cell(row=7, column=7).value == "Git, REST APIs"
        reason_cell = str(ws.cell(row=7, column=8).value)
        assert reason_cell.startswith("'=")
    finally:
        wb.close()


def test_sanitize_excel_cell_prefixes_formula_triggers() -> None:
    assert sanitize_excel_cell("=1+1") == "'=1+1"
    assert sanitize_excel_cell("+cmd") == "'+cmd"
    assert sanitize_excel_cell("-10") == "'-10"
    assert sanitize_excel_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_excel_cell("  =malicious") == "'  =malicious"
    assert sanitize_excel_cell("Normal reason") == "Normal reason"
    assert sanitize_excel_cell(None) == ""


def test_excel_reader_raises_explicit_error_on_bad_bytes() -> None:
    reader = OpenpyxlExcelReader()
    with pytest.raises(ExcelParseError):
        reader.preview(b"not an xlsx file")
    with pytest.raises(ExcelParseError):
        reader.preview(b"")
