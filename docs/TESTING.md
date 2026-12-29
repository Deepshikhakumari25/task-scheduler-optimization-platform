# Testing

## Running

```bash
py -m pytest tests -q          # all tests
py -m pytest tests -q --cov=scheduler   # with coverage
```

## Suite layout (53 tests)

| file               | covers                                                        |
|--------------------|---------------------------------------------------------------|
| test_graph.py      | topo order, determinism, cycles, self-loops, indegree, all validation cross-checks |
| test_engine.py     | priority queue ordering, basic scheduling, dependencies, skills, release times, multi-day, horizon, capacity, availability, failed-dependency propagation, diamond DAG, determinism, KPI smoke |
| test_validator.py  | every independent check: duplicates, unknown IDs, duration mismatch, skills, dependency violations, overlaps, shift/availability/horizon/release/capacity violations, missing tasks |
| test_metrics.py    | KPI counts, lateness math, utilization vs. available hours, empty schedule |
| test_ingestion.py  | JSON + CSV loading, skill/dependency parsing, validation errors |

## Negative coverage

Tests deliberately include infeasible inputs: cyclic dependencies, unknown
dependencies, duplicate IDs, unsatisfiable skills, over-long durations,
exhausted capacity, impossible release times, and hand-crafted invalid
schedules for the validator.

## Fixtures

`tests/conftest.py` provides `make_task`, `make_resource`, `make_input`
helpers so tests declare scenarios declaratively.

## Sample data used by tests and CLI

- `data/sample.json` — 9-task IT sprint, 4 resources, 2-day horizon.
- `data/csv_sample/` — field-service dataset in CSV form.

## What is NOT yet covered (Phase 2 backlog)

API/integration tests, CP-SAT solver tests, scenario/what-if tests,
performance benchmarks at scale.
