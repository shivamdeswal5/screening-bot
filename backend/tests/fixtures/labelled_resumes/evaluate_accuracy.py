"""Accuracy report runner against the 36 HR-labelled fake resume cases."""

import json
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from resume_screening.domain.entities import (
    GithubCheckStatus,
    GithubEvidence,
    JobTemplate,
    LinkAccessStatus,
    LinkCheckResult,
    ResumeEvidence,
    ScreeningStatus,
)
from resume_screening.domain.rules import RuleEngine

DATASET_PATH = Path(__file__).resolve().parent / "dataset.json"


@dataclass(frozen=True)
class EvaluationMismatch:
    """Single mismatch between expected HR label and rule engine decision."""

    case_id: str
    expected_status: str
    actual_status: str
    expected_rule: str | None
    actual_rule: str | None


@dataclass(frozen=True)
class AccuracyReport:
    """Aggregated evaluation summary over the labelled fixture dataset."""

    total: int
    passed: int
    accuracy: float
    mismatches: tuple[EvaluationMismatch, ...]


def evaluate_dataset(dataset_path: Path = DATASET_PATH) -> AccuracyReport:
    """Evaluate RuleEngine against all labelled cases and compute accuracy."""
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    job_raw = raw["job"]
    job = JobTemplate(
        id=uuid4(),
        tenant_id="zemonk",
        title=job_raw["title"],
        must_have_competencies=tuple(job_raw["must_have_competencies"]),
        nice_to_have_competencies=tuple(job_raw["nice_to_have_competencies"]),
    )
    engine = RuleEngine()
    mismatches: list[EvaluationMismatch] = []

    cases = raw["cases"]
    for case in cases:
        ev = case["evidence"]
        gh_raw = ev.get("github") or {}
        gh_status_raw = gh_raw.get("check_status")
        github = GithubEvidence(
            profile_url=gh_raw.get("profile_url"),
            at_top=bool(gh_raw.get("at_top", False)),
            check_status=(
                GithubCheckStatus(gh_status_raw)
                if gh_status_raw is not None
                else None
            ),
            public_repos_count=int(gh_raw.get("public_repos_count", 0)),
        )
        project_links = tuple(
            LinkCheckResult(
                url=item["url"],
                status=LinkAccessStatus(item["status"]),
            )
            for item in ev.get("project_links", [])
        )
        evidence = ResumeEvidence(
            resume_url=ev["resume_url"],
            link_status=LinkAccessStatus(ev.get("link_status", "ok")),
            is_readable=bool(ev.get("is_readable", True)),
            extracted_text=str(ev.get("extracted_text", "")),
            page_count=ev.get("page_count"),
            excel_phone=ev.get("excel_phone"),
            excel_email=ev.get("excel_email"),
            has_projects=bool(ev.get("has_projects", False)),
            listed_projects_count=int(ev.get("listed_projects_count", 0)),
            project_links=project_links,
            github=github,
        )

        decision = engine.evaluate(evidence, job)
        expected_status = ScreeningStatus(case["expected_status"])
        expected_rule = case.get("expected_failed_rule")

        if (
            decision.status is not expected_status
            or decision.failed_rule != expected_rule
        ):
            mismatches.append(
                EvaluationMismatch(
                    case_id=case["id"],
                    expected_status=expected_status.value,
                    actual_status=decision.status.value,
                    expected_rule=expected_rule,
                    actual_rule=decision.failed_rule,
                )
            )

    total = len(cases)
    passed = total - len(mismatches)
    accuracy = (passed / total) if total else 0.0
    return AccuracyReport(
        total=total,
        passed=passed,
        accuracy=accuracy,
        mismatches=tuple(mismatches),
    )


def main() -> int:
    """Print evaluation summary and exit non-zero on mismatches."""
    report = evaluate_dataset()
    pct = report.accuracy * 100.0
    print(
        f"Labelled Resume Evaluation: {report.passed}/{report.total} "
        f"({pct:.1f}% accuracy)"
    )
    for item in report.mismatches:
        print(
            f"  MISMATCH {item.case_id}: expected "
            f"{item.expected_status}({item.expected_rule}), got "
            f"{item.actual_status}({item.actual_rule})"
        )
    return 0 if not report.mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
