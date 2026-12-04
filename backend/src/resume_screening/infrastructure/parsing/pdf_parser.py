"""PDF resume parser using pdfplumber."""

from io import BytesIO

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdfparser import PDFSyntaxError
from pdfplumber.utils.exceptions import PdfminerException

from resume_screening.application.ports.resume_parser import ParsedResume
from resume_screening.infrastructure.parsing.url_extractor import (
    analyze_resume_structure,
)


class PdfParser:
    """Extracts text, exact page count, and link annotations from PDFs."""

    def parse(self, content_bytes: bytes) -> ParsedResume:
        """Parse a PDF payload; return is_readable=False for scanned/bad PDF."""
        if not content_bytes:
            return ParsedResume(is_readable=False)

        page_texts: list[str] = []
        embedded_urls: list[str] = []

        try:
            with pdfplumber.open(BytesIO(content_bytes)) as pdf:
                page_count = len(pdf.pages)
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    if text.strip():
                        page_texts.append(text)
                    annots = page.annots or []
                    for annot in annots:
                        uri = annot.get("uri")
                        if isinstance(uri, str) and uri.strip():
                            embedded_urls.append(uri.strip())
        except (
            PdfminerException,
            PDFSyntaxError,
            PDFPasswordIncorrect,
            OSError,
            ValueError,
            TypeError,
        ):
            return ParsedResume(is_readable=False)

        full_text = "\n".join(page_texts).strip()
        if not full_text:
            return ParsedResume(is_readable=False, page_count=page_count)

        summary = analyze_resume_structure(full_text, tuple(embedded_urls))
        return ParsedResume(
            is_readable=True,
            extracted_text=full_text,
            page_count=page_count,
            skills_section_text=summary.skills_section_text,
            experience_projects_text=summary.experience_projects_text,
            extracted_urls=summary.extracted_urls,
            project_urls=summary.project_urls,
            github_url=summary.github_url,
            github_at_top=summary.github_at_top,
            has_projects=summary.has_projects,
            listed_projects_count=summary.listed_projects_count,
        )
