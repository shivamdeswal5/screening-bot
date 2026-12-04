"""DOCX resume parser using python-docx."""

from io import BytesIO
from zipfile import BadZipFile

import docx
from docx.opc.exceptions import PackageNotFoundError

from resume_screening.application.ports.resume_parser import ParsedResume
from resume_screening.infrastructure.parsing.url_extractor import (
    analyze_resume_structure,
)


class DocxParser:
    """Extracts paragraph/table text and embedded hyperlinks from DOCX."""

    def parse(self, content_bytes: bytes) -> ParsedResume:
        """Parse a DOCX payload; page_count stays None (unknown layout)."""
        if not content_bytes:
            return ParsedResume(is_readable=False)

        try:
            document = docx.Document(BytesIO(content_bytes))
        except (
            PackageNotFoundError,
            BadZipFile,
            OSError,
            ValueError,
            KeyError,
        ):
            return ParsedResume(is_readable=False)

        chunks: list[str] = []
        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                chunks.append(text)

        for table in document.tables:
            for row in table.rows:
                row_values = [
                    cell.text.strip() for cell in row.cells if cell.text.strip()
                ]
                if row_values:
                    chunks.append(" | ".join(dict.fromkeys(row_values)))

        embedded_urls: list[str] = []
        for rel in document.part.rels.values():
            if rel.reltype.endswith("/hyperlink") and isinstance(
                rel.target_ref, str
            ):
                target = rel.target_ref.strip()
                if target:
                    embedded_urls.append(target)

        full_text = "\n".join(chunks).strip()
        if not full_text:
            return ParsedResume(is_readable=False, page_count=None)

        summary = analyze_resume_structure(full_text, tuple(embedded_urls))
        return ParsedResume(
            is_readable=True,
            extracted_text=full_text,
            page_count=None,
            skills_section_text=summary.skills_section_text,
            experience_projects_text=summary.experience_projects_text,
            extracted_urls=summary.extracted_urls,
            project_urls=summary.project_urls,
            github_url=summary.github_url,
            github_at_top=summary.github_at_top,
            has_projects=summary.has_projects,
            listed_projects_count=summary.listed_projects_count,
        )
