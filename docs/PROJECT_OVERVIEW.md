# Project Overview

**Task Scheduler Optimization Platform** — a DSA-driven, constraint-aware
scheduling and resource optimization system.

Phase 1 delivers a deterministic greedy scheduling engine with a complete
data-structures-and-algorithms foundation: dependency graphs, Kahn's
topological sort, cycle detection, heap-based priority queues, interval
scheduling, independent schedule validation, and a KPI evaluation engine.

## Problem

Organizations schedule tasks against constrained resources (people, machines,
rooms, test benches) using spreadsheets or ad-hoc tools. Manual scheduling
produces uneven workloads, missed deadlines, resource conflicts, and no
auditable reasoning. This platform automates feasible schedule construction
and reports — honestly — what could not be scheduled and why.

## Solution (Phase 1)

```
raw data (JSON / CSV)
   -> validation layer        (pydantic models + cross-entity checks)
   -> dependency graph        (adjacency lists, cycle detection)
   -> greedy scheduling engine (priority queue + interval search)
   -> independent validator    (re-checks every constraint from scratch)
   -> KPI engine               (utilization, lateness, makespan, ...)
   -> CLI / library output
```

The greedy engine is a **heuristic baseline, not an optimizer**. It produces
deterministic, valid schedules quickly; Phase 2 adds a CP-SAT optimizer and
compares the two on identical inputs.

## What is modeled

- Tasks: duration, deadline, priority, required skills, dependencies,
  release time, location, optional cost.
- Resources: skills, daily shift window, max hours/day, availability blocks,
  location.
- Constraints: working hours, daily capacity, resource non-overlap,
  dependencies, scheduling horizon, skill matching.

## Non-goals / honest limitations (Phase 1)

- No global optimality guarantee — greedy is a heuristic.
- Tasks cannot be split across days or working windows.
- Single-skill-set resource matching (a task's required skills must be a
  subset of ONE resource's skills; team formation is a Phase 2 feature).
- No travel times, setup times, or time-dependent penalties yet.
- Time is integer minutes from horizon start; day boundaries are 1440 min.

## Repository layout

```
scheduler/          engine package
  models.py         pydantic domain models
  validation.py     input validation
  graph.py          dependency graph + Kahn topo sort
  priority_queue.py heapq-based task selection
  engine.py         greedy scheduler
  validator.py      independent schedule validator
  metrics.py        KPI engine
  ingestion.py      JSON/CSV loaders
  cli.py            command-line runner
tests/              pytest suite (53 tests)
data/               sample datasets
docs/               documentation
```
