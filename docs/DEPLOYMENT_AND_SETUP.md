# Deployment & Setup

Windows-compatible, no paid APIs, no Docker required.

## Prerequisites

- Python ≥ 3.10 (developed on 3.14; OR-Tools wheels required — avoid
  venvs on machines with application-control policies that block
  site-packages DLLs; install into a trusted interpreter)
- Node.js ≥ 18 + npm (frontend build only)

## Install

```bash
# backend deps
pip install ortools fastapi "uvicorn[standard]" pydantic pytest httpx pillow

# frontend deps (only needed to rebuild web/dist)
cd web && npm install
```

## Run

```bash
# 1. build frontend (once, or after UI changes)
cd web && npm run build && cd ..

# 2. start API + dashboard
py -m scheduler.server          # http://127.0.0.1:8000
```

Without `web/dist`, the API still works (`/solve`, `/whatif`, `/runs`)
and `/docs` serves Swagger UI.

## Test

```bash
py -m pytest tests -q           # ~80 tests: engines, validator, API, what-if
```

## Configuration

| env var | default | purpose |
|---|---|---|
| `SCHEDULER_DB` | `./scheduler_runs.db` | SQLite path |

Engine behavior is configured per-request (objective, time limit,
workers, weights) — see `docs/API_REFERENCE.md`.

## Repository layout

```
scheduler/     engine + API + persistence
web/           React dashboard (Vite)
data/          sample datasets (JSON + CSV)
tests/         pytest suite
docs/          documentation
screenshots/   app screenshots + social creatives
social-media/  publication-ready posts
scripts/       creative/contact-sheet generators
```
