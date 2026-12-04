# Resume Screening Bot — Frontend

Web UI for Zemonk HR to manage job screening templates, upload campus Excel workbooks with column-mapping confirmation, monitor live screening batches, inspect quote-backed candidate rankings with HR overrides, and export screened workbooks.

## Stack

- **Framework:** React 19 + strict TypeScript + Vite + React Router
- **Data & Tables:** TanStack Query + TanStack Table + Axios
- **UI & Motion:** Tailwind CSS v4 + shadcn/ui Radix primitives + Framer Motion + Lucide
- **Design System:** Obsidian Carbon (Dark default + Studio Light toggle)

## Folder Conventions

- `src/config/` — Typed env config, Axios client (`extractApiError`), and TanStack Query client + keys
- `src/common/` — Domain-aligned enums (`ScreeningStatus`, `BatchRunStatus`, `ColumnField`) & formatters
- `src/features/<domain>/<action>/` — Vertical slices (`*.type.ts`, `*.service.ts`, `use-*.ts`)
- `src/components/ui/` & `src/components/` — Reusable shadcn primitives and domain widgets
- `src/pages/<route>/_components/` — Route-colocated UI modules

## Running Locally

1. Ensure the backend stack is running on `http://localhost:8000` (`docker compose up -d --build --wait` from repo root).
2. Copy `.env.example` to `.env` if you need a custom backend proxy target.
3. Start Vite dev server (proxies `/api/*` → `http://localhost:8000/*`):

```bash
npm run dev
```

## Quality Gates & Tests

```bash
npm run typecheck
npm run lint
npm run format:check
npm test
npm run build
```
