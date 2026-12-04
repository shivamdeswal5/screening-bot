"""Manual Gemini smoke test using fake resume data only."""

import os

import pytest

from resume_screening.application.ports import LlmScoringRequest
from resume_screening.infrastructure.llm import GeminiClient, GuardedLlmClient


@pytest.mark.skipif(
    not os.environ.get("RUN_GEMINI_SMOKE"),
    reason="Manual Gemini smoke test; set RUN_GEMINI_SMOKE=1 to run",
)
def test_manual_gemini_smoke_with_fake_resume() -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        pytest.skip("GEMINI_API_KEY required for Gemini smoke test")

    gemini = GeminiClient(api_key=api_key)
    guarded = GuardedLlmClient(gemini)
    fake_cv = (
        "Fake Candidate\n"
        "fake.student@example.org\n"
        "Skills: Java, Spring Boot, PostgreSQL, REST APIs, Git, OOP, DSA\n"
        "Projects: Inventory Service using Spring Boot and PostgreSQL\n"
    )
    result = guarded.score_resume(
        LlmScoringRequest(
            job_title="Backend Developer Intern",
            must_have_competencies=(
                "One backend language",
                "Any backend framework",
                "SQL or database basics",
                "REST APIs",
                "Git",
                "OOP and DSA basics",
            ),
            nice_to_have_competencies=("Node.js", "Express", "MongoDB"),
            resume_text=fake_cv,
            candidate_name="Fake Candidate",
            candidate_email="fake.student@example.org",
            page_count=1,
        )
    )

    assert 0 <= result.score.value <= 100
    assert len(result.reasons) >= 1
