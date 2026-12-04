/** Stack-agnostic competencies recognized by `domain/skill_matching.py`. */
export const SUGGESTED_MUST_HAVE_COMPETENCIES: readonly string[] = [
  "One backend language",
  "Any backend framework",
  "SQL or database basics",
  "REST APIs",
  "Git",
  "OOP and DSA basics",
] as const;

/** Common optional stack tags HR frequently scores as soft nice-to-haves. */
export const SUGGESTED_NICE_TO_HAVE_SKILLS: readonly string[] = [
  "Node.js",
  "Express",
  "MongoDB",
  "PostgreSQL",
  "Docker",
  "TypeScript",
  "FastAPI",
  "Spring Boot",
] as const;
