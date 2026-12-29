# Algorithm Analysis

## Greedy scheduling algorithm

```
input:  validated SchedulingInput (tasks, resources, config)
build:  dependency graph; remaining_deps[t] = |depends_on(t)|
ready:  min-heap of indegree-0 tasks keyed (-priority, deadline, id)
while ready not empty:
    t = ready.pop()
    if any dep of t failed:        mark t unscheduled; release dependents
    earliest = max(t.release, max end of scheduled deps)
    C = {(r, s, e) : r skill-compatible, [s,e) feasible for t on r}
    if C empty:                    mark t unscheduled (with reason)
    else: (r,s,e) = argmin policy-key(C); commit; release dependents
```

### Correctness properties (what greedy DOES guarantee)

- **Validity:** every committed assignment respects release time,
  dependencies, skills, shift windows, daily capacity, availability, and
  non-overlap — and every result is re-checked by the independent
  validator.
- **Completeness of attempt:** every task is either scheduled or reported
  unscheduled with a reason; dependents of failed tasks are explicitly
  marked.
- **Determinism:** identical input produces identical output.

### What greedy does NOT guarantee

- **Optimality.** Priority order + earliest-slot choice can produce
  schedules a smarter algorithm would beat (e.g. reserving a scarce
  specialist for a later critical task). Phase 2 CP-SAT addresses this.
- **Maximum scheduled count.** A feasible schedule may exist even when
  greedy reports unscheduled tasks.

### Complexity

Let T = tasks, R = resources, D = horizon days, B = bookings per resource.

- Graph build + Kahn-style release: O(T + E).
- Each task evaluation scans compatible resources; per resource the slot
  search is O(days_scanned * (B + blocks)). Worst case O(T * R * D * B).
- Commit: O(log B) insert.
- Overall: roughly O(T·R·D·B) — fine for hundreds of tasks/resources;
  profiling and interval-index caching are Phase 2 concerns.

### Tie-breaking (determinism)

- Task order: `(-priority, deadline or +inf, task_id)`.
- Resource order (default `least_loaded`): `(total_load, end, resource_id)`;
  alternatives: `earliest_finish` -> `(end, load, id)`;
  `resource_id` -> `(id, start, end)`.

## Why greedy first

It is fast, deterministic, explainable, and produces valid schedules that
(a) serve users who need an answer now and (b) provide warm-start hints
for the CP-SAT solver in Phase 2.
