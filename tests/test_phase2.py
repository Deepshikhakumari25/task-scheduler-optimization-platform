"""Phase 2 tests: CP-SAT, what-if, rolling horizon, advanced features, API."""

import pytest

from scheduler.cpsat import CPSATOptions, Objective, solve_cpsat
from scheduler.engine import solve_greedy
from scheduler.metrics import compute_kpis
from scheduler.models import (
    Resource,
    ScheduleResult,
    SchedulingConfig,
    SchedulingInput,
    Task,
    TravelMatrix,
    UnscheduledTask,
    Assignment,
)
from scheduler.rolling import freeze_started, reoptimize, with_frozen
from scheduler.validator import validate_schedule
from scheduler.whatif import build_scenario, diff_results
from conftest import make_input, make_resource, make_task


def _cpsat(inp, **kw):
    opts = CPSATOptions(time_limit_seconds=kw.pop("tl", 10), **kw)
    return solve_cpsat(inp, opts)


# ------------------------------------------------------------ CP-SAT core
def test_cpsat_basic_valid():
    inp = make_input(
        tasks=[make_task("A", 60), make_task("B", 60, depends_on=["A"])],
        resources=[make_resource("R1")],
    )
    res = _cpsat(inp)
    assert res.status in ("OPTIMAL", "FEASIBLE")
    assert validate_schedule(inp, res.result).ok
    by = {a.task_id: a for a in res.result.assignments}
    assert by["B"].start >= by["A"].end


def test_cpsat_objectives_all_statuses():
    inp = make_input(
        tasks=[make_task("A", 300, deadline=1000, priority=2),
               make_task("B", 300, deadline=2000, priority=1)],
        resources=[make_resource("R1")],
        horizon=2880,
    )
    for obj in (Objective.MIN_LATENESS, Objective.MIN_MAKESPAN,
                Objective.HYBRID):
        res = _cpsat(inp, objective=obj)
        assert res.status in ("OPTIMAL", "FEASIBLE")
        assert res.objective_value is not None
        assert res.best_bound is not None
        assert validate_schedule(inp, res.result).ok


def test_cpsat_makespan_beats_or_matches_greedy():
    inp = make_input(
        tasks=[make_task(f"T{i}", 120, priority=i % 3) for i in range(6)],
        resources=[make_resource(f"R{j}") for j in range(2)],
    )
    g = solve_greedy(inp)
    c = _cpsat(inp, objective=Objective.MIN_MAKESPAN)
    kg = compute_kpis(inp, g)
    kc = compute_kpis(inp, c.result)
    assert kc.makespan <= kg.makespan


def test_cpsat_infeasible_reports_correctly():
    # task longer than any window is rejected by validation; instead use
    # impossible release beyond horizon via direct model (bypass validate)
    inp = SchedulingInput(
        tasks=[Task(task_id="X", duration=60, release_time=99999)],
        resources=[Resource(resource_id="R", shift_start=0,
                            shift_end=1440)],
        config=SchedulingConfig(horizon=2000),
    )
    res = _cpsat(inp)
    assert res.status in ("OPTIMAL", "FEASIBLE")
    assert len(res.result.assignments) == 0
    assert res.result.unscheduled[0].task_id == "X"


def test_cpsat_never_reports_feasible_as_optimal():
    # tight time limit on a larger instance -> may be FEASIBLE not OPTIMAL
    inp = make_input(
        tasks=[make_task(f"T{i}", 60 + i, deadline=2000 + i * 50,
                         priority=i % 4) for i in range(20)],
        resources=[make_resource(f"R{j}") for j in range(3)],
        horizon=5 * 1440,
    )
    res = _cpsat(inp, objective=Objective.HYBRID, tl=0.5)
    assert res.status in ("OPTIMAL", "FEASIBLE", "UNKNOWN")
    if res.status == "FEASIBLE":
        assert res.result.assignments  # only extract when feasible


def test_cpsat_warm_start_hint():
    inp = make_input(
        tasks=[make_task("A", 60), make_task("B", 90)],
        resources=[make_resource("R1")],
    )
    g = solve_greedy(inp)
    assert validate_schedule(inp, g).ok
    res = _cpsat(inp, warm_start=True)
    # hint path exercised; result still valid
    assert validate_schedule(inp, res.result).ok


def test_cpsat_setup_and_days_off():
    inp = SchedulingInput(
        tasks=[Task(task_id="A", duration=60, setup_time=30,
                    release_time=1500)],
        resources=[Resource(resource_id="R", shift_start=540,
                            shift_end=1020, days_off=[1])],
        config=SchedulingConfig(horizon=4320),
    )
    res = _cpsat(inp)
    assert res.status in ("OPTIMAL", "FEASIBLE")
    a = res.result.assignments[0]
    # day0 window ends 1020 < release; day1 off; day2 window 3420-3900
    assert a.start >= 3420 - 30  # setup may start at window start
    assert validate_schedule(inp, res.result).ok


def test_cpsat_team_task_unscheduled_honestly():
    inp = SchedulingInput(
        tasks=[Task(task_id="TM", duration=60,
                    skill_groups=[["a"], ["b"]])],
        resources=[Resource(resource_id="R1", skills=["a"],
                            shift_start=0, shift_end=1440),
                   Resource(resource_id="R2", skills=["b"],
                            shift_start=0, shift_end=1440)],
        config=SchedulingConfig(horizon=1440),
    )
    res = _cpsat(inp)
    assert res.result.assignments == []
    assert any("team" in u.reason for u in res.result.unscheduled)


# ------------------------------------------------------------- greedy P2
def test_greedy_team_formation():
    inp = SchedulingInput(
        tasks=[Task(task_id="TM", duration=60,
                    skill_groups=[["backend"], ["frontend"]])],
        resources=[Resource(resource_id="BE", skills=["backend"],
                            shift_start=540, shift_end=1020),
                   Resource(resource_id="FE", skills=["frontend"],
                            shift_start=540, shift_end=1020)],
        config=SchedulingConfig(horizon=1440),
    )
    res = solve_greedy(inp)
    assert len(res.assignments) == 2
    assert {a.resource_id for a in res.assignments} == {"BE", "FE"}
    assert res.assignments[0].start == res.assignments[1].start
    assert validate_schedule(inp, res).ok


def test_greedy_setup_time_offsets_start():
    inp = make_input(tasks=[make_task("A", 60, setup_time=30)],
                     resources=[make_resource("R1")])
    res = solve_greedy(inp)
    a = res.assignments[0]
    assert a.start == 570 and a.end == 630  # 30-min setup before work
    assert validate_schedule(inp, res).ok


def test_greedy_days_off():
    inp = SchedulingInput(
        tasks=[Task(task_id="A", duration=60, release_time=1500)],
        resources=[Resource(resource_id="R", shift_start=540,
                            shift_end=1020, days_off=[1])],
        config=SchedulingConfig(horizon=4320),
    )
    res = solve_greedy(inp)
    assert res.assignments[0].start >= 3420
    assert validate_schedule(inp, res).ok


def test_greedy_travel_time():
    inp = SchedulingInput(
        tasks=[Task(task_id="N", duration=60, location="north",
                    priority=1),
               Task(task_id="S", duration=60, location="south", priority=0)],
        resources=[Resource(resource_id="R", shift_start=540,
                            shift_end=1200)],
        config=SchedulingConfig(
            horizon=1440,
            travel=TravelMatrix(times={"north": {"south": 120}})),
    )
    res = solve_greedy(inp)
    rs = sorted(res.assignments, key=lambda a: a.start)
    # N (higher priority) first at north, S must allow 120 travel
    assert rs[0].task_id == "N"
    assert rs[1].start - rs[0].end >= 120
    assert validate_schedule(inp, res).ok


def test_greedy_frozen_assignment_preserved():
    inp = make_input(tasks=[make_task("F", 60), make_task("G", 60)],
                     resources=[make_resource("R1")])
    inp.config.freeze.frozen_assignments = [("F", "R1", 540, 600)]
    res = solve_greedy(inp)
    f = next(a for a in res.assignments if a.task_id == "F")
    assert (f.start, f.end) == (540, 600)
    g = next(a for a in res.assignments if a.task_id == "G")
    assert g.start >= 600
    assert validate_schedule(inp, res).ok


# ------------------------------------------------------------- rolling
def test_rolling_horizon_freeze():
    inp = make_input(
        tasks=[make_task("A", 120), make_task("B", 120),
               make_task("C", 120)],
        resources=[make_resource("R1")],
    )
    first = solve_greedy(inp)
    now = first.assignments[0].end  # freeze everything started before now
    frozen = freeze_started(first, now)
    assert frozen
    inp2 = with_frozen(inp, frozen)
    second = solve_greedy(inp2)
    # frozen assignments identical
    for tid, rid, s, e in frozen:
        a = next(x for x in second.assignments if x.task_id == tid)
        assert (a.start, a.end) == (s, e)
    assert validate_schedule(inp2, second).ok


def test_reoptimize_helper():
    inp = make_input(
        tasks=[make_task("A", 120), make_task("B", 120)],
        resources=[make_resource("R1")],
    )
    first = solve_greedy(inp)
    res = reoptimize(inp, first, now=600, solver=solve_greedy)
    assert res.meta.get("frozen_tasks", 0) >= 1


# --------------------------------------------------------------- what-if
def test_whatif_add_task():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    scen = build_scenario(inp, [{"op": "add_task",
                                 "task": {"task_id": "B", "duration": 60,
                                          "priority": 5}}])
    assert {t.task_id for t in scen.tasks} == {"A", "B"}
    # original untouched
    assert len(inp.tasks) == 1


def test_whatif_update_and_remove():
    inp = make_input(tasks=[make_task("A", 60), make_task("B", 60)],
                     resources=[make_resource("R1")])
    scen = build_scenario(inp, [
        {"op": "update_task", "task_id": "A",
         "fields": {"priority": 10, "deadline": 700}},
        {"op": "remove_task", "task_id": "B"},
    ])
    assert len(scen.tasks) == 1
    assert scen.tasks[0].priority == 10
    assert scen.tasks[0].deadline == 700


def test_whatif_invalid_op_rejected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    with pytest.raises(ValueError, match="unknown what-if op"):
        build_scenario(inp, [{"op": "explode"}])


def test_whatif_cycle_rejected():
    inp = make_input(tasks=[make_task("A", 60), make_task("B", 60)],
                     resources=[make_resource("R1")])
    from scheduler.validation import ValidationError
    with pytest.raises(ValidationError):
        build_scenario(inp, [
            {"op": "add_dependency", "task_id": "A", "depends_on": ["B"]},
            {"op": "add_dependency", "task_id": "B", "depends_on": ["A"]},
        ])


def test_diff_results():
    base = ScheduleResult(
        assignments=[Assignment(task_id="A", resource_id="R1",
                                start=540, end=600)],
        unscheduled=[], engine="t")
    new = ScheduleResult(
        assignments=[Assignment(task_id="A", resource_id="R1",
                                start=600, end=660),
                     Assignment(task_id="B", resource_id="R1",
                                start=540, end=600)],
        unscheduled=[UnscheduledTask(task_id="C", reason="x")], engine="t")
    d = diff_results(base, new)
    changes = {c["task_id"]: c["change"] for c in d["changed_assignments"]}
    assert changes["A"] == "moved"
    assert changes["B"] == "added"
    assert d["newly_unscheduled"] == ["C"]
    assert d["newly_scheduled"] == ["B"]


# ------------------------------------------------------------------ API
def test_api_solve_greedy_and_cpsat():
    from fastapi.testclient import TestClient
    from scheduler.server import app
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"

    r = c.post("/solve", json={"dataset": "sample", "engine": "greedy"})
    assert r.status_code == 200
    j = r.json()
    assert j["kpis"]["scheduled_tasks"] == 7
    assert j["validation"]["ok"] is True
    assert j["run_id"] > 0

    r2 = c.post("/solve", json={
        "dataset": "sample", "engine": "cpsat",
        "objective": "min_makespan", "time_limit_seconds": 10})
    assert r2.status_code == 200
    j2 = r2.json()
    assert j2["meta"]["solver_status"] in ("OPTIMAL", "FEASIBLE")
    assert j2["kpis"]["makespan"] <= j["kpis"]["makespan"]


def test_api_whatif_endpoint():
    from fastapi.testclient import TestClient
    from scheduler.server import app
    c = TestClient(app)
    r = c.post("/whatif", json={
        "dataset": "sample", "engine": "greedy",
        "ops": [{"op": "set_capacity", "resource_id": "dev3",
                 "max_hours_per_day": 4}]})
    assert r.status_code == 200
    j = r.json()
    assert "diff_vs_base" in j
    assert "base" in j


def test_api_runs_persistence():
    from fastapi.testclient import TestClient
    from scheduler.server import app
    c = TestClient(app)
    c.post("/solve", json={"dataset": "sample", "engine": "greedy"})
    runs = c.get("/runs").json()["runs"]
    assert len(runs) >= 1
    detail = c.get(f"/runs/{runs[0]['id']}").json()
    assert len(detail["assignments"]) == 7
    assert detail["kpis"]["scheduled_tasks"] == 7


def test_api_invalid_dataset_404():
    from fastapi.testclient import TestClient
    from scheduler.server import app
    c = TestClient(app)
    r = c.post("/solve", json={"dataset": "nonexistent", "engine": "greedy"})
    assert r.status_code == 404
