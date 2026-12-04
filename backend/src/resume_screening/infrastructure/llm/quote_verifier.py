"""Quote verification ensuring LLM reasons cite real CV snippets."""

from collections.abc import Sequence

from resume_screening.application.ports.llm_client import QuotedReason

_MIN_QUOTE_LENGTH = 3


def _normalize_whitespace(text: str) -> str:
    """Lowercase and collapse whitespace for resilient quote matching."""
    return " ".join(text.lower().split())


def verify_quote(quote: str, source_text: str) -> bool:
    """Return True if quote appears verbatim in normalized source_text."""
    norm_quote = _normalize_whitespace(quote)
    if len(norm_quote) < _MIN_QUOTE_LENGTH:
        return False
    norm_source = _normalize_whitespace(source_text)
    return norm_quote in norm_source


def filter_verified_reasons(
    reasons: Sequence[QuotedReason],
    source_text: str,
) -> tuple[QuotedReason, ...]:
    """Keep only LLM reasons backed by a verified verbatim CV quote."""
    return tuple(
        reason
        for reason in reasons
        if reason.claim.strip() and verify_quote(reason.quote, source_text)
    )
