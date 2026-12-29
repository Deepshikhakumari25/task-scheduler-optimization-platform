"""KPI / evaluation engine.

All KPI math lives here, independent of scheduling algorithms. Given a
``SchedulingInput`` and a ``ScheduleResult`` it computes schedule quality
metrics, including utilization measured against actual available working
hours (shift windows clipped by horizon, minus availability blocks and
``days_off``).

Phase 2 notes:
- Team tasks produce one Assignment per member; time-based KPIs
  (lateness, on-time) are counted once per task, while resource workload
  counts every member's busy minutes (including setup time).
"""

from __future__ import annotations

from .models import (
    MINUTES_PER_DAY,
    ScheduleKPIs,
    ScheduleResult,
    SchedulingInput,
)


def _available_minutes_per_resource(inp: SchedulingInput):
    """Yield (resource_id, available_minutes) over the horizon."""
    horizon = inp.config.horizon
    last_day = (horizon - 1) // MINUTES_PER_DAY
    out = {}
    for r in inp.resources:
        total = 0
        off = set(r.days_off)
        for day in range(last_day + 1):
            if day in off:
                continue
            ws = day * MINUTES_PER_DAY + r.shift_start
            we = min(day * MINUTES_PER_DAY + r.shift_end, horizon)
            if we <= ws:
                continue
            blocked = 0
            for bs, be in r.availability:
                lo, hi = max(bs, ws), min(be, we)
                if hi > lo:
                    blocked += hi - lo
            win = we - ws - blocked
            if r.max_hours_per_day is not None:
                win = min(win, r.max_hours_per_day * 60.0)
            total += max(0, win)
        out[r.resource_id] = total
    return out


def compute_kpis(inp: SchedulingInput, result: ScheduleResult) -> ScheduleKPIs:
    tasks = {t.task_id: t for t in inp.tasks}
    total = len(inp.tasks)

    # time-based metrics: one entry per unique scheduled task
    seen_tasks: set[str] = set()
    on_time = 0
    late = 0
    total_lateness = 0
    makespan = 0
    workload: dict[str, int] = {}
    cost_total = 0.0
    cost_seen = False

    for a in result.assignments:
        t = tasks.get(a.task_id)
        if t is None:
            continue
        makespan = max(makespan, a.end)
        busy = (a.end - a.start) + t.setup_time
        workload[a.resource_id] = workload.get(a.resource_id, 0) + busy
        if a.task_id in seen_tasks:
            continue
        seen_tasks.add(a.task_id)
        if t.cost is not None:
            cost_total += t.cost
            cost_seen = True
        if t.deadline is not None:
            lateness = max(0, a.end - t.deadline)
            total_lateness += lateness
            if lateness > 0:
                late += 1
            else:
                on_time += 1
        else:
            on_time += 1  # no deadline -> counts as on-time

    scheduled_tasks = len(seen_tasks)
    unscheduled = len(result.unscheduled)
    denom = scheduled_tasks if scheduled_tasks else 1

    available = _available_minutes_per_resource(inp)
    total_available = sum(available.values())
    total_workload = sum(workload.values())

    per_res_util = {}
    for rid, avail in available.items():
        load = workload.get(rid, 0)
        per_res_util[rid] = (load / avail * 100.0) if avail > 0 else 0.0

    return ScheduleKPIs(
        total_tasks=total,
        scheduled_tasks=scheduled_tasks,
        unscheduled_tasks=unscheduled,
        on_time_tasks=on_time,
        late_tasks=late,
        on_time_pct=(on_time / denom * 100.0) if total else 0.0,
        total_lateness=total_lateness,
        average_lateness=(total_lateness / denom) if scheduled_tasks else 0.0,
        makespan=makespan,
        utilization_hours=total_workload / 60.0,
        utilization_pct=(total_workload / total_available * 100.0)
        if total_available > 0 else 0.0,
        cost_total=cost_total if cost_seen else None,
        per_resource_utilization=per_res_util,
        per_resource_workload_minutes=workload,
    )
