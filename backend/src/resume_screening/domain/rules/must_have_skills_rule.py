"""Rule 5: Verify all job must-have competencies appear in the resume."""

from resume_screening.domain.entities.job_template import JobTemplate
from resume_screening.domain.entities.resume_evidence import ResumeEvidence
from resume_screening.domain.entities.screening_result import (
    RuleOutcome,
    RuleResult,
)
from resume_screening.domain.skill_matching import (
    match_competencies,
    split_resume_sections,
)


class MustHaveSkillsRule:
    """Checks stack-agnostic must-have competencies in skills and body."""

    name: str = "must_have_skills"

    def evaluate(
        self,
        evidence: ResumeEvidence,
        job: JobTemplate,
    ) -> RuleResult:
        """Evaluate must-have skills; pass with a note if only in projects."""
        if not job.must_have_competencies:
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.PASS,
                reason="No must-have competencies configured",
            )

        if (
            evidence.skills_section_text is not None
            or evidence.experience_projects_text is not None
        ):
            skills_text = (
                evidence.skills_section_text
                if evidence.skills_section_text is not None
                else ""
            )
            other_text = (
                evidence.experience_projects_text
                if evidence.experience_projects_text is not None
                else evidence.extracted_text
            )
        else:
            sections = split_resume_sections(evidence.extracted_text)
            skills_text = sections.skills_text
            other_text = sections.other_text

        report = match_competencies(
            skills_text=skills_text,
            other_text=other_text,
            must_have=job.must_have_competencies,
            nice_to_have=job.nice_to_have_competencies,
        )

        if report.missing_must_have:
            missing_list = ", ".join(report.missing_must_have)
            return RuleResult(
                rule_name=self.name,
                outcome=RuleOutcome.REJECTED,
                reason=f"Missing must-have skill: {missing_list}",
                evidence=report.missing_must_have,
                missing_skills=report.missing_must_have,
            )

        notes = tuple(
            f"Skill '{skill}' missing from skills section but found in "
            "projects/experience"
            for skill in report.matched_with_note
        )
        return RuleResult(
            rule_name=self.name,
            outcome=RuleOutcome.PASS,
            reason="All must-have competencies present",
            notes=notes,
        )
