# Resume Screening Bot

An internal campus resume screening tool for Zemonk HR. It reads an Excel sheet of candidate resume links, runs deterministic hard rules first, scores qualifying candidates with Gemini (optional, guarded), and exports the same Excel sheet with `Status`, `Score`, `Missing skills`, and `Reason` columns appended.

## Features

- **Smart Excel Import & Export:** Auto-detects shifted header rows, extracts hyperlink targets, previews/saves column mappings per sheet layout, and exports results on the original workbook with formula-injection escaping (`=`, `+`, `-`, `@`).
- **Google Drive, PDF & DOCX Parsing:** Fetches public Google Drive files and Google Docs via Drive API v3 with SSRF/private-IP protection, parses PDF (`pdfplumber`) and DOCX (`python-docx`), and caches extracts by SHA-256 hash.
- **7 Deterministic Hard Rules:** Checks public link access, readable text, ≤ 2 pages, email/phone contact, stack-agnostic must-have competencies, working project links (with slow free-tier retry), and top GitHub repos (via GitHub public API + Redis TTL cache).
- **Three Outcomes (`Recommended`, `Rejected`, `Needs review`):** Auto-rejects only certain candidate-side failures; timeouts, rate limits, scanned PDFs, and unsupported links become `Needs review`.
- **Guarded LLM Scoring (Optional):** Strips PII, defends against prompt injection, validates strict JSON, and verifies every cited quote exists verbatim in the CV. The LLM ranks (`0–100`) and explains — **never rejects**.
- **Async Batch Processing & HR Controls:** Celery + Redis per-candidate task isolation (250+ resume batches), ranked/filtered results API, HR status overrides with audit log, and retention cleanup.

## How to Run

1. **Configure environment:** Copy `.env.example` to `.env`:
   - `GOOGLE_DRIVE_API_KEY`: required for live Google Drive/Docs downloads.
   - `GITHUB_TOKEN` *(optional)*: leave blank for free 60 req/hr public GitHub API, or add a free PAT for 5,000 req/hr.
   - `GEMINI_API_KEY` *(optional)*: leave blank for rules-only screening, or add a Gemini key (use **fake resumes only** on the free tier).
2. **Start all services:**
   ```bash
   docker compose up -d --build --wait
   curl http://localhost:8000/health
   ```
3. **Explore API docs:** Open [http://localhost:8000/docs](http://localhost:8000/docs).
4. **Run checks & tests:**
   ```bash
   docker compose exec -T api bash -c \
     "ruff check src tests && ruff format --check src tests && mypy --strict src tests && alembic check && pytest -v"
   ```

## Docs

- [Requirements Brief](docs/requirements-brief.md) · [Engineering Standards](docs/engineering-standards.md) · [Project Status](docs/project-status.md) · [ADRs](docs/adr/) · [Frontend Setup](frontend/README.md)
