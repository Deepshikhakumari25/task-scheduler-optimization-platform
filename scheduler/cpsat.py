"""Google OR-Tools CP-SAT optimization engine.

Model summary
-------------
- For every (task, compatible resource) pair: an OPTIONAL interval over the
  resource's BUSY span ``[busy_start, busy_end)`` where
  ``busy = setup_time + duration`` and the task's work interval is the last
  ``duration`` minutes (``task_start = busy_start + setup_time``,
  ``task_end = busy_end``).
- ``AddNoOverlap`` per resource forbids concurrent bookings.
- Each assigned task occupies exactly one precomputed free WINDOW
  (day x shift segment minus availability/days_off/horizon, large enough
  for the busy span) via channeling booleans ``z[i,r,w]``.
- Daily capacity ``max_hours_per_day`` is a linear constraint per
  (resource, day); overtime is a soft penalty when enabled.
- Dependencies: ``sched_i <= sched_j`` plus ``start_i >= end_j`` enforced
  when both are scheduled.
- Unscheduled tasks are explicit booleans; dependents of unscheduled tasks
  are forced unscheduled.
- Frozen assignments (rolling horizon) are fixed variables.

Limitations (documented, not hidden):
- Team tasks (``skill_groups``) are reported unscheduled — the CP-SAT model
  covers single-resource assignment only.
- Travel times and sequence-dependent setups are NOT modeled.
- The window/channeling formulation is pseudo-polynomial in horizon days;
  suitable for sprint-scale instances.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

from ortools.sat.python import cp_model

from .models import (
    MINUTES_PER_DAY,
    Assignment,
    ScheduleResult,
    SchedulingInput,
    Task,
    UnscheduledTask,
)


class Objective:
    MIN_LATENESS = "min_lateness"
    MIN_MAKESPAN = "min_makespan"
    HYBRID = "hybrid"
    ALL = (MIN_LATENESS, MIN_MAKESPAN, HYBRID)


@dataclass
class CPSATOptions:
    objective: str = Objective.HYBRID
    time_limit_seconds: float = 10.0
    workers: int = 4
    late_weight: float = 1.0
    makespan_weight: float = 1.0
    overtime_weight: float = 1.0
    warm_start: bool = True
    log_search: bool = False


@dataclass
class CPSATResult:
    result: ScheduleResult
    status: str  # OPTIMAL | FEASIBLE | INFEASIBLE | MODEL_INVALID | UNKNOWN
    runtime_seconds: float
    objective_value: Optional[float]
    best_bound: Optional[float]


def _windows_for_resource(r, horizon: int):
    """Free (day, seg_start, seg_end) windows for resource r.

    Each window is a maximal interval inside a working day where the
    resource is neither off (``days_off``), nor inside an ``availability``
    block, and inside the horizon.
    """
    out = []
    last_day = (horizon - 1) // MINUTES_PER_DAY
    off = set(r.days_off)
    for day in range(last_day + 1):
        if day in off:
            continue
        ws = day * MINUTES_PER_DAY + r.shift_start
        we = min(day * MINUTES_PER_DAY + r.shift_end, horizon)
        if we <= ws:
            continue
        blocked = sorted(
            (max(s, ws), min(e, we)) for s, e in r.availability
            if e > ws and s < we
        )
        cur = ws
        for bs, be in blocked:
            if bs > cur:
                out.append((day, cur, min(bs, we)))
            cur = max(cur, be)
        if cur < we:
            out.append((day, cur, we))
    return out


def _task_weight(t: Task, cfg) -> float:
    pw = cfg.priority_weights or {}
    for key in (str(t.priority), "default", "*"):
        if key in pw:
            return float(pw[key])
    return 1.0


class CPSATScheduler:
    def __init__(self, inp: SchedulingInput,
                 options: Optional[CPSATOptions] = None):
        self.inp = inp
        self.opt = options or CPSATOptions()
        self.tasks = {t.task_id: t for t in inp.tasks}
        self.resources = {r.resource_id: r for r in inp.resources}

    # ------------------------------------------------------------------ solve
    def solve(self, hint: Optional[ScheduleResult] = None) -> CPSATResult:
        t0 = time.perf_counter()
        model = cp_model.CpModel()
        horizon = self.inp.config.horizon
        cfg = self.inp.config

        task_list = list(self.inp.tasks)
        res_list = list(self.inp.resources)
        res_ids = [r.resource_id for r in res_list]

        compat = {
            t.task_id: [
                rid for rid in res_ids
                if set(t.required_skills).issubset(
                    set(self.resources[rid].skills))
            ]
            for t in task_list
        }
        r_windows = {
            rid: _windows_for_resource(self.resources[rid], horizon)
            for rid in res_ids
        }

        x: dict = {}
        bs: dict = {}
        be: dict = {}
        intervals: dict = {}
        z: dict = {}
        gstart: dict = {}
        gend: dict = {}
        sched: dict = {}
        late: dict = {}
        ot: dict = {}

        for t in task_list:
            tid = t.task_id
            occupied = t.setup_time + t.duration
            sched[tid] = model.NewBoolVar(f"sched_{tid}")
            uns = model.NewBoolVar(f"uns_{tid}")
            model.Add(sched[tid] + uns == 1)
            gstart[tid] = model.NewIntVar(0, horizon, f"gs_{tid}")
            gend[tid] = model.NewIntVar(0, horizon, f"ge_{tid}")
            model.Add(gstart[tid] == 0).OnlyEnforceIf(uns)
            model.Add(gend[tid] == 0).OnlyEnforceIf(uns)

            if t.deadline is not None:
                late[tid] = model.NewIntVar(0, horizon, f"late_{tid}")
                model.Add(late[tid] >= gend[tid] - t.deadline) \
                    .OnlyEnforceIf(sched[tid])
            else:
                late[tid] = model.NewIntVar(0, 0, f"late_{tid}")

            if t.needs_team or not compat[tid]:
                model.Add(uns == 1)
                continue

            xvars = []
            for rid in compat[tid]:
                r = self.resources[rid]
                xv = model.NewBoolVar(f"x_{tid}_{rid}")
                x[(tid, rid)] = xv
                xvars.append(xv)
                bsv = model.NewIntVar(0, horizon - occupied, f"bs_{tid}_{rid}")
                bev = model.NewIntVar(occupied, horizon, f"be_{tid}_{rid}")
                bs[(tid, rid)] = bsv
                be[(tid, rid)] = bev
                model.Add(bev == bsv + occupied)
                iv = model.NewOptionalIntervalVar(
                    bsv, occupied, bev, xv, f"iv_{tid}_{rid}")
                intervals[(tid, rid)] = iv

                zvars = []
                for wi, (day, ws_, we_) in enumerate(r_windows[rid]):
                    if we_ - ws_ < occupied:
                        continue
                    zv = model.NewBoolVar(f"z_{tid}_{rid}_{wi}")
                    z[(tid, rid, wi)] = zv
                    zvars.append(zv)
                    model.Add(bsv >= ws_).OnlyEnforceIf(zv)
                    model.Add(bev <= we_).OnlyEnforceIf(zv)
                if not zvars:
                    model.Add(xv == 0)
                else:
                    model.Add(sum(zvars) == xv)

                model.Add(gstart[tid] == bsv + t.setup_time) \
                    .OnlyEnforceIf(xv)
                model.Add(gend[tid] == bev).OnlyEnforceIf(xv)
            model.Add(sum(xvars) == sched[tid])

        # release times
        for t in task_list:
            if t.release_time > 0:
                model.Add(gstart[t.task_id] >= t.release_time) \
                    .OnlyEnforceIf(sched[t.task_id])

        # dependencies
        for t in task_list:
            for dep in t.depends_on:
                if dep not in sched:
                    continue
                model.Add(sched[t.task_id] <= sched[dep])
                model.Add(gstart[t.task_id] >= gend[dep]) \
                    .OnlyEnforceIf([sched[t.task_id], sched[dep]])

        # frozen assignments: fix variables exactly
        frozen_fixed: set[str] = set()
        for tid, rid, start, end in cfg.freeze.frozen_assignments:
            t = self.tasks.get(tid)
            r = self.resources.get(rid)
            if t is None or r is None or (tid, rid) not in x:
                continue
            model.Add(x[(tid, rid)] == 1)
            model.Add(bs[(tid, rid)] == start - t.setup_time)
            frozen_fixed.add(tid)

        # no-overlap + daily capacity + overtime per resource
        makespan = model.NewIntVar(0, horizon, "makespan")
        for r in res_list:
            rid = r.resource_id
            r_ivs = [intervals[(t.task_id, rid)]
                     for t in task_list if (t.task_id, rid) in intervals]
            if r_ivs:
                model.AddNoOverlap(r_ivs)
            cap = r.max_hours_per_day
            if cap is not None:
                cap_min = int(round(cap * 60))
                # group windows by day
                by_day: dict[int, list] = {}
                for wi, (day, _, _) in enumerate(r_windows[rid]):
                    by_day.setdefault(day, []).append(wi)
                for day, wis in by_day.items():
                    terms = []
                    for t in task_list:
                        tid = t.task_id
                        occ = t.setup_time + t.duration
                        zday = [z[(tid, rid, wi)] for wi in wis
                                if (tid, rid, wi) in z]
                        if zday:
                            terms.append((occ, zday))
                    if not terms:
                        continue
                    load = sum(occ * sum(zl) for occ, zl in terms)
                    if cfg.overtime.allow_overtime:
                        ov = model.NewIntVar(0, horizon, f"ot_{rid}_{day}")
                        ot[(rid, day)] = ov
                        model.Add(ov >= load - cap_min)
                    else:
                        model.Add(load <= cap_min)

        # makespan over scheduled end times (unscheduled gend == 0)
        model.AddMaxEquality(makespan, [gend[t.task_id] for t in task_list])

        # ------------------------------ objective -------------------------
        # CP-SAT requires integer coefficients; scale float weights x1000.
        SCALE = 1000

        def iw(v: float) -> int:
            return int(round(v * SCALE))

        late_terms = []
        for t in task_list:
            w = iw(_task_weight(t, cfg) * self.opt.late_weight)
            if w:
                late_terms.append(w * late[t.task_id])
        late_sum = sum(late_terms) if late_terms else 0
        ot_sum = sum(ot.values()) if ot else 0
        ot_coeff = iw(self.opt.overtime_weight
                      * cfg.overtime.penalty_per_minute)
        mk_coeff = iw(self.opt.makespan_weight)

        # Unscheduled tasks carry a large constant penalty so the solver
        # prefers feasible schedules; truly impossible tasks still report
        # unscheduled honestly.
        UNSCHED_PENALTY = 10_000_000
        unsched_penalty = UNSCHED_PENALTY * sum(
            1 - sched[t.task_id] for t in task_list)

        obj = self.opt.objective
        if obj == Objective.MIN_LATENESS:
            model.Minimize(late_sum + unsched_penalty)
        elif obj == Objective.MIN_MAKESPAN:
            model.Minimize(mk_coeff * makespan + unsched_penalty)
        else:  # hybrid
            model.Minimize(late_sum + mk_coeff * makespan
                           + ot_coeff * ot_sum + unsched_penalty)

        # ------------------------------ warm start -------------------------
        if self.opt.warm_start and hint is not None:
            self._apply_hint(model, hint, x, bs, z)

        # ------------------------------ solve -----------------------------
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.opt.time_limit_seconds
        solver.parameters.num_workers = self.opt.workers
        if self.opt.log_search:
            solver.parameters.log_search_progress = True

        status = solver.Solve(model)
        runtime = time.perf_counter() - t0
        status_name = solver.StatusName(status)

        result = ScheduleResult(assignments=[], unscheduled=[],
                                engine="cpsat", meta={})
        obj_val = None
        bound = None
        try:
            obj_val = solver.ObjectiveValue()
            bound = solver.BestObjectiveBound()
        except Exception:
            pass

        meta = {
            "solver_status": status_name,
            "objective": self.opt.objective,
            "time_limit": self.opt.time_limit_seconds,
            "workers": self.opt.workers,
            "frozen_tasks": len(frozen_fixed),
            "team_tasks_unsupported": sorted(
                t.task_id for t in task_list if t.needs_team),
            "travel_modeled": False,
        }
        if cfg.travel.times:
            meta["travel_warning"] = (
                "travel matrix present but NOT modeled by CP-SAT engine")

        if status_name in ("OPTIMAL", "FEASIBLE"):
            assigns = []
            for t in task_list:
                tid = t.task_id
                if solver.Value(sched[tid]) == 0:
                    continue
                for rid in compat[tid]:
                    if (tid, rid) in x and solver.Value(x[(tid, rid)]) == 1:
                        s = solver.Value(bs[(tid, rid)]) + t.setup_time
                        e = solver.Value(be[(tid, rid)])
                        assigns.append(Assignment(
                            task_id=tid, resource_id=rid, start=s, end=e))
                        break
            scheduled_ids = {a.task_id for a in assigns}
            for t in task_list:
                if t.task_id not in scheduled_ids:
                    reason = ("team task unsupported by cpsat"
                              if t.needs_team else
                              "no feasible assignment found by solver")
                    result.unscheduled.append(
                        UnscheduledTask(task_id=t.task_id, reason=reason))
            result.assignments = assigns
            result.meta = meta
            # report objective net of the constant unscheduled penalty
            n_uns = len(result.unscheduled)
            if obj_val is not None:
                obj_val = obj_val - UNSCHED_PENALTY * n_uns
            return CPSATResult(result, status_name, runtime, obj_val, bound)

        # INFEASIBLE / MODEL_INVALID / UNKNOWN -> nothing extracted
        for t in task_list:
            result.unscheduled.append(UnscheduledTask(
                task_id=t.task_id,
                reason=f"solver status {status_name}: no schedule produced"))
        result.meta = meta
        return CPSATResult(result, status_name, runtime, obj_val, bound)

    # ------------------------------------------------------------- hint I/O
    def _apply_hint(self, model, hint: ScheduleResult, x, bs, z) -> None:
        """Feed greedy assignments as solver hints (not constraints)."""
        for a in hint.assignments:
            t = self.tasks.get(a.task_id)
            if t is None or (a.task_id, a.resource_id) not in x:
                continue
            model.AddHint(x[(a.task_id, a.resource_id)], 1)
            model.AddHint(bs[(a.task_id, a.resource_id)],
                          a.start - t.setup_time)


def solve_cpsat(inp: SchedulingInput,
                options: Optional[CPSATOptions] = None,
                hint: Optional[ScheduleResult] = None) -> CPSATResult:
    """Convenience entry point."""
    return CPSATScheduler(inp, options).solve(hint)
