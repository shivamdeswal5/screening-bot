"""Composite ResumeParser dispatching between PDF and DOCX payloads."""

from resume_screening.application.ports.resume_parser import ParsedResume
from resume_screening.infrastructure.parsing.docx_parser import DocxParser
from resume_screening.infrastructure.parsing.pdf_parser import PdfParser

_PDF_MIME = "application/pdf"
_DOCX_MIME = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


class CompositeResumeParser:
    """Dispatches resume parsing by MIME type or file magic bytes."""

    def __init__(
        self,
        pdf_parser: PdfParser | None = None,
        docx_parser: DocxParser | None = None,
    ) -> None:
        """Initialize with PDF and DOCX parser instances."""
        self._pdf_parser = pdf_parser or PdfParser()
        self._docx_parser = docx_parser or DocxParser()

    def parse(
        self,
        content_bytes: bytes,
        *,
        content_type: str | None = None,
    ) -> ParsedResume:
        """Parse raw bytes into a ParsedResume, or mark unreadable."""
        if not content_bytes:
            return ParsedResume(is_readable=False)

        normalized_type = (content_type or "").split(";")[0].strip().lower()
        if normalized_type == _PDF_MIME or content_bytes.startswith(b"%PDF-"):
            return self._pdf_parser.parse(content_bytes)
        if normalized_type == _DOCX_MIME or content_bytes.startswith(
            b"PK\x03\x04"
        ):
            return self._docx_parser.parse(content_bytes)

        return ParsedResume(is_readable=False)
