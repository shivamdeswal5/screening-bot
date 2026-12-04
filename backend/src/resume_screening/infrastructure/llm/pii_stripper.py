"""PII redaction utilities run before resume text is sent to any LLM."""

import re

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-().]{8,}\d)")
_LINKEDIN_RE = re.compile(
    r"https?://(?:www\.)?linkedin\.com/in/[^\s<>()\"']+",
    re.IGNORECASE,
)
_COLLEGE_LINE_RE = re.compile(
    r"(?im)^.*\b(?:university|college|institute\s+of\s+technology|"
    r"institute\s+of\s+engineering|polytechnic|iit|nit|iiit|bits)\b.*$"
)


def _redact_phone_match(match: re.Match[str]) -> str:
    """Replace 10-to-15 digit phone-like sequences while keeping years/dates."""
    digits = re.sub(r"\D", "", match.group(0))
    if 10 <= len(digits) <= 15:
        return "[REDACTED_PHONE]"
    return match.group(0)


def strip_pii(
    text: str,
    *,
    candidate_name: str | None = None,
    candidate_email: str | None = None,
    candidate_phone: str | None = None,
) -> str:
    """Strip candidate name, contact details, LinkedIn, and college names."""
    sanitized = text

    if candidate_email and candidate_email.strip():
        sanitized = re.sub(
            re.escape(candidate_email.strip()),
            "[REDACTED_EMAIL]",
            sanitized,
            flags=re.IGNORECASE,
        )

    if candidate_phone and candidate_phone.strip():
        sanitized = sanitized.replace(
            candidate_phone.strip(),
            "[REDACTED_PHONE]",
        )

    sanitized = _EMAIL_RE.sub("[REDACTED_EMAIL]", sanitized)
    sanitized = _PHONE_RE.sub(_redact_phone_match, sanitized)
    sanitized = _LINKEDIN_RE.sub("[REDACTED_PROFILE]", sanitized)
    sanitized = _COLLEGE_LINE_RE.sub("[REDACTED_INSTITUTION]", sanitized)

    if candidate_name and candidate_name.strip():
        full_name = candidate_name.strip()
        sanitized = re.sub(
            rf"(?<![a-zA-Z0-9]){re.escape(full_name)}(?![a-zA-Z0-9])",
            "[CANDIDATE]",
            sanitized,
            flags=re.IGNORECASE,
        )
        for token in full_name.split():
            if len(token) >= 3:
                sanitized = re.sub(
                    rf"(?<![a-zA-Z0-9]){re.escape(token)}(?![a-zA-Z0-9])",
                    "[CANDIDATE]",
                    sanitized,
                    flags=re.IGNORECASE,
                )

    return sanitized
