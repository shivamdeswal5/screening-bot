# Project Status & Session Handoff

Last updated: 2026-12-04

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

- **M2 — Excel Import & Export (Done & Verified)**
  - Added `openpyxl` dependency and `mypy` override in `backend/pyproject.toml`.
  - Added `ColumnMappingModel` and Alembic migration `0002_column_mappings.py`
    (`column_mappings` table with `tenant_id`, `layout_signature`, and unique
    constraint `uq_column_mappings_tenant_layout`).
  - Defined domain entities (`ColumnMappingTemplate`, `CandidateExportRecord`)
    and application ports (`ExcelReader`, `ExcelWriter`, `JobRepository`,
    `CandidateRepository`, `ColumnMappingRepository`,
    `ScreeningResultRepository`, `UnitOfWork`).
  - Implemented `OpenpyxlExcelReader` (multi-sheet auto-selection, header-row
    detection up to 25 rows, `cell.hyperlink.target` and `=HYPERLINK(...)`
    extraction, numeric phone cleanup) and `OpenpyxlExcelWriter` (preserves
    original sheets/columns, appends `Status`, `Score`, `Missing skills`,
    `Reason`, escapes leading `=`, `+`, `-`, `@`).
  - Implemented tenant-scoped SQLAlchemy repositories (`SqlAlchemyUnitOfWork`,
    lightweight export read projection without loading `extracted_text`) and
    use cases (`PreviewExcelMapping`, `ImportCandidates`, `ExportResults`).
  - Polished M1 helpers: fixed `MustHaveSkillsRule` explicit empty
    `experience_projects_text` check and pre-normalized text once in
    `match_competencies`.
  - Added 5 synthetic `.xlsx` layout fixtures in `backend/tests/fixtures/excel/`
    plus unit and Postgres integration tests.

- **M3 — Fetching & Parsing (Done & Verified)**
  - Added `httpx`, `tenacity`, `pdfplumber`, and `python-docx` to
    `backend/pyproject.toml`, plus Drive API and size/timeout config fields in
    `Settings`, `.env.example`, and `docker-compose.yml`.
  - Defined ports (`ResumeFetcher`, `ResumeParser`, `ResumeExtractRepository`)
    and wired `resume_extracts` into `UnitOfWork` / `SqlAlchemyUnitOfWork`.
  - Implemented `SafeHttpClient` (domain allowlist + suffix matching, DNS
    private-IP blocking on every redirect hop, streaming byte cap, tenacity
    retries) and `GoogleDriveFetcher` (Drive REST API v3 metadata + media /
    Google Docs PDF export; private/missing -> `Rejected`,
    timeout/rate-limit/unsupported host -> `Needs review`, oversized -> refused).
  - Implemented `PdfParser`, `DocxParser`, `CompositeResumeParser`, and
    `url_extractor` (page count, PDF annotations & DOCX hyperlinks, GitHub
    profile top-placement check, project URL/count extraction, unreadable/scanned
    PDF handling).
  - Implemented `SqlAlchemyResumeExtractRepository` and `FetchAndParseResume`
    (tenant-scoped Cache-Aside by `SHA-256` `content_hash`).

- **M4 — GitHub & Link Checks (Done & Verified)**
  - Extended `GithubEvidence` with `non_fork_repos_count`,
    `has_recent_activity`, and `last_activity_at`, and added GitHub/link
    timeouts and cache TTLs to `Settings`, `.env.example`, and
    `docker-compose.yml`.
  - Defined ports (`GithubClient`, `ProjectLinkChecker`, `TtlCache`) and
    implemented `RedisTtlCache`.
  - Extended `SafeHttpClient` with public-host SSRF-safe `probe()` mode
    (blocks private/loopback/reserved IPs on every redirect hop without
    downloading full payloads).
  - Implemented `GithubApiClient` (username parsing, `/users/:name` + owner
    non-fork repo count and 180-day push activity, TTL caching of conclusive
    outcomes, graceful `RATE_LIMITED` / `TIMEOUT` -> `Needs review`).
  - Implemented `HttpProjectLinkChecker` (long 20s timeout + 1 retry for slow
    free-tier sites, URL deduplication, TTL caching of conclusive outcomes).
  - Added unit tests and live Redis integration tests.

- **M5 — Screening Pipeline & Worker (Done & Verified)**
  - Added `BatchRunModel` and Alembic migration `0003_batch_runs.py`
    (`batch_runs` table with `tenant_id`, `job_id`, `status`, progress and
    outcome counts).
  - Defined `BatchRun` / `BatchRunStatus` / `ScreeningOutcomeRecord`,
    `BatchRunRepository`, and `TaskDispatcher`, and extended
    `CandidateRepository` and `ScreeningResultRepository` (`upsert_result`).
  - Implemented `SqlAlchemyBatchRunRepository` (`sync_progress` using Postgres
    `FOR UPDATE` + aggregate counts from `screening_results`),
    `CeleryTaskDispatcher`, and `screen_candidate` Celery task in
    `interfaces/worker/tasks.py`.
  - Implemented `ScreenCandidate` (fetch/parse -> early rules 1-5 short-circuit
    -> conditional project-link or GitHub checks -> full rules -> idempotent
    save + per-candidate failure isolation) and `StartScreeningBatch`
    (commit-before-enqueue + `resume_only` resumable runs).
  - Verified with unit tests (including a 250-fake-resume batch with simulated
    crashes) and live Postgres integration tests.

- **M6 — LLM Scoring (Done & Verified)**
  - Added `google-genai` to `backend/pyproject.toml` and Gemini/prompt config
    fields to `Settings`, `.env.example`, and `docker-compose.yml`.
  - Defined `LlmClient` port, `LlmScoringRequest`, `LlmScoringResult`,
    `QuotedReason`, and `LlmScoringError`.
  - Implemented PII stripping (`strip_pii` removing names, emails, phones,
    LinkedIn, and college lines), quote verification (`verify_quote`,
    `filter_verified_reasons`), untrusted-data delimited prompt construction
    (`prompt_builder.py`), and `GuardedLlmClient` decorator (PII strip ->
    Redis Cache-Aside by content/skills/prompt/model hash -> quote checks).
  - Implemented `GeminiClient` (`google-genai` structured JSON schema,
    temperature `0.1`, tenacity retries) and wired optional LLM scoring into
    `ScreenCandidate` and Celery worker `tasks.py` (LLM runs only after all
    hard rules pass and can never reject a candidate).
  - Added unit tests (PII stripping, quote verification, prompt injection,
    cache-aside, fake Gemini client) and manual smoke test
    `tests/integration/test_gemini_smoke.py`.

- **M7 — API & Results (Done & Verified)**
  - Added `python-multipart` to `backend/pyproject.toml`, `STORAGE_DIR` and
    `RETENTION_DAYS` to `Settings`/`.env.example`/`docker-compose.yml`, and
    `uploads_data` volume + `/app/storage` ownership in `backend/Dockerfile`.
  - Added `source_excel_key`, `source_sheet_name`, `source_header_row`, and
    `source_filename` to `JobModel` and Alembic migration
    `0004_job_source_excel.py`.
  - Defined `FileStorage` port and implemented `LocalFileStorage` (with path
    traversal guard) wired into `ImportCandidates`, `ExportResults`, and
    `ManageRetention`.
  - Extended repositories (`JobRepository`, `ColumnMappingRepository`,
    `ScreeningResultRepository`, `OverrideRepository`, `UnitOfWork`) with
    lightweight ranked/filtered result projections and atomic HR override audit
    logging (`OverrideCandidateStatus`).
  - Implemented FastAPI schemas (`CamelSchema`), composition root wiring in
    `main.py`, and routers for `/jobs`, `/jobs/{job_id}/preview-mapping`,
    `/jobs/{job_id}/import`, `/jobs/{job_id}/export`, `/jobs/{job_id}/results`,
    `/jobs/{job_id}/runs`, `/runs/{batch_run_id}`,
    `/candidates/{candidate_id}/override(s)`, `/column-mappings`, and
    `/retention/purge`.
  - Verified with unit tests and live end-to-end FastAPI/Postgres integration
    tests covering OpenAPI schema and full import->screen->override->export->delete
    lifecycle.

- **M8 — Hardening & Handoff (Done & Verified)**
  - Created 36-case HR-labelled fake-resume benchmark in
    `backend/tests/fixtures/labelled_resumes/dataset.json`, evaluation script
    `evaluate_accuracy.py`, and regression test
    `tests/unit/test_labelled_dataset_accuracy.py` (100% accuracy).
  - Wrote 4 Architecture Decision Records in `docs/adr/` (`0001`–`0004`).
  - Wrote root `README.md` covering quickstart, env vars, quality gates,
    labelled accuracy runner, manual Gemini smoke test, and API summary.
  - **Backend M0–M8 complete.** Ready for owner sign-off before starting the
    React + strict TypeScript frontend.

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

Last verified baseline: `ruff check` passed, `147 files` formatted,
`mypy --strict` passed (`0` issues), `alembic check` clean, `78 passed, 1 skipped` in
`pytest`, labelled dataset accuracy `36/36 (100.0%)`.

## Next Step: Frontend Completed & Ready for End-to-End Review

- **Frontend v1 — Obsidian Carbon UI (Done & Verified)**
  - Scaffolded `frontend/` with Vite, React 19, strict TypeScript (`noUnusedLocals`, `noUnusedParameters`, `noUncheckedIndexedAccess`), Tailwind CSS v4, shadcn/ui Radix primitives, Framer Motion, TanStack Query, TanStack Table, React Hook Form + Zod, and React Router.
  - Adapted vertical feature slices (`src/features/<domain>/<action>/`) and route-colocated `_components/` + `kebab-case` file naming conventions from the reference architecture while using TanStack Query + Table (`docs/engineering-standards.md` §2) for clean 2s batch polling and filter-keyed caching.
  - Implemented Obsidian Carbon dark theme (with Studio Light toggle) and Stitch-guided layouts across:
    - `/` — Jobs Workspace & Create/Edit Job Template drawer
    - `/jobs/:jobId` — Job Screening Workbench (Excel Upload + Mapping Confirmation Wizard, Live Batch Progress, Clickable KPI cards, Animated Status/Search/MinScore filters, TanStack Table ranked grid, Candidate Inspection & Audited HR Override Drawer, `.xlsx` export)
    - `/settings` — Saved Column Mapping Templates table & Retention Purge control
