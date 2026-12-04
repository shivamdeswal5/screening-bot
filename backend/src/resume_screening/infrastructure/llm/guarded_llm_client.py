"""Decorator enforcing PII stripping, quote verification, and LLM caching."""

import hashlib
import json

import structlog

from resume_screening.application.ports.llm_client import (
    LlmClient,
    LlmScoringError,
    LlmScoringRequest,
    LlmScoringResult,
    QuotedReason,
)
from resume_screening.application.ports.ttl_cache import TtlCache
from resume_screening.domain.entities.screening_result import Score
from resume_screening.infrastructure.llm.pii_stripper import strip_pii
from resume_screening.infrastructure.llm.quote_verifier import (
    filter_verified_reasons,
)

logger = structlog.get_logger(__name__)


def _compute_skills_hash(request: LlmScoringRequest) -> str:
    """Hash job title and skill lists for LLM score cache keys."""
    payload = json.dumps(
        {
            "job_title": request.job_title,
            "must_have": list(request.must_have_competencies),
            "nice_to_have": list(request.nice_to_have_competencies),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class GuardedLlmClient:
    """Wraps any LlmClient with PII stripping, quote checks, and caching."""

    def __init__(
        self,
        inner: LlmClient,
        *,
        cache: TtlCache | None = None,
        cache_ttl_seconds: int = 86400,
    ) -> None:
        """Initialize guardrail decorator around a concrete LlmClient."""
        self._inner = inner
        self._cache = cache
        self._cache_ttl_seconds = cache_ttl_seconds

    @property
    def model_name(self) -> str:
        """Return wrapped model identifier."""
        return self._inner.model_name

    @property
    def prompt_version(self) -> str:
        """Return wrapped prompt version identifier."""
        return self._inner.prompt_version

    def score_resume(self, request: LlmScoringRequest) -> LlmScoringResult:
        """Strip PII, check cache, invoke LLM, and verify CV quotes."""
        sanitized_text = strip_pii(
            request.resume_text,
            candidate_name=request.candidate_name,
            candidate_email=request.candidate_email,
            candidate_phone=request.candidate_phone,
        )
        content_hash = (
            request.content_hash
            or hashlib.sha256(sanitized_text.encode("utf-8")).hexdigest()
        )
        skills_hash = _compute_skills_hash(request)
        cache_key = (
            f"llm:score:{self.model_name}:{self.prompt_version}:"
            f"{content_hash}:{skills_hash}"
        )

        if self._cache is not None:
            cached = self._read_cache(cache_key)
            if cached is not None:
                logger.info(
                    "llm_score_cache_hit",
                    model_name=self.model_name,
                    prompt_version=self.prompt_version,
                )
                return cached

        sanitized_request = LlmScoringRequest(
            job_title=request.job_title,
            must_have_competencies=request.must_have_competencies,
            nice_to_have_competencies=request.nice_to_have_competencies,
            resume_text=sanitized_text,
            candidate_name=None,
            candidate_email=None,
            candidate_phone=None,
            content_hash=content_hash,
            page_count=request.page_count,
            github_non_fork_repos=request.github_non_fork_repos,
            github_recent_activity=request.github_recent_activity,
            rule_notes=request.rule_notes,
        )
        raw_result = self._inner.score_resume(sanitized_request)

        verified_reasons = filter_verified_reasons(
            raw_result.reasons,
            sanitized_text,
        )
        if raw_result.reasons and not verified_reasons:
            msg = "LLM output failed quote verification against resume text"
            raise LlmScoringError(msg)

        guarded_result = LlmScoringResult(
            score=raw_result.score,
            reasons=verified_reasons,
            missing_nice_to_have=raw_result.missing_nice_to_have,
            tie_breaker_notes=raw_result.tie_breaker_notes,
            model_name=raw_result.model_name or self.model_name,
            prompt_version=raw_result.prompt_version or self.prompt_version,
        )
        self._write_cache(cache_key, guarded_result)
        return guarded_result

    def _read_cache(self, cache_key: str) -> LlmScoringResult | None:
        """Deserialize a cached LlmScoringResult if valid."""
        if self._cache is None:
            return None
        raw = self._cache.get(cache_key)
        if raw is None:
            return None
        try:
            data = json.loads(raw)
            score = Score(int(data["score"]))
            reasons = tuple(
                QuotedReason(claim=str(r["claim"]), quote=str(r["quote"]))
                for r in data.get("reasons", [])
            )
            return LlmScoringResult(
                score=score,
                reasons=reasons,
                missing_nice_to_have=tuple(
                    str(x) for x in data.get("missing_nice_to_have", [])
                ),
                tie_breaker_notes=tuple(
                    str(x) for x in data.get("tie_breaker_notes", [])
                ),
                model_name=str(data.get("model_name", self.model_name)),
                prompt_version=str(
                    data.get("prompt_version", self.prompt_version)
                ),
            )
        except (ValueError, KeyError, TypeError):
            return None

    def _write_cache(self, cache_key: str, result: LlmScoringResult) -> None:
        """Persist verified LLM scoring result in TTL cache."""
        if self._cache is None:
            return
        payload = json.dumps(
            {
                "score": result.score.value,
                "reasons": [
                    {"claim": r.claim, "quote": r.quote} for r in result.reasons
                ],
                "missing_nice_to_have": list(result.missing_nice_to_have),
                "tie_breaker_notes": list(result.tie_breaker_notes),
                "model_name": result.model_name,
                "prompt_version": result.prompt_version,
            }
        )
        self._cache.set(
            cache_key,
            payload,
            ttl_seconds=self._cache_ttl_seconds,
        )
