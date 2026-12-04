# ADR-0004: Single-Tenant Context Seam and Local Excel Storage

- **Date:** 2026-12-04
- **Status:** Accepted

## Context
The bot is built first for internal use at Zemonk with no login UI, while keeping the option to sell to external companies later. Additionally, HR needs to download the original uploaded `.xlsx` workbook with appended results after asynchronous Celery screening completes.

## Decision
1. Every table carries `tenant_id` (defaulting to `"zemonk"` via the `get_current_context` FastAPI dependency), and every repository method filters explicitly by `tenant_id`. No login, signup, or org-management tables are built in v1.
2. Uploaded `.xlsx` workbooks are persisted behind the `FileStorage` port (`LocalFileStorage` on a mounted `/app/storage` volume) and referenced by `jobs.source_excel_key`, while parsed PDF/DOCX bytes are discarded after saving `resume_extracts`.

## Consequences
- Multi-tenancy or auth can plug into `get_current_context` later without rewriting SQL queries or migrations.
- `GET /jobs/{job_id}/export` returns the original Excel without requiring HR to re-upload, and `DELETE /jobs/{job_id}` / retention purge clean both Postgres rows and stored files.
