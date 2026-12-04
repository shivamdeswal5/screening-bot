# ADR-0002: Sync SQLAlchemy + Celery with Commit-Before-Enqueue

- **Date:** 2026-12-04
- **Status:** Accepted

## Context
FastAPI serves HTTP requests while Celery workers execute slow link fetches, PDF/DOCX parsing, GitHub checks, and LLM calls across up to 250+ candidates. Sharing domain repositories across both processes without maintaining dual sync/async ORM layers reduces duplication and race conditions.

## Decision
Use synchronous SQLAlchemy 2.0 (`psycopg[binary]`) across both FastAPI and Celery workers, coordinated via `SqlAlchemyUnitOfWork`. Batch initiation (`StartScreeningBatch`) commits the `batch_runs` row first and dispatches per-candidate Celery tasks only after `uow.commit()` succeeds. Progress is recomputed idempotently in Postgres (`sync_progress` with `SELECT ... FOR UPDATE`).

## Consequences
- Eliminates dual async/sync repository code and worker race conditions where tasks execute before DB rows are visible.
- Per-candidate task isolation ensures one corrupt file never halts a 250-resume batch, and retries cannot double-count progress.
