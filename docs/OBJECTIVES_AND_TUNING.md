# Objectives and Tuning

## Objectives (`CPSATOptions.objective` / API `objective`)

### A. `min_lateness`

Minimize `Σ w_i · late_i` where `late_i = max(0, end_i − deadline_i)`
(tasks without deadlines contribute 0). `w_i` comes from
`config.priority_weights` (lookup order: `str(priority)`, `"default"`,
`"*"`; fallback 1.0) multiplied by `late_weight`.

### B. `min_makespan`

Minimize the maximum task end time. Tends to pack work early and balance
load implicitly through non-overlap + windows.

### C. `hybrid` (default)

`late_weight·Σ w_i·late_i + makespan_weight·makespan
 + overtime_weight·penalty_per_minute·Σ ot[r,d]`

All coefficients are integers (float weights ×1000). The unscheduled-task
penalty (10⁷ per task) dominates all objectives, so maximizing scheduled
count is always the first priority.

### How weights affect results

- `late_weight` ↑ → optimizer sacrifices makespan/utilization to pull
  deadlines in.
- `makespan_weight` ↑ → compresses the schedule horizon.
- `priority_weights` (per priority level) → high-priority tasks get
  proportionally more lateness protection.
- `overtime_weight`/`penalty_per_minute` → only relevant with
  `overtime.allow_overtime=true`.

## Tuning knobs

| knob | effect |
|---|---|
| `time_limit_seconds` | solver cutoff; small instances solve to OPTIMAL in <1 s |
| `workers` | parallel search workers (4 default) |
| `warm_start` | greedy hint via `AddHint`; usually helps, never required |
| `log_search` | CP-SAT search progress log |

## Measured example (data/sample.json, 9 tasks / 4 resources / 2 days)

| objective | status | makespan | total lateness | runtime |
|---|---|---|---|---|
| greedy | — | 900 | 0 | ~0.7 ms |
| min_lateness | OPTIMAL | 2160 | 0 | ~50 ms |
| min_makespan | OPTIMAL | 780 | 0 | ~60 ms |
| hybrid | OPTIMAL | 780 | 0 | ~30 ms |

Note `min_lateness` spreads work to day 2 (makespan 2160) because pulling
all deadlines in mattered more than compactness — objectives genuinely
change the answer.
