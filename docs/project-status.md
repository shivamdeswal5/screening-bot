# Project Status & Session Handoff

Last updated: 2026-12-03

Read `AGENTS.md`, `docs/requirements-brief.md`, and
`docs/engineering-standards.md` first. This file records completed milestones,
settled engineering choices from earlier sessions, and exact next steps so a
new Antigravity session on another machine can resume immediately.

## Completed Milestones

- **M0 — Skeleton (Done & Verified)**
  - Docker Compose stack in `docker-compose.yml`: `postgres` (host port `5433`
    to avoid host `5432` conflicts), `redis` (`6379`), one-shot `migrate`
    (`alembic upgrade head`), `api` (`uvicorn --factory` on `8000`), and
    `worker` (`celery`).
  - Multi-stage Python 3.12 + `uv` `backend/Dockerfile` (`prod` and `dev`
    targets, isolated `/opt/venv`, non-root `appuser`).
  - Initial Alembic migration `0001_initial_schema.py` creating `jobs`,
    `candidates`, `resume_extracts`, `screening_results`, and `overrides`
    (every table has `tenant_id`, `created_at`, `updated_at`).
  - Composition root (`main.py`), `get_current_context` seam (`zemonk` /
    `hr-default`), strict `Settings` (no silent fallback if `DATABASE_URL` or
    `REDIS_URL` is missing), `GET /health` (`200` when Postgres + Redis pass,
    `503` otherwise), CI workflow (`.github/workflows/ci.yml`), and
    `.pre-commit-config.yaml`.

- **M1 — Domain (Done & Verified)**
  - Pure Python `domain/` with zero external/framework imports.
  - Entities & value objects (`domain/entities/`): `Candidate`, `JobTemplate`,
    `ScreeningStatus`, `RuleOutcome`, `Score` (`0-100`), `RuleResult`,
    `ScreeningDecision`, `ResumeEvidence`, `LinkAccessStatus`,
    `GithubEvidence`, `TenantContext`.
  - `Rule` `Protocol` and ordered short-circuiting `RuleEngine`
    (`domain/rules/`) implementing all 7 hard rules:
    1. `ResumeLinkRule`
    2. `ReadableTextRule`
    3. `PageLimitRule` (max 2 pages; unknown page count -> `needs_review`)
    4. `ContactRule`
    5. `MustHaveSkillsRule`
    6. `ProjectLinksRule`
    7. `GithubLinkRule`
  - Stack-agnostic `skill_matching.py` (equivalence map, symbol-safe boundary
    matching, skills-section-first check with project/experience notes).
  - `column_mapping.py` (header normalization, synonym + fuzzy detection,
    `layout_signature` SHA-256 hash).

## Decisions Settled During M0–M1

- **Database driver:** Sync SQLAlchemy 2.0 + `psycopg[binary]` (shared across
  FastAPI and Celery workers; avoids dual sync/async DB layers).
- **Single-tenant in v1:** `tenant_id` defaults to `"zemonk"` via
  `get_current_context`. Do not build login, tenant signup, or org management
  in v1.
- **Contact rule:** Email **or** phone in Excel row or CV counts as valid
  contact (reject only when neither exists).
- **Skill location rule:** Must-have skill missing from the Skills section
  but present in Projects/Experience passes with a note.
- **Git & local tooling:** Owner will initialize git manually later. Run
  lint, type-check, and tests inside the `api` Docker container.
- **Code discipline:** Explain any design/architectural pattern in plain
  terms *before* implementing it. No unnecessary code, no speculative
  abstractions, and no unrequested silent fallbacks.

## Still Open in `docs/requirements-brief.md` §10

- Is a CV photo ignored or a soft point? (Stripped before LLM either way.)
- Hosting choice (company server vs. cloud) after backend development.
- Production LLM provider and monthly budget.

## How to Run & Verify on a New Machine

```bash
docker compose up -d --build --wait
curl http://localhost:8000/health
docker compose exec -T api bash -c \
  "ruff check src tests && ruff format --check src tests && mypy --strict src tests && alembic check && pytest -v"
```

Last verified baseline: `ruff check` passed, `56 files` formatted,
`mypy --strict` passed (`0` issues), `alembic check` clean, `28 passed` in
`pytest`.

## Next Step: Milestone M2 (Excel Import & Export)

1. Confirm adding `openpyxl` (already listed in `docs/engineering-standards.md`
   §2) and explain M2 patterns (Anti-Corruption Layer for Excel I/O, Ports +
   Repository + Unit of Work) before coding.
2. Implement Excel reader (header-row detection, hyperlink targets, multi-sheet
   handling), saved layout mappings (Alembic migration if a `column_mappings`
   table is added), mapping preview/confirm, and Excel writer (preserves
   original columns, escapes `=`, `+`, `-`, `@`, appends `Status`, `Score`,
   `Missing skills`, `Reason`).
3. Verify against at least 5 sample Excel sheets with different layouts.
