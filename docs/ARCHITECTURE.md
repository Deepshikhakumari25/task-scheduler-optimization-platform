# Architecture

Phase 1 is a layered Python package. Each layer has a single responsibility
and communicates through plain data models (`scheduler/models.py`).

```
┌─────────────────────────────────────────────────────────────┐
│ CLI (scheduler/cli.py)  /  library callers                  │
└──────────────────────────┬──────────────────────────────────┘
                           │ SchedulingInput
┌──────────────────────────▼──────────────────────────────────┐
│ Ingestion (ingestion.py)  JSON / CSV -> raw dict            │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│ Validation (validation.py)  models + cross-entity checks +  │
│                             cycle check via graph           │
└──────────────────────────┬──────────────────────────────────┘
                           │ validated SchedulingInput
┌──────────────────────────▼──────────────────────────────────┐
│ DSA core                                                    │
│   graph.py            adjacency lists, indegree, Kahn      │
│   priority_queue.py   heapq task ordering                  │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│ Greedy engine (engine.py)                                   │
│   ready-set PQ -> earliest feasible slot -> commit          │
└──────────────────────────┬──────────────────────────────────┘
                           │ ScheduleResult
┌──────────────────────────▼──────────────────────────────────┐
│ Independent validator (validator.py)  re-checks all rules   │
│ KPI engine (metrics.py)               quality metrics       │
└─────────────────────────────────────────────────────────────┘
```

## Module independence

- `engine.py` never calls `validator.py`; the validator re-derives windows,
  overlaps, and capacities from `SchedulingInput` independently.
- `metrics.py` consumes only `SchedulingInput` + `ScheduleResult` — it is
  algorithm-agnostic, so Phase 2 CP-SAT results feed the same KPI code.
- The validated `SchedulingInput` is the shared contract for every engine
  (greedy now, CP-SAT later) — no engine-specific input formats.

## State management in the greedy engine

Resource state (`_ResourceState`) is mutated **only on commit**. Candidate
evaluation (`_earliest_on_resource`) reads the current bookings and
availability without modifying them, so evaluating N resources leaves no
partial state.

## Time model

All times are integer minutes from horizon start (see `models.py` docstring).
A resource's working window on day `d` is
`[d*1440 + shift_start, d*1440 + shift_end)` clipped to the horizon.
