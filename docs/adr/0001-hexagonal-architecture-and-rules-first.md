# ADR-0001: Hexagonal Modular Monolith and Rules-First Screening

- **Date:** 2026-12-04
- **Status:** Accepted

## Context
The bot evaluates 10–250+ campus resumes per batch using deterministic checks (link access, readability, page limit, contact info, stack-agnostic skills, project links, GitHub) followed by qualitative scoring. We need fast, network-free unit testing of business rules and clean vendor swappability (Drive, GitHub, Gemini, Storage).

## Decision
Structure the backend as a clean (hexagonal) modular monolith where dependencies point inward (`interfaces -> application -> domain`). `domain/` imports zero framework or I/O libraries and evaluates pure `ResumeEvidence` snapshots through an ordered `RuleEngine`. Infrastructure adapters implement `Protocol` ports defined in `application/ports/`.

## Consequences
- All 7 hard rules and the 36-resume labelled test set execute in milliseconds without Postgres, Redis, or external APIs.
- Replacing Gemini, `LocalFileStorage`, or `GoogleDriveFetcher` requires only a new adapter implementing its `Protocol`.
