"""Independent schedule validator.

This module deliberately does NOT import the scheduling engine. It
re-derives every constraint from the raw ``SchedulingInput`` and checks a
``ScheduleResult`` against them, returning structured errors.

Phase 2 rules additionally enforced:
- ``setup_time``: the resource is busy over [start - setup, end); all
  overlap/shift/availability/capacity checks use that busy interval.
- ``skill_groups`` (team tasks): a team task must have exactly one
  assignment per group member — distinct resources, each covering its
  assigned group, all sharing the same [start, end).
- ``days_off``: no work may be booked on a resource's off days.

Checks
------
- duplicate assignments (same task+resource, or >1 member per group slot)
- unknown task / resource IDs
- duration consistency (end - start == task.duration)
- release time, horizon, invalid ranges
- skill mismatches / team group coverage
- dependency violations
- resource overlaps (busy intervals, pairwise per resource)
- shift window violations (busy interval inside one day's window)
- daily capacity violations
- availability + days_off violations
- missing / doubly-reported tasks
"""

from __future__ import annotations

from collections import defaultdict

from .models import (
    MINUTES_PER_DAY,
    Assignment,
    ScheduleResult,
    SchedulingInput,
    Task,
)


class ValidationReport:
    def __init__(self):
        self.errors: list[str] = []

    def add(self, msg: str) -> None:
        self.errors.append(msg)

    @property
    def ok(self) -> bool:
        return not self.errors

    def __bool__(self) -> bool:
        return self.ok


def _busy(a: Assignment, t: Task) -> tuple[int, int]:
    return a.start - t.setup_time, a.end


def validate_schedule(inp: SchedulingInput,
                      result: ScheduleResult) -> ValidationReport:
    rep = ValidationReport()
    tasks = {t.task_id: t for t in inp.tasks}
    resources = {r.resource_id: r for r in inp.resources}
    horizon = inp.config.horizon

    # group assignments by task
    by_task: dict[str, list[Assignment]] = defaultdict(list)
    for a in result.assignments:
        by_task[a.task_id].append(a)

    seen_pairs: set[tuple[str, str]] = set()
    per_resource: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    assignment_end: dict[str, int] = {}
    assignment_start: dict[str, int] = {}

    # ---- team structure checks -------------------------------------------
    for tid, assigns in by_task.items():
        t = tasks.get(tid)
        if t is None:
            continue
        if t.needs_team:
            if len(assigns) != len(t.skill_groups):
                rep.add(
                    f"team task {tid}: expected {len(t.skill_groups)} "
                    f"member assignments, found {len(assigns)}"
                )
            rids = [a.resource_id for a in assigns]
            if len(set(rids)) != len(rids):
                rep.add(f"team task {tid}: duplicate resource in team")
            starts = {a.start for a in assigns}
            ends = {a.end for a in assigns}
            if len(starts) > 1 or len(ends) > 1:
                rep.add(f"team task {tid}: members have different intervals")
            # each member must cover at least one whole group
            for a in assigns:
                r = resources.get(a.resource_id)
                if r is None:
                    continue
                covers = any(
                    set(g).issubset(set(r.skills)) for g in t.skill_groups
                )
                if not covers:
                    rep.add(
                        f"team task {tid}: resource {a.resource_id} covers "
                        "no complete skill group"
                    )
            # every group must be covered by some member
            for g in t.skill_groups:
                if not any(
                    set(g).issubset(set(resources[a.resource_id].skills))
                    for a in assigns
                    if a.resource_id in resources
                ):
                    rep.add(f"team task {tid}: skill group {sorted(g)} "
                            "not covered by any team member")
        else:
            if len(assigns) > 1:
                rep.add(f"task {tid}: {len(assigns)} assignments but task "
                        "is not a team task")

    # ---- per-assignment checks -------------------------------------------
    for a in result.assignments:
        pair = (a.task_id, a.resource_id)
        if pair in seen_pairs:
            rep.add(f"duplicate (task,resource) pair {pair}")
        seen_pairs.add(pair)

        t = tasks.get(a.task_id)
        if t is None:
            rep.add(f"assignment references unknown task {a.task_id}")
            continue
        r = resources.get(a.resource_id)
        if r is None:
            rep.add(f"assignment references unknown resource {a.resource_id}")
            continue

        if a.end <= a.start:
            rep.add(f"task {a.task_id}: invalid range [{a.start},{a.end})")
            continue
        if a.end - a.start != t.duration:
            rep.add(
                f"task {a.task_id}: scheduled duration {a.end - a.start} "
                f"!= required {t.duration}"
            )
        if a.start < t.release_time:
            rep.add(
                f"task {a.task_id}: starts at {a.start} before release "
                f"{t.release_time}"
            )
        if a.end > horizon:
            rep.add(
                f"task {a.task_id}: ends at {a.end} beyond horizon {horizon}"
            )

        bs, be = _busy(a, t)
        if bs < 0:
            rep.add(f"task {a.task_id}: setup pushes busy start before "
                    "horizon start")

        # single-resource skill check (non-team tasks)
        if not t.needs_team:
            missing = set(t.required_skills) - set(r.skills)
            if missing:
                rep.add(
                    f"task {a.task_id}: resource {r.resource_id} lacks "
                    f"skills {sorted(missing)}"
                )

        # busy interval must fit inside exactly one daily shift window
        day = a.start // MINUTES_PER_DAY
        ws = day * MINUTES_PER_DAY + r.shift_start
        we = day * MINUTES_PER_DAY + r.shift_end
        if bs < ws or be > we:
            rep.add(
                f"task {a.task_id}: busy interval [{bs},{be}) not inside "
                f"a single shift window [{ws},{we}) on {r.resource_id}"
            )
        if day in set(r.days_off):
            rep.add(f"task {a.task_id}: scheduled on resource "
                    f"{r.resource_id} days_off day {day}")

        for bsav, beav in r.availability:
            if bs < beav and be > bsav:
                rep.add(
                    f"task {a.task_id}: busy interval overlaps availability "
                    f"[{bsav},{beav}) on resource {r.resource_id}"
                )

        per_resource[r.resource_id].append((bs, be, a.task_id))
        if a.task_id not in assignment_end:
            assignment_end[a.task_id] = a.end
            assignment_start[a.task_id] = a.start

    # ---- missing / bookkeeping ---------------------------------------------
    assigned_ids = set(by_task)
    unscheduled_ids = {u.task_id for u in result.unscheduled}
    for tid in sorted(assigned_ids & unscheduled_ids):
        rep.add(f"task {tid} is both scheduled and marked unscheduled")
    for tid in sorted(set(tasks) - assigned_ids - unscheduled_ids):
        rep.add(f"task {tid} missing from schedule (neither assigned nor "
                "reported unscheduled)")
    for tid in sorted(unscheduled_ids - set(tasks)):
        rep.add(f"unscheduled entry references unknown task {tid}")

    # ---- dependency violations ---------------------------------------------
    for tid, a0 in ((tid, by_task[tid][0]) for tid in by_task):
        t = tasks.get(tid)
        if t is None:
            continue
        for dep in t.depends_on:
            dep_end = assignment_end.get(dep)
            if dep_end is None:
                if dep in tasks:
                    rep.add(
                        f"task {tid} scheduled but dependency {dep} "
                        "is not scheduled"
                    )
            elif assignment_start[tid] < dep_end:
                rep.add(
                    f"task {tid} starts at {assignment_start[tid]} before "
                    f"dependency {dep} ends at {dep_end}"
                )

    # ---- per-resource overlap & capacity ------------------------------------
    for rid, ivs in per_resource.items():
        r = resources[rid]
        ivs = sorted(ivs)
        for i in range(1, len(ivs)):
            if ivs[i][0] < ivs[i - 1][1]:
                rep.add(
                    f"resource {rid}: busy-interval overlap between "
                    f"{ivs[i-1][2]} and {ivs[i][2]}"
                )
        if r.max_hours_per_day is not None:
            cap = r.max_hours_per_day * 60.0
            per_day: dict[int, float] = defaultdict(float)
            for bs, be, _ in ivs:
                d = bs // MINUTES_PER_DAY
                while d * MINUTES_PER_DAY < be:
                    lo = max(bs, d * MINUTES_PER_DAY)
                    hi = min(be, (d + 1) * MINUTES_PER_DAY)
                    per_day[d] += hi - lo
                    d += 1
            for day, load in per_day.items():
                if load > cap + 1e-9:
                    rep.add(
                        f"resource {rid}: day {day} load {load:.0f} "
                        f"exceeds capacity {cap:.0f} minutes"
                    )

    return rep
