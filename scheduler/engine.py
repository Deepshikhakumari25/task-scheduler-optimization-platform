"""Greedy scheduling engine (Phase 1 baseline + Phase 2 extensions).

Phase 2 additions:
- ``days_off``: whole-day resource unavailability.
- ``setup_time``: fixed per-task setup consumed on the resource before the
  task's work interval (sequence-dependent setups are NOT modeled).
- ``travel``: location-to-location travel matrix between consecutive tasks
  on the same resource (greedy only).
- ``skill_groups``: multi-skill TEAM formation — each group covered by a
  distinct resource sharing the same work interval (greedy only).
- ``freeze``: pre-committed assignments preserved verbatim
  (rolling-horizon re-optimization).

Booking model: a task occupying [start, end) on a resource actually blocks
the resource over [start - setup_time, end). All capacity/day accounting
uses that busy interval.

Guarantees / non-guarantees
---------------------------
- Deterministic: same input -> same output.
- NOT globally optimal. It is a heuristic baseline compared against CP-SAT.
"""

from __future__ import annotations

from bisect import bisect_right, insort
from collections import defaultdict
from itertools import product

from .graph import DependencyGraph
from .models import (
    MINUTES_PER_DAY,
    Assignment,
    Resource,
    ScheduleResult,
    SchedulingInput,
    Task,
    UnscheduledTask,
)
from .priority_queue import TaskPriorityQueue

INF = float("inf")
MAX_TEAM_COMBOS = 400


class _ResourceState:
    """Mutable per-resource booking state used during a single solve."""

    __slots__ = ("resource", "booked", "day_load")

    def __init__(self, resource: Resource):
        self.resource = resource
        # sorted list of (busy_start, busy_end, location_key); non-overlapping
        self.booked: list[tuple[int, int, str]] = []
        self.day_load: dict[int, float] = defaultdict(float)

    @property
    def total_load(self) -> float:
        return sum(self.day_load.values())


def _busy_interval(task: Task, start: int, end: int) -> tuple[int, int]:
    return start - task.setup_time, end


class GreedyScheduler:
    """Deterministic greedy scheduler."""

    def __init__(self, scheduling_input: SchedulingInput):
        self.inp = scheduling_input
        self.tasks: dict[str, Task] = {t.task_id: t for t in scheduling_input.tasks}
        self.resources: dict[str, Resource] = {
            r.resource_id: r for r in scheduling_input.resources
        }
        self.graph = DependencyGraph.from_tasks(scheduling_input.tasks)
        self._states: dict[str, _ResourceState] = {
            rid: _ResourceState(r) for rid, r in self.resources.items()
        }
        self._assignments: list[Assignment] = []
        self._unscheduled: list[UnscheduledTask] = []
        self._frozen_ids: set[str] = set()
        self._failed_ids: set[str] = set()

    # ------------------------------------------------------------------ public
    def solve(self) -> ScheduleResult:
        self._apply_frozen()

        frozen_end = {a.task_id: a.end for a in self._assignments}
        remaining_deps: dict[str, int] = {}
        dep_ready: dict[str, int] = {}
        schedulable: list[Task] = []
        for tid, t in self.tasks.items():
            if tid in self._frozen_ids:
                continue
            deps_open = [d for d in t.depends_on if d not in self._frozen_ids]
            remaining_deps[tid] = len(deps_open)
            dep_ready[tid] = max(
                [frozen_end[d] for d in t.depends_on if d in frozen_end]
                or [0]
            )
            schedulable.append(t)

        ready = TaskPriorityQueue(t for t in schedulable
                                  if remaining_deps[t.task_id] == 0)

        while ready:
            task = ready.pop()
            tid = task.task_id

            bad_deps = [d for d in task.depends_on if d in self._failed_ids]
            if bad_deps:
                self._fail(tid, "dependency unscheduled: "
                                + ", ".join(sorted(bad_deps)))
                self._release_dependents(tid, dep_ready, remaining_deps,
                                         ready)
                continue

            earliest = max(task.release_time, dep_ready.get(tid, 0))
            if task.needs_team:
                placement = self._find_team_placement(task, earliest)
                if placement is None:
                    self._fail(tid, self._team_failure_reason(task, earliest))
                    self._release_dependents(tid, dep_ready, remaining_deps,
                                             ready)
                    continue
                members, start, end = placement
                for rid in members:
                    self._commit_member(task, rid, start, end)
            else:
                candidates = self._find_candidates(task, earliest)
                if not candidates:
                    self._fail(tid, self._failure_reason(task, earliest))
                    self._release_dependents(tid, dep_ready, remaining_deps,
                                             ready)
                    continue
                rid, start, end = self._choose(candidates)
                self._commit_member(task, rid, start, end)

            self._release_dependents(tid, dep_ready, remaining_deps, ready)

        scheduled_ids = {a.task_id for a in self._assignments}
        failed_ids = self._failed_ids | {u.task_id for u in self._unscheduled}
        for tid in self.tasks:
            if tid not in self._frozen_ids and tid not in scheduled_ids \
                    and tid not in failed_ids:
                self._fail(tid, "not reachable in dependency order")

        return ScheduleResult(
            assignments=list(self._assignments),
            unscheduled=list(self._unscheduled),
            engine="greedy",
            meta={
                "tasks_total": len(self.tasks),
                "tasks_scheduled": len(scheduled_ids - self._frozen_ids),
                "frozen_tasks": len(self._frozen_ids),
            },
        )

    # ------------------------------------------------------------- frozen I/O
    def _apply_frozen(self) -> None:
        """Pre-commit frozen assignments into resource state."""
        horizon = self.inp.config.horizon
        for tid, rid, start, end in self.inp.config.freeze.frozen_assignments:
            t = self.tasks.get(tid)
            r = self.resources.get(rid)
            if t is None or r is None:
                continue
            st = self._states[rid]
            bs, be = _busy_interval(t, start, end)
            insort(st.booked, (bs, be, t.location or ""))
            # charge busy minutes per actual day overlap
            d = bs // MINUTES_PER_DAY
            last = max(0, (be - 1) // MINUTES_PER_DAY)
            while d <= last:
                lo = max(bs, d * MINUTES_PER_DAY)
                hi = min(be, (d + 1) * MINUTES_PER_DAY, horizon)
                if hi > lo:
                    st.day_load[d] += hi - lo
                d += 1
            self._assignments.append(
                Assignment(task_id=tid, resource_id=rid, start=start, end=end)
            )
            self._frozen_ids.add(tid)

    # ------------------------------------------------------------- internals
    def _fail(self, tid: str, reason: str) -> None:
        self._failed_ids.add(tid)
        self._unscheduled.append(UnscheduledTask(task_id=tid, reason=reason))

    def _release_dependents(self, tid, dep_ready, remaining_deps, ready):
        end_time = next(
            (a.end for a in self._assignments if a.task_id == tid), INF
        )
        for dep_id in self.graph.successors(tid):
            if dep_id not in self.tasks or dep_id in self._frozen_ids:
                continue
            remaining_deps[dep_id] -= 1
            if end_time != INF:
                dep_ready[dep_id] = max(dep_ready.get(dep_id, 0), end_time)
            if remaining_deps[dep_id] == 0:
                ready.push(self.tasks[dep_id])

    # ------------------------------------------------- compatibility helpers
    def _compatible_resources(self, task: Task) -> list[Resource]:
        need = set(task.required_skills)
        return [r for r in self.inp.resources
                if need.issubset(set(r.skills))]

    def _group_candidates(self, group: list[str]) -> list[Resource]:
        need = set(group)
        return [r for r in self.inp.resources
                if need.issubset(set(r.skills))]

    def _capacity_minutes(self, r: Resource, day: int) -> float:
        """Remaining busy-minute capacity for resource r on day index."""
        if r.max_hours_per_day is None:
            return float("inf")
        if self.inp.config.overtime.allow_overtime:
            return float("inf")  # overtime permitted; penalized in objectives
        return r.max_hours_per_day * 60.0 \
            - self._states[r.resource_id].day_load.get(day, 0.0)

    def _day_is_working(self, r: Resource, day: int) -> bool:
        return day not in set(r.days_off)

    # ------------------------------------------------------- single resource
    def _find_candidates(self, task: Task, earliest: int):
        horizon = self.inp.config.horizon
        out = []
        for r in self._compatible_resources(task):
            p = self._earliest_on_resource(r, task, earliest)
            if p is not None and p[1] <= horizon:
                out.append((r.resource_id, p[0], p[1]))
        return out

    def _earliest_on_resource(self, r: Resource, task: Task, earliest: int):
        """Earliest feasible (task_start, task_end) on resource r, or None.

        Busy interval is [start - setup, end). Scans day windows in order;
        within each window scans gaps between blocked intervals (bookings +
        availability). Does not mutate state.
        """
        horizon = self.inp.config.horizon
        dur = task.duration
        setup = task.setup_time
        occupied = setup + dur
        first_day = max(0, earliest // MINUTES_PER_DAY)
        last_day = (horizon - 1) // MINUTES_PER_DAY

        for day in range(first_day, last_day + 1):
            if not self._day_is_working(r, day):
                continue
            day_base = day * MINUTES_PER_DAY
            ws = day_base + r.shift_start
            we = min(day_base + r.shift_end, horizon)
            if we - ws < occupied:
                continue

            st = self._states[r.resource_id]
            blocked = sorted(
                [(s, e) for s, e, _ in st.booked if e > ws and s < we]
                + [(s, e) for s, e in r.availability if e > ws and s < we]
            )

            # busy-start lower bound: os >= ws, os + occupied <= we,
            # task start s = os + setup >= earliest  ->  os >= earliest - setup
            os_cursor = max(ws, earliest - setup, 0)

            gaps = []
            cur = os_cursor
            for bs, be in blocked:
                if bs > cur:
                    gaps.append((cur, min(bs, we)))
                cur = max(cur, be)
            if cur < we:
                gaps.append((cur, we))

            for gap_s, gap_e in gaps:
                if gap_e - gap_s < occupied:
                    continue
                # travel-before: predecessor booking must end + travel <= start
                os_try = gap_s
                for _ in range(4):  # travel may push start forward a few hops
                    s = os_try + setup
                    if s + dur > gap_e:
                        break
                    lb = self._travel_lower_bound(st, task, s)
                    new_os = max(os_try, lb - setup)
                    if new_os == os_try:
                        break
                    os_try = new_os
                s = os_try + setup
                if s + dur <= gap_e and self._fits_in_gap(
                        task, r, st, day, s, gap_e):
                    return s, s + dur
        return None

    def _travel_lower_bound(self, st: _ResourceState, task: Task,
                            start: int) -> int:
        """Earliest allowed task start given travel from previous booking."""
        ends = [b[1] for b in st.booked]
        i = bisect_right(ends, start) - 1
        if i < 0:
            return 0
        bs, be, loc = st.booked[i]
        if be > start:
            return 0  # overlapping booking handled elsewhere
        return be + self.inp.config.travel.get(loc or None, task.location)

    def _fits_in_gap(self, task, r, st, day, start, gap_end) -> bool:
        """Validate candidate inside an already-free gap.

        gap contains no bookings/availability by construction; remaining
        checks: window bounds, capacity, travel-after to next booking.
        """
        end = start + task.duration
        os_ = start - task.setup_time
        day_base = day * MINUTES_PER_DAY
        if os_ < day_base + r.shift_start or end > day_base + r.shift_end:
            return False
        if end > self.inp.config.horizon:
            return False
        # travel-before: predecessor booking must end + travel <= start
        if start < self._travel_lower_bound(st, task, start):
            return False
        if self._capacity_minutes(r, day) < (end - os_):
            return False
        # travel-after: next booking must start >= end + travel(task->next)
        nxt = self._next_booking(st, end)
        if nxt is not None:
            bs, be, loc = nxt
            need = end + self.inp.config.travel.get(task.location,
                                                     loc or None)
            if bs < need:
                return False
        return True

    def _next_booking(self, st: _ResourceState, end: int):
        """First booking with busy_start >= end."""
        for bs, be, loc in st.booked:
            if bs >= end:
                return (bs, be, loc)
        return None

    # ---------------------------------------------------------------- choose
    def _choose(self, candidates):
        policy = self.inp.config.policy.resource_selection

        def key(c):
            rid, start, end = c
            load = self._states[rid].total_load
            if policy == "earliest_finish":
                return (end, load, rid)
            if policy == "resource_id":
                return (rid, start, end)
            return (load, end, rid)

        return min(candidates, key=key)

    # ---------------------------------------------------------------- commit
    def _commit_member(self, task: Task, rid: str, start: int,
                       end: int) -> None:
        st = self._states[rid]
        bs, be = _busy_interval(task, start, end)
        insort(st.booked, (bs, be, task.location or ""))
        day = bs // MINUTES_PER_DAY
        last = max(0, (be - 1) // MINUTES_PER_DAY)
        while day <= last:
            lo = max(bs, day * MINUTES_PER_DAY)
            hi = min(be, (day + 1) * MINUTES_PER_DAY,
                     self.inp.config.horizon)
            if hi > lo:
                st.day_load[day] += hi - lo
            day += 1
        self._assignments.append(
            Assignment(task_id=task.task_id, resource_id=rid,
                       start=start, end=end)
        )

    # ------------------------------------------------------------ team mode
    def _find_team_placement(self, task: Task, earliest: int):
        """Return (member_rids, start, end) for a skill_groups task.

        Each group must be covered by a DISTINCT resource; all members share
        the same work interval [start, end). Setup time is charged to every
        member's busy interval. Greedy-only feature.
        """
        groups = [g for g in task.skill_groups if g]
        if not groups:
            return None
        cand_lists = [self._group_candidates(g) for g in groups]
        if any(not c for c in cand_lists):
            return None
        order = sorted(range(len(groups)), key=lambda i: len(cand_lists[i]))
        cand_lists = [[r.resource_id for r in cand_lists[i]] for i in order]

        best = None
        combos = 0
        for combo in product(*cand_lists):
            combos += 1
            if combos > MAX_TEAM_COMBOS:
                break
            if len(set(combo)) != len(combo):
                continue
            starts = []
            ok = True
            for rid in combo:
                r = self.resources[rid]
                p = self._earliest_on_resource(r, task, earliest)
                if p is None:
                    ok = False
                    break
                starts.append(p[0])
            if not ok:
                continue
            s = max(starts)
            e = s + task.duration
            if all(self._fits_at(task, self.resources[rid],
                                 self._states[rid], s)
                   for rid in combo):
                load = sum(self._states[rid].total_load for rid in combo)
                key = (load, e, tuple(sorted(combo)))
                if best is None or key < best[0]:
                    best = (key, list(combo), s, e)
        if best is None:
            return None
        return best[1], best[2], best[3]

    def _fits_at(self, task, r, st, start) -> bool:
        """Check exact placement [start, start+dur) on resource r."""
        end = start + task.duration
        os_ = start - task.setup_time
        day = start // MINUTES_PER_DAY
        if not self._day_is_working(r, day):
            return False
        day_base = day * MINUTES_PER_DAY
        if os_ < day_base + r.shift_start or end > day_base + r.shift_end:
            return False
        if end > self.inp.config.horizon:
            return False
        if start < self._travel_lower_bound(st, task, start):
            return False
        if self._capacity_minutes(r, day) < (end - os_):
            return False
        for bs, be, _ in st.booked:
            if os_ < be and end > bs:
                return False
        for bs, be in r.availability:
            if os_ < be and end > bs:
                return False
        nxt = self._next_booking(st, end)
        if nxt is not None:
            bs, _, loc = nxt
            need = end + self.inp.config.travel.get(task.location,
                                                     loc or None)
            if bs < need:
                return False
        return True

    def _team_failure_reason(self, task: Task, earliest: int) -> str:
        for g in task.skill_groups:
            if not self._group_candidates(g):
                return f"no resource covers skill group {sorted(g)}"
        return "no feasible common slot for team within horizon"

    # ----------------------------------------------------------- diagnostics
    def _failure_reason(self, task: Task, earliest: int) -> str:
        compat = self._compatible_resources(task)
        if not compat:
            return "no resource has all required skills"
        horizon = self.inp.config.horizon
        if earliest >= horizon:
            return "earliest feasible start exceeds scheduling horizon"
        occ = task.setup_time + task.duration
        day = earliest // MINUTES_PER_DAY
        if not any(self._capacity_minutes(r, day) >= occ for r in compat):
            return "insufficient daily capacity on compatible resources"
        return "no feasible slot within working hours/availability/horizon"


def solve_greedy(scheduling_input: SchedulingInput) -> ScheduleResult:
    """Convenience entry point."""
    return GreedyScheduler(scheduling_input).solve()
