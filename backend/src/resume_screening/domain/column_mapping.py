"""Excel column header synonym matching and layout signature generation."""

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from enum import StrEnum

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_FUZZY_MATCH_THRESHOLD = 0.85


class ColumnField(StrEnum):
    """Canonical candidate fields mapped from uploaded Excel headers."""

    NAME = "name"
    EMAIL = "email"
    PHONE = "phone"
    RESUME_URL = "resume_url"


REQUIRED_COLUMNS: tuple[ColumnField, ...] = (ColumnField.RESUME_URL,)

COLUMN_SYNONYMS: dict[ColumnField, tuple[str, ...]] = {
    ColumnField.NAME: (
        "name",
        "candidate name",
        "full name",
        "student name",
        "applicant name",
    ),
    ColumnField.EMAIL: (
        "email",
        "email id",
        "email address",
        "e mail",
        "mail",
        "mail id",
    ),
    ColumnField.PHONE: (
        "phone",
        "phone number",
        "phone no",
        "mobile",
        "mobile number",
        "mobile no",
        "contact",
        "contact number",
        "contact no",
        "whatsapp number",
    ),
    ColumnField.RESUME_URL: (
        "resume",
        "resume link",
        "resume url",
        "cv",
        "cv link",
        "cv url",
        "drive link",
        "google drive link",
        "resume drive link",
    ),
}


@dataclass(frozen=True)
class ColumnMappingResult:
    """Auto-detected mapping between Excel headers and canonical fields."""

    mappings: dict[ColumnField, str] = field(default_factory=dict)
    unmapped_headers: tuple[str, ...] = field(default_factory=tuple)
    missing_required: tuple[ColumnField, ...] = field(default_factory=tuple)
    layout_signature: str = ""


def normalize_header(header: str) -> str:
    """Normalize an Excel header into lowercase space-separated tokens."""
    cleaned = _NON_ALNUM_RE.sub(" ", header.strip().lower())
    return " ".join(cleaned.split())


def compute_layout_signature(headers: Sequence[str]) -> str:
    """Build a stable SHA-256 signature for an Excel column layout."""
    normalized = [normalize_header(header) for header in headers]
    joined = "|".join(normalized)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def detect_column_mapping(headers: Sequence[str]) -> ColumnMappingResult:
    """Auto-detect canonical candidate columns from raw Excel headers.

    Runs exact synonym matching first, then high-threshold fuzzy matching for
    any remaining canonical fields. Each header is assigned at most once.
    """
    normalized_pairs = [
        (header, normalize_header(header)) for header in headers
    ]
    mappings: dict[ColumnField, str] = {}
    used_headers: set[str] = set()

    for field_name, synonyms in COLUMN_SYNONYMS.items():
        for raw_header, norm_header in normalized_pairs:
            if raw_header in used_headers:
                continue
            if norm_header in synonyms:
                mappings[field_name] = raw_header
                used_headers.add(raw_header)
                break

    for field_name, synonyms in COLUMN_SYNONYMS.items():
        if field_name in mappings:
            continue
        best_header: str | None = None
        best_score = 0.0
        for raw_header, norm_header in normalized_pairs:
            if raw_header in used_headers or not norm_header:
                continue
            for synonym in synonyms:
                ratio = SequenceMatcher(None, norm_header, synonym).ratio()
                if ratio >= _FUZZY_MATCH_THRESHOLD and ratio > best_score:
                    best_score = ratio
                    best_header = raw_header
        if best_header is not None:
            mappings[field_name] = best_header
            used_headers.add(best_header)

    unmapped = tuple(
        raw_header for raw_header in headers if raw_header not in used_headers
    )
    missing_required = tuple(
        required for required in REQUIRED_COLUMNS if required not in mappings
    )

    return ColumnMappingResult(
        mappings=mappings,
        unmapped_headers=unmapped,
        missing_required=missing_required,
        layout_signature=compute_layout_signature(headers),
    )
