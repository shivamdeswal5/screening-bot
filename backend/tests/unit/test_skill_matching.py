from resume_screening.domain.skill_matching import (
    contains_term,
    match_competencies,
    split_resume_sections,
)


def test_contains_term_when_symbols_and_word_boundaries_used() -> None:
    assert contains_term("Built APIs in C++, C#, and .NET Core", "c++")
    assert contains_term("Built APIs in C++, C#, and .NET Core", "c#")
    assert contains_term("Built APIs in C++, C#, and .NET Core", ".net")
    assert not contains_term("Frontend using JavaScript and React", "java")
    assert not contains_term("Worked on digital marketing tools", "git")


def test_match_competencies_when_stack_agnostic_spring_boot_cv() -> None:
    cv_text = """
    Skills
    Java, Spring Boot, PostgreSQL, REST APIs, Git, OOP, Data Structures

    Projects
    Order Service - https://github.com/example/orders
    """
    sections = split_resume_sections(cv_text)

    report = match_competencies(
        skills_text=sections.skills_text,
        other_text=sections.other_text,
        must_have=(
            "One backend language",
            "Any backend framework",
            "SQL or database basics",
            "REST APIs",
            "Git",
            "OOP and DSA basics",
        ),
        nice_to_have=("Node.js", "Express", "MongoDB"),
    )

    assert report.missing_must_have == ()
    assert report.matched_with_note == ()
    assert len(report.matched_in_skills) == 6
    assert report.missing_nice_to_have == ("Node.js", "Express", "MongoDB")


def test_match_competencies_when_skill_only_in_projects_adds_note() -> None:
    cv_text = """
    Technical Skills
    Python, SQL, Git, OOP

    Projects
    Built REST API backend using Django and Docker.
    """
    sections = split_resume_sections(cv_text)

    report = match_competencies(
        skills_text=sections.skills_text,
        other_text=sections.other_text,
        must_have=(
            "One backend language",
            "Any backend framework",
            "REST APIs",
        ),
    )

    assert report.missing_must_have == ()
    assert report.matched_in_skills == ("One backend language",)
    assert report.matched_with_note == ("Any backend framework", "REST APIs")


def test_match_competencies_when_skill_missing_everywhere() -> None:
    report = match_competencies(
        skills_text="Python, SQL",
        other_text="Built CLI calculator",
        must_have=("Python", "Git"),
    )

    assert report.missing_must_have == ("Git",)
