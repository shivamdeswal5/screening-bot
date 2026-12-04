"""Unit tests for PDF, DOCX, and URL structure resume parsers."""

from io import BytesIO

import docx
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from resume_screening.infrastructure.parsing import (
    CompositeResumeParser,
    DocxParser,
    PdfParser,
    analyze_resume_structure,
)


def _build_minimal_pdf(
    pages_lines: list[list[str]],
    *,
    link_uri: str | None = None,
) -> bytes:
    """Build a valid multi-page PDF 1.4 payload with optional URI annotation."""
    objects: list[bytes] = []

    def _add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = _add_obj(b"<< /Type /Catalog /Pages 2 0 R >>")
    pages_placeholder_idx = _add_obj(b"") - 1
    font_id = _add_obj(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    )

    page_ids: list[int] = []
    for page_idx, lines in enumerate(pages_lines):
        stream_ops = ["BT", "/F1 11 Tf", "50 760 Td"]
        for line_idx, line in enumerate(lines):
            escaped = (
                line.replace("\\", "\\\\")
                .replace("(", "\\(")
                .replace(")", "\\)")
            )
            if line_idx > 0:
                stream_ops.append("0 -16 Td")
            stream_ops.append(f"({escaped}) Tj")
        stream_ops.append("ET")
        stream_bytes = "\n".join(stream_ops).encode("latin-1")
        content_id = _add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream"
        )

        annots_entry = ""
        if page_idx == 0 and link_uri is not None:
            annot_id = _add_obj(
                (
                    f"<< /Type /Annot /Subtype /Link /Rect [50 700 300 720] "
                    f"/Border [0 0 0] /A << /S /URI /URI ({link_uri}) >> >>"
                ).encode("latin-1")
            )
            annots_entry = f" /Annots [{annot_id} 0 R]"

        page_id = _add_obj(
            (
                f"<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                f"/Contents {content_id} 0 R{annots_entry} >>"
            ).encode("latin-1")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_placeholder_idx] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode(
            "latin-1"
        )
    )
    assert catalog_id == 1

    buf = BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{idx} 0 obj\n".encode("latin-1"))
        buf.write(obj)
        buf.write(b"\nendobj\n")

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buf.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("latin-1")
    )
    return buf.getvalue()


def _build_docx_bytes(
    paragraphs: list[str],
    *,
    hyperlink_url: str | None = None,
) -> bytes:
    """Create an in-memory DOCX document with optional embedded hyperlink."""
    document = docx.Document()
    for text in paragraphs:
        document.add_paragraph(text)

    if hyperlink_url is not None:
        p = document.add_paragraph("Portfolio: ")
        rel_id = p.part.relate_to(
            hyperlink_url,
            RELATIONSHIP_TYPE.HYPERLINK,
            is_external=True,
        )
        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), rel_id)
        run = OxmlElement("w:r")
        text_el = OxmlElement("w:t")
        text_el.text = "Live Demo"
        run.append(text_el)
        hyperlink.append(run)
        p._p.append(hyperlink)

    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_pdf_parser_extracts_text_pages_and_annotation_urls() -> None:
    pdf_bytes = _build_minimal_pdf(
        [
            [
                "Fake Candidate",
                "github.com/fakecandidate",
                "Skills",
                "Python, FastAPI, PostgreSQL, REST APIs, Git, OOP, DSA",
                "Projects",
                "Task Tracker - https://github.com/fakecandidate/tasks",
            ]
        ],
        link_uri="https://task-tracker-demo.example.com",
    )

    parsed = PdfParser().parse(pdf_bytes)

    assert parsed.is_readable is True
    assert parsed.page_count == 1
    assert parsed.github_url == "https://github.com/fakecandidate"
    assert parsed.github_at_top is True
    assert parsed.has_projects is True
    assert "https://task-tracker-demo.example.com" in parsed.project_urls
    assert "https://github.com/fakecandidate/tasks" in parsed.project_urls


def test_pdf_parser_flags_scanned_empty_or_corrupt_as_unreadable() -> None:
    blank_pdf = _build_minimal_pdf([[""], [""]])
    parsed_blank = PdfParser().parse(blank_pdf)
    assert parsed_blank.is_readable is False
    assert parsed_blank.page_count == 2

    parsed_corrupt = PdfParser().parse(b"%PDF-corrupt-bytes")
    assert parsed_corrupt.is_readable is False


def test_docx_parser_extracts_text_and_hyperlinks_with_unknown_pages() -> None:
    docx_bytes = _build_docx_bytes(
        [
            "Fake Candidate",
            "https://github.com/fakecandidate",
            "Skills",
            "Java, Spring Boot, SQL, Git",
        ],
        hyperlink_url="https://github.com/fakecandidate/orders",
    )

    parsed = DocxParser().parse(docx_bytes)

    assert parsed.is_readable is True
    assert parsed.page_count is None
    assert parsed.github_url == "https://github.com/fakecandidate"
    assert parsed.github_at_top is True
    assert "https://github.com/fakecandidate/orders" in parsed.project_urls


def test_composite_parser_dispatches_by_magic_bytes_and_handles_garbage() -> (
    None
):
    pdf_bytes = _build_minimal_pdf([["Skills", "Python, SQL, Git"]])
    docx_bytes = _build_docx_bytes(["Skills", "Python, SQL, Git"])
    parser = CompositeResumeParser()

    assert parser.parse(pdf_bytes).page_count == 1
    assert parser.parse(docx_bytes).page_count is None
    assert parser.parse(b"not a valid document").is_readable is False


def test_url_extractor_detects_bottom_github_and_numbered_projects() -> None:
    text = (
        "Fake Candidate\n"
        "Skills\n"
        "Python, SQL\n"
        "Projects\n"
        "1. Chat App - https://github.com/fake/chat\n"
        "2. Notes App (no link)\n"
        "Links\n"
        "https://github.com/fakeuser\n"
    )
    summary = analyze_resume_structure(text)

    assert summary.github_url == "https://github.com/fakeuser"
    assert summary.github_at_top is False
    assert summary.has_projects is True
    assert summary.listed_projects_count == 2
    assert summary.project_urls == ("https://github.com/fake/chat",)
