# Optimization Model (CP-SAT)

`scheduler/cpsat.py` implements a constraint-programming model using
Google OR-Tools CP-SAT.

## Variables

For each task `i` and each skill-compatible resource `r`:

| variable | domain | meaning |
|---|---|---|
| `x[i,r]` | bool | task `i` assigned to resource `r` (optional interval presence) |
| `bs[i,r]` | int `[0, horizon-occupied]` | busy-interval start = task_start − setup_time |
| `be[i,r]` | int | busy-interval end = task end |
| `z[i,r,w]` | bool | task occupies window `w` on resource `r` |
| `sched[i]` / `uns[i]` | bool | scheduled / unscheduled (exactly one) |
| `gstart[i]`, `gend[i]` | int | global task start/end (channeled from chosen resource) |
| `late[i]` | int ≥ 0 | lateness vs deadline |
| `makespan` | int | max `gend` |
| `ot[r,d]` | int ≥ 0 | overtime minutes (only when enabled) |

`occupied = setup_time + duration`; the task's *work* interval is the last
`duration` minutes of the busy interval, so
`gstart = bs + setup_time`, `gend = be`.

## Constraints

1. **Assignment:** `sum_r x[i,r] = sched[i]`; `sched + uns = 1`.
2. **Non-overlap:** `AddNoOverlap` over all optional intervals per resource.
3. **Windows:** free windows are precomputed per (resource, day) as the
   shift window minus `availability` blocks, minus `days_off`, clipped to
   horizon, and filtered to length ≥ `occupied`. `sum_w z[i,r,w] = x[i,r]`
   and `z ⇒ bs ≥ w.start ∧ be ≤ w.end` — a task occupies exactly one
   window, so it can never span days or breaks.
4. **Daily capacity:** per (resource, day),
   `sum_i occupied_i · (Σ z[i,r,w∈day]) ≤ max_hours_per_day·60`
   (hard cap, or soft `ot` penalty when overtime is enabled).
5. **Dependencies:** `sched[i] ≤ sched[j]` and
   `gstart[i] ≥ gend[j]` enforced when both scheduled — an unscheduled
   prerequisite forces the dependent unscheduled.
6. **Release/horizon:** `gstart ≥ release_time` (when scheduled);
   windows already bound everything to `[0, horizon]`.
7. **Frozen assignments:** `x`, `bs` fixed to the preserved values —
   invalid frozen placements correctly yield INFEASIBLE.
8. **Unscheduled penalty:** large constant per unscheduled task ensures
   the optimizer prefers feasible schedules; impossible tasks still report
   unscheduled honestly.

## Solver parameters (`CPSATOptions`)

`objective`, `time_limit_seconds`, `workers`, `late_weight`,
`makespan_weight`, `overtime_weight`, `warm_start`, `log_search`.
Float weights are scaled ×1000 to integer coefficients (CP-SAT requires
integers). `warm_start` feeds a *validated* greedy solution via
`AddHint` — hints are suggestions, not constraints.

## Statuses

`OPTIMAL` / `FEASIBLE` → schedule extracted and independently validated.
`INFEASIBLE` / `MODEL_INVALID` / `UNKNOWN` → **no schedule extracted**;
all tasks reported unscheduled with the solver status as reason.
FEASIBLE is never reported as OPTIMAL.
