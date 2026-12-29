# Advanced Extensions

Phase 2 extensions, what they do, where they're implemented, and honest
limitations.

## A. Resource calendars & PTO — IMPLEMENTED

- `Resource.availability`: absolute blocked intervals (PTO, breakdowns,
  breaks, holiday blocks) — enforced by greedy gap-scanning, CP-SAT window
  channeling, validator, and KPI availability math.
- `Resource.days_off`: whole-day unavailability (holidays, shutdowns) —
  skipped in window generation everywhere.
- Multiple working windows per day emerge naturally: availability blocks
  split the shift into free segments; CP-SAT creates one window per segment.
- Dataset: `data/advanced.json` (mach1 has an availability block + day off;
  techB has a midday block).

## B. Multi-skill tasks & team formation — IMPLEMENTED (greedy only)

- `Task.skill_groups`: list of skill groups; each group must be covered by
  a DISTINCT resource; all members share the same `[start, end)` interval.
- Greedy enumerates resource combinations (bounded at 400 combos, groups
  ordered by fewest candidates), picks the lowest-total-load feasible team.
- Emits one `Assignment` per member; validator checks group coverage,
  distinct resources, identical intervals.
- **CP-SAT limitation:** team tasks are reported unscheduled with reason
  "team task unsupported by cpsat" (surfaced in `meta.team_tasks_unsupported`).

## C. Setup times — IMPLEMENTED (fixed, not sequence-dependent)

- `Task.setup_time`: minutes consumed on the resource BEFORE the work
  interval; busy span = `[start − setup, end)`.
- Enforced in overlap/shift/capacity checks (busy interval), CP-SAT
  interval sizing, KPIs (workload includes setup), and the validator.
- **Limitation:** setup is a fixed per-task value. True
  sequence-dependent setup (changeover A→B ≠ B→A) is NOT modeled.

## D. Time-dependent penalties — PARTIAL

- Priority-weighted lateness in CP-SAT objectives
  (`config.priority_weights`, `late_weight`) approximates escalation:
  important tasks suffer larger lateness penalties.
- Full piecewise/time-window penalty schedules are not implemented.

## E. Travel time — IMPLEMENTED (greedy only)

- `config.travel`: location→location minute matrix.
- Greedy enforces: task start ≥ prev booking end + travel(prev_loc →
  task_loc), and next booking start ≥ task end + travel(task_loc → next_loc).
- **CP-SAT limitation:** not modeled (meta.travel_warning emitted when a
  matrix is present). Greedy is therefore the engine for field-service
  routing problems.

## F. Rolling-horizon re-optimization — IMPLEMENTED

- `config.freeze.frozen_assignments`: `(task_id, resource_id, start, end)`
  tuples preserved exactly while the rest is re-solved.
- `scheduler/rolling.py`: `freeze_started(result, now)` auto-freezes
  started/completed work; `reoptimize()` re-solves around it.
- Both engines honor frozen assignments (greedy pre-commits bookings; CP-SAT
  fixes variables — an infeasible freeze correctly yields INFEASIBLE).
- Use case: new task arrives at noon → freeze morning work → re-optimize
  the remainder.

## G. Overtime — IMPLEMENTED (optional, CP-SAT soft penalty)

- `config.overtime.allow_overtime` + `penalty_per_minute`: when enabled,
  daily capacity becomes soft with a linear penalty in hybrid objectives.
  Greedy treats overtime as unlimited capacity (documented heuristic).
