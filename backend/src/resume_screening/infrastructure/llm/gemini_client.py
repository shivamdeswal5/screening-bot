"""Google Gemini adapter implementing LlmClient via the google-genai SDK."""

from typing import Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, Field, ValidationError
from tenacity import (
    Retrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)
from tenacity.wait import wait_base

from resume_screening.application.ports.llm_client import (
    LlmScoringError,
    LlmScoringRequest,
    LlmScoringResult,
    QuotedReason,
)
from resume_screening.domain.entities.screening_result import Score
from resume_screening.infrastructure.llm.prompt_builder import (
    SYSTEM_INSTRUCTION,
    build_scoring_prompt,
)

_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


class GeminiConfigurationError(LlmScoringError):
    """Raised when Gemini scoring is invoked without GEMINI_API_KEY."""


class _GeminiQuotedReason(BaseModel):
    claim: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class _GeminiScorePayload(BaseModel):
    score: int = Field(ge=0, le=100)
    reasons: list[_GeminiQuotedReason] = Field(min_length=1, max_length=6)
    missing_nice_to_have: list[str] = Field(default_factory=list)
    tie_breaker_notes: list[str] = Field(default_factory=list)


class _GenaiModels(Protocol):
    def generate_content(
        self,
        *,
        model: str,
        contents: str,
        config: genai_types.GenerateContentConfig,
    ) -> object: ...


class _GenaiClientLike(Protocol):
    @property
    def models(self) -> _GenaiModels: ...


def _is_retryable_error(exc: BaseException) -> bool:
    """Retry transient Gemini 429/5xx API errors and network timeouts."""
    if isinstance(exc, (TimeoutError, OSError)):
        return True
    if isinstance(exc, genai_errors.APIError):
        return exc.code in _RETRYABLE_STATUS_CODES
    return False


class GeminiClient:
    """Calls Gemini through google-genai with strict JSON schema output."""

    def __init__(
        self,
        *,
        api_key: str | None,
        model_name: str = "gemini-2.5-flash",
        prompt_version: str = "v1",
        timeout_seconds: float = 30.0,
        max_attempts: int = 3,
        retry_wait: wait_base | None = None,
        client: _GenaiClientLike | None = None,
    ) -> None:
        """Initialize Gemini client configuration and optional test stub."""
        self._api_key = (api_key or "").strip()
        self._model_name = model_name
        self._prompt_version = prompt_version
        self._timeout_seconds = timeout_seconds
        self._max_attempts = max_attempts
        self._retry_wait = (
            retry_wait
            if retry_wait is not None
            else wait_exponential(multiplier=0.5, min=0.5, max=4.0)
        )
        self._client = client

    @property
    def model_name(self) -> str:
        """Return Gemini model identifier."""
        return self._model_name

    @property
    def prompt_version(self) -> str:
        """Return prompt template version identifier."""
        return self._prompt_version

    def score_resume(self, request: LlmScoringRequest) -> LlmScoringResult:
        """Score a sanitized resume via Gemini and parse strict JSON."""
        client = self._get_client()
        prompt = build_scoring_prompt(request)
        timeout_ms = max(int(self._timeout_seconds * 1000), 1000)
        config = genai_types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=_GeminiScorePayload,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )

        retrying = Retrying(
            stop=stop_after_attempt(self._max_attempts),
            wait=self._retry_wait,
            retry=retry_if_exception(_is_retryable_error),
            reraise=True,
        )
        try:
            response = retrying(
                client.models.generate_content,
                model=self._model_name,
                contents=prompt,
                config=config,
            )
        except (
            genai_errors.APIError,
            TimeoutError,
            OSError,
            ValueError,
        ) as exc:
            msg = f"Gemini request failed: {type(exc).__name__}"
            raise LlmScoringError(msg) from exc

        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            msg = "Gemini returned an empty response"
            raise LlmScoringError(msg)

        try:
            payload = _GeminiScorePayload.model_validate_json(raw_text)
        except ValidationError as exc:
            msg = "Gemini response did not match scoring schema"
            raise LlmScoringError(msg) from exc

        return LlmScoringResult(
            score=Score(payload.score),
            reasons=tuple(
                QuotedReason(claim=r.claim.strip(), quote=r.quote.strip())
                for r in payload.reasons
            ),
            missing_nice_to_have=tuple(
                item.strip()
                for item in payload.missing_nice_to_have
                if item.strip()
            ),
            tie_breaker_notes=tuple(
                item.strip()
                for item in payload.tie_breaker_notes
                if item.strip()
            ),
            model_name=self._model_name,
            prompt_version=self._prompt_version,
        )

    def _get_client(self) -> _GenaiClientLike:
        """Return injected client or build a google-genai client lazily."""
        if self._client is not None:
            return self._client
        if not self._api_key:
            msg = "GEMINI_API_KEY is not configured"
            raise GeminiConfigurationError(msg)
        self._client = genai.Client(api_key=self._api_key)
        return self._client
