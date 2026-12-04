"""Stack-agnostic competency matching with equivalence synonyms."""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

_SKILLS_HEADING_RE = re.compile(
    r"^\s*(?:technical\s+skills|core\s+competencies|skills|tech\s+stack|"
    r"technologies|tools\s*(?:&|and)\s*technologies)\s*:?\s*$",
    re.IGNORECASE,
)

_OTHER_HEADING_RE = re.compile(
    r"^\s*(?:projects?|personal\s+projects?|academic\s+projects?|"
    r"experience|work\s+experience|internships?|employment|"
    r"education|certifications?|achievements?|summary|objective)\s*:?\s*$",
    re.IGNORECASE,
)

COMPETENCY_SYNONYMS: dict[str, tuple[str, ...]] = {
    "one backend language": (
        "python",
        "java",
        "javascript",
        "typescript",
        "go",
        "golang",
        "c#",
        "csharp",
        "c++",
        "cpp",
        "ruby",
        "php",
        "kotlin",
        "rust",
        "scala",
        "node.js",
        "nodejs",
    ),
    "backend language": (
        "python",
        "java",
        "javascript",
        "typescript",
        "go",
        "golang",
        "c#",
        "csharp",
        "c++",
        "cpp",
        "ruby",
        "php",
        "kotlin",
        "rust",
        "scala",
        "node.js",
        "nodejs",
    ),
    "any backend framework": (
        "node.js",
        "nodejs",
        "express",
        "express.js",
        "expressjs",
        "nestjs",
        "spring",
        "spring boot",
        "springboot",
        "django",
        "flask",
        "fastapi",
        ".net",
        "asp.net",
        "laravel",
        "ruby on rails",
        "rails",
        "gin",
        "fiber",
    ),
    "backend framework": (
        "node.js",
        "nodejs",
        "express",
        "express.js",
        "expressjs",
        "nestjs",
        "spring",
        "spring boot",
        "springboot",
        "django",
        "flask",
        "fastapi",
        ".net",
        "asp.net",
        "laravel",
        "ruby on rails",
        "rails",
        "gin",
        "fiber",
    ),
    "sql or database basics": (
        "sql",
        "mysql",
        "postgresql",
        "postgres",
        "sqlite",
        "mssql",
        "oracle",
        "mariadb",
        "rdbms",
        "dbms",
        "database",
        "databases",
        "mongodb",
        "nosql",
    ),
    "sql": (
        "sql",
        "mysql",
        "postgresql",
        "postgres",
        "sqlite",
        "mssql",
        "oracle",
        "mariadb",
    ),
    "rest apis": (
        "rest",
        "rest api",
        "rest apis",
        "restful",
        "restful api",
        "restful apis",
        "http api",
        "http apis",
        "openapi",
        "swagger",
    ),
    "git": (
        "git",
        "github",
        "gitlab",
        "bitbucket",
        "version control",
    ),
    "oop and dsa basics": (
        "oop",
        "object oriented programming",
        "object-oriented programming",
        "dsa",
        "data structures",
        "algorithms",
        "data structures and algorithms",
    ),
    "oop": (
        "oop",
        "object oriented programming",
        "object-oriented programming",
    ),
    "dsa": (
        "dsa",
        "data structures",
        "algorithms",
        "data structures and algorithms",
    ),
    "node.js": ("node.js", "nodejs", "node js"),
    "express": ("express", "express.js", "expressjs"),
    "mongodb": ("mongodb", "mongo"),
}


@dataclass(frozen=True)
class ResumeSections:
    """Extracted text partitioned into skills vs. rest-of-resume sections."""

    skills_text: str
    other_text: str


@dataclass(frozen=True)
class SkillMatchReport:
    """Detailed outcome of checking must-have and nice-to-have skills."""

    matched_in_skills: tuple[str, ...] = field(default_factory=tuple)
    matched_with_note: tuple[str, ...] = field(default_factory=tuple)
    missing_must_have: tuple[str, ...] = field(default_factory=tuple)
    matched_nice_to_have: tuple[str, ...] = field(default_factory=tuple)
    missing_nice_to_have: tuple[str, ...] = field(default_factory=tuple)


def normalize_skill_key(name: str) -> str:
    """Normalize a competency or skill name for lookup."""
    return " ".join(name.strip().lower().split())


def _normalize_text(text: str) -> str:
    """Collapse whitespace and lowercase text once for boundary matching."""
    return " ".join(text.lower().split())


def _contains_term_normalized(normalized_text: str, term: str) -> bool:
    """Check if a term appears in pre-normalized text with safe boundaries."""
    normalized_term = normalize_skill_key(term)
    if not normalized_text or not normalized_term:
        return False

    escaped = re.escape(normalized_term)
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return re.search(pattern, normalized_text) is not None


def contains_term(text: str, term: str) -> bool:
    """Check if a technical term appears in text with safe boundaries.

    Uses non-alphanumeric boundaries instead of regex word boundaries so
    tokens containing symbols (such as C++, C#, .NET, Node.js) match cleanly
    without false positives inside other words (such as Java in JavaScript).
    """
    return _contains_term_normalized(_normalize_text(text), term)


def split_resume_sections(text: str) -> ResumeSections:
    """Split raw resume text into skills section and non-skills text."""
    skills_lines: list[str] = []
    other_lines: list[str] = []
    in_skills_section = False

    for line in text.splitlines():
        if _SKILLS_HEADING_RE.match(line):
            in_skills_section = True
            continue
        if _OTHER_HEADING_RE.match(line):
            in_skills_section = False
            other_lines.append(line)
            continue

        if in_skills_section:
            skills_lines.append(line)
        else:
            other_lines.append(line)

    return ResumeSections(
        skills_text="\n".join(skills_lines),
        other_text="\n".join(other_lines),
    )


def _expand_synonyms(
    competency: str,
    custom_synonyms: Mapping[str, Sequence[str]] | None = None,
) -> tuple[str, ...]:
    """Return all accepted terms for a competency including itself."""
    key = normalize_skill_key(competency)
    terms: list[str] = [key]
    if custom_synonyms and key in custom_synonyms:
        terms.extend(normalize_skill_key(item) for item in custom_synonyms[key])
    if key in COMPETENCY_SYNONYMS:
        terms.extend(COMPETENCY_SYNONYMS[key])
    return tuple(dict.fromkeys(terms))


def _matches_any_term(normalized_text: str, terms: Sequence[str]) -> bool:
    """Return True if any term matches inside pre-normalized text."""
    return any(
        _contains_term_normalized(normalized_text, term) for term in terms
    )


def match_competencies(
    *,
    skills_text: str,
    other_text: str,
    must_have: Sequence[str],
    nice_to_have: Sequence[str] = (),
    custom_synonyms: Mapping[str, Sequence[str]] | None = None,
) -> SkillMatchReport:
    """Evaluate must-have and nice-to-have skills across resume sections.

    Checks the skills section first; if a must-have competency is absent there
    but appears in project/experience text, it passes with a note.
    """
    norm_skills = _normalize_text(skills_text)
    norm_other = _normalize_text(other_text)
    matched_in_skills: list[str] = []
    matched_with_note: list[str] = []
    missing_must_have: list[str] = []

    for competency in must_have:
        terms = _expand_synonyms(competency, custom_synonyms)
        if _matches_any_term(norm_skills, terms):
            matched_in_skills.append(competency)
        elif _matches_any_term(norm_other, terms):
            matched_with_note.append(competency)
        else:
            missing_must_have.append(competency)

    norm_full = f"{norm_skills} {norm_other}".strip()
    matched_nice: list[str] = []
    missing_nice: list[str] = []

    for competency in nice_to_have:
        terms = _expand_synonyms(competency, custom_synonyms)
        if _matches_any_term(norm_full, terms):
            matched_nice.append(competency)
        else:
            missing_nice.append(competency)

    return SkillMatchReport(
        matched_in_skills=tuple(matched_in_skills),
        matched_with_note=tuple(matched_with_note),
        missing_must_have=tuple(missing_must_have),
        matched_nice_to_have=tuple(matched_nice),
        missing_nice_to_have=tuple(missing_nice),
    )
