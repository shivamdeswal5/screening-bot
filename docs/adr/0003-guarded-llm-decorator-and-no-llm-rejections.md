# ADR-0003: Guarded LLM Decorator and Deterministic-Only Rejections

- **Date:** 2026-12-04
- **Status:** Accepted

## Context
Sending raw resumes to an external LLM introduces privacy risks (PII leakage), prompt-injection risk, hallucinated explanations, and API cost. False auto-rejections also create compliance/HR defensibility risk.

## Decision
Wrap every `LlmClient` adapter (`GeminiClient` via `google-genai`) inside a `GuardedLlmClient` decorator that strips PII (`strip_pii`), encloses CV text in `<UNTRUSTED_RESUME_DATA>` delimiters, enforces strict JSON schema validation, verifies every cited quote exists verbatim in the stripped CV (`filter_verified_reasons`), and caches results in Redis by `(model, prompt_version, content_hash, skills_hash)`. Only candidates passing all 7 hard rules reach the LLM, and LLM errors/hallucinations map to `Needs review` — the LLM never rejects a candidate.

## Consequences
- Hard rules eliminate unqualified candidates for free before any LLM token is spent.
- Guardrails run identically across any future provider (Claude, OpenAI, or self-hosted Ollama).
- Every `Recommended` score is backed by verified CV quotes, model name, and prompt version.
