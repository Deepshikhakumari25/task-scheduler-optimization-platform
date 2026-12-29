# Task Scheduler Optimization Platform

**A DSA-driven, constraint-aware task scheduling and resource optimization
system using Greedy Algorithms, Graph Theory, Google OR-Tools CP-SAT,
FastAPI, React, and SQLite.**

![stack](https://img.shields.io/badge/Python-3.14-blue) ![tests](https://img.shields.io/badge/tests-80%2B-brightgreen)

## Overview

A full-stack scheduling platform that assigns tasks to resources under
hard constraints — working hours, daily capacity, skills, dependencies,
availability/PTO, deadlines, and a scheduling horizon — and reports
honest, measurable outcomes: valid schedules, KPIs, unscheduled reasons,
and what-if scenario diffs.

## Problem statement

Organizations schedule work across people, machines, and rooms using
spreadsheets or disconnected tools. Manual scheduling causes resource
conflicts, uneven workloads, avoidable overtime, and missed deadlines —
with no audit trail and no way to evaluate "what if" alternatives.

## Business value

- Automates feasible schedule construction in milliseconds-to-seconds
- Quantifies schedule quality (on-time %, lateness, utilization, makespan)
- Surfaces bottlenecks and honestly reports what cannot be scheduled
- Compares scheduling strategies (greedy vs CP-SAT) on identical inputs
- Supports scenario re-optimization when conditions change

*No cost-savings claims are made — KPIs are measured, impact is contextual.*

## Real-world use cases

IT sprint planning · QA test benches · field-service dispatch ·
manufacturing/maintenance · university exam scheduling. Bundled datasets:
`data/sample.json` (sprint), `data/csv_sample/` (field service, CSV),
`data/advanced.json` (teams, setup times, travel, PTO).

## Key features

- **Two engines, one input contract:** deterministic greedy heuristic and
  OR-Tools CP-SAT optimizer
- **Three objectives:** min lateness, min makespan, weighted hybrid —
  with configurable weights, time limits, workers, warm starts
- **Advanced constraints:** multi-skill team formation (greedy), fixed
  setup times, travel-time matrices (greedy), days-off/availability
  calendars, daily capacity, optional overtime penalties
- **Rolling-horizon re-optimization:** freeze started work, re-solve the rest
- **What-if engine:** 13 mutation ops → re-solve → structured diffs
- **Independent validator:** every schedule re-checked against all rules
- **Persistence:** SQLite run history with assignments, KPIs, solver metadata

## DSA concepts (all load-bearing)

| Concept | Where | Why |
|---|---|---|
| Directed graph + adjacency lists | `graph.py` | dependency representation |
| Kahn's algorithm + heap | `graph.py` | topo order, deterministic, cycle detection |
| Binary heap priority queue | `priority_queue.py` | ready-task selection: priority→deadline→id |
| Interval lists + gap scanning | `engine.py` | earliest feasible slot per resource |
| Sorting / dicts / sets | throughout | deterministic ordering, O(1) lookup |

See `docs/DSA_CONCEPTS.md` for complexity analysis of each.

## Algorithms

**Greedy:** ready-set heap → earliest feasible slot across compatible
resources → commit best candidate (least-loaded / earliest-finish /
resource-id policy). Deterministic; NOT optimal — it's the baseline and
CP-SAT warm-start hint.

**CP-SAT:** optional intervals per (task, resource), `AddNoOverlap` per
resource, window channeling for calendars, linear dependency implications,
daily-capacity constraints, lateness/makespan/overtime objectives,
explicit unscheduled booleans with a dominating penalty. See
`docs/OPTIMIZATION_MODEL.md`.

## Screenshots

![dashboard](screenshots/application/05-greedy-result.png)
![gantt](screenshots/application/03-gantt-chart.png)
![comparison](screenshots/application/07-engine-comparison.png)
![what-if](screenshots/application/09-whatif-scenario.png)
![advanced](screenshots/application/10-advanced-constraints.png)

Full set + LinkedIn/Instagram creatives: `screenshots/`.

## Architecture

```
JSON/CSV → validation → dependency graph → engines (greedy | CP-SAT)
        → independent validator → KPI engine → FastAPI → SQLite → React
```

```
scheduler/   models · validation · graph · priority_queue · engine ·
             cpsat · validator · metrics · ingestion · whatif · rolling ·
             db · server (API) · cli
tests/       pytest suite (~80 tests)
web/         React + Vite dashboard
data/        sample datasets
docs/        full documentation
screenshots/ application + social assets
social-media/ publication-ready posts
```

## Tech stack

Python 3.14 · pydantic · Google OR-Tools CP-SAT · FastAPI · SQLite ·
React 18 · Vite · pytest · Pillow (asset generation)

## API endpoints

`GET /health` · `GET /datasets` · `POST /solve` · `POST /whatif` ·
`GET /runs` · `GET /runs/{id}` · Swagger at `/docs`.
See `docs/API_REFERENCE.md`.

## Database

SQLite: `runs`, `assignments`, `unscheduled` tables with FK cascade,
transactional writes, JSON KPI/meta payloads. See `docs/DATABASE_DESIGN.md`.

## Installation

```bash
pip install ortools fastapi "uvicorn[standard]" pydantic pytest httpx pillow
cd web && npm install && npm run build && cd ..
```

## Running

```bash
py -m scheduler.server     # → http://127.0.0.1:8000
```

CLI (engine only): `py -m scheduler.cli --json data/sample.json`

## Testing

```bash
py -m pytest tests -q      # ~80 tests, all passing
```

Covers graph algorithms, both engines, all objectives, validator negative
cases, what-if ops, rolling horizon, API integration. See `docs/TESTING.md`.

## Benchmark results (measured, data/sample.json)

| engine | objective | status | runtime | scheduled | makespan |
|---|---|---|---|---|---|
| greedy | — | — | ~0.7 ms | 7/9 | 900 min |
| cpsat | min_makespan | OPTIMAL | ~60 ms | 7/9 | 780 min |
| cpsat | min_lateness | OPTIMAL | ~50 ms | 7/9 | 2160 min |
| cpsat | hybrid | OPTIMAL | ~30 ms | 7/9 | 780 min |

Full table: `docs/PERFORMANCE_BENCHMARKS.md`.

## Limitations

- Greedy is a heuristic — no optimality guarantee (by design; CP-SAT covers it)
- CP-SAT: single-resource tasks only (team tasks → greedy), no travel times,
  no sequence-dependent setups
- Travel matrix & team formation: greedy engine only
- Setup times are fixed per-task, not sequence-dependent
- Time-dependent penalty schedules: approximated via priority weights
- Integer-minute time model; tasks cannot split across days

## Future enhancements

Sequence-dependent setups · CP-SAT team formation · travel in CP-SAT ·
piecewise penalty functions · larger benchmark suites · decomposition
for very long horizons.

## License

MIT — see `LICENSE`.

## Documentation

`docs/` — OPTIMIZATION_MODEL · OBJECTIVES_AND_TUNING · API_REFERENCE ·
DATABASE_DESIGN · ADVANCED_EXTENSIONS · WHAT_IF_SCENARIOS ·
PERFORMANCE_BENCHMARKS · INDUSTRY_APPLICATIONS · DEPLOYMENT_AND_SETUP ·
plus Phase-1 docs (ARCHITECTURE, DATA_MODEL, DSA_CONCEPTS,
ALGORITHM_ANALYSIS, SCHEDULING_RULES, TESTING, BUSINESS_USE_CASES).
