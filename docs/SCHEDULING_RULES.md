# Scheduling Rules

All rules are enforced by the engine and independently re-verified by
`scheduler/validator.py`. A schedule is only reported valid if the
independent validator passes.

## Hard constraints

1. **Duration integrity** — `end - start == task.duration`; tasks are never
   split or stretched.
2. **Release time** — `start >= task.release_time`.
3. **Deadline** — soft constraint. Lateness is measured and reported via
   KPIs; a late task is still scheduled if a feasible slot exists.
4. **Dependencies** — a task may start only at/after the *end* of every
   task in `depends_on`. If a prerequisite is unscheduled, all transitive
   dependents become unscheduled.
5. **Skills** — `task.required_skills ⊆ resource.skills` for the assigned
   resource. Phase 1 requires one resource to cover all skills.
6. **Working hours** — each assignment lies entirely inside one daily
   window `[d*1440 + shift_start, d*1440 + shift_end)` of its resource.
   Tasks never span midnight or multiple days.
7. **Daily capacity** — sum of assigned minutes per resource per day
   `<= max_hours_per_day * 60` (when set).
8. **Availability** — assignments may not overlap `resource.availability`
   intervals (leave, downtime, holidays-as-blocks).
9. **Non-overlap** — a resource runs at most one task at a time.
10. **Horizon** — `end <= config.horizon`.

## Soft objectives (Phase 1 policy)

- Task selection order: priority desc, deadline asc, task_id asc.
- Resource choice: configurable — `least_loaded` (default, spreads work),
  `earliest_finish`, or `resource_id`.

## Unscheduled reasons (observed strings)

- `no resource has all required skills`
- `dependency unscheduled: <ids>`
- `earliest feasible start exceeds scheduling horizon`
- `insufficient daily capacity on compatible resources`
- `no feasible slot within working hours/availability/horizon`
- `not reachable in dependency order` (defensive; cycles are rejected earlier)

## Infeasibility is reported, not hidden

When constraints conflict the engine schedules what it can and lists the
rest with reasons. KPIs (`late_tasks`, `unscheduled_tasks`,
`total_lateness`) quantify the shortfall. The platform never claims every
task will be on time.
