"""Regression test verifying accuracy across 36 HR-labelled fake resumes."""

from tests.fixtures.labelled_resumes.evaluate_accuracy import evaluate_dataset


def test_labelled_dataset_achieves_100_percent_rule_accuracy() -> None:
    report = evaluate_dataset()

    assert report.total >= 30
    assert report.mismatches == ()
    assert report.accuracy == 1.0
