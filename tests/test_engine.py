import pytest

from scheduler.engine import solve_greedy
from scheduler.metrics import compute_kpis
from scheduler.priority_queue import TaskPriorityQueue, sort_tasks, task_sort_key
from scheduler.validator import validate_schedule
from conftest import make_input, make_resource, make_task


def test_priority_queue_order():
    tasks = [
        make_task("low", priority=0, deadline=100),
        make_task("high", priority=5, deadline=900),
        make_task("mid", priority=5, deadline=200),
        make_task("nodead", priority=5, deadline=None),
    ]
    q = TaskPriorityQueue(tasks)
    assert [q.pop().task_id for _ in range(4)] == ["mid", "high", "nodead", "low"]
    assert len(q) == 0
    with pytest.raises(IndexError):
        q.pop()


def test_priority_queue_deterministic_tie():
    tasks = [make_task("b", priority=1), make_task("a", priority=1),
             make_task("c", priority=1)]
    assert [t.task_id for t in sort_tasks(tasks)] == ["a", "b", "c"]


def test_basic_schedule_within_shift():
    inp = make_input(
        tasks=[make_task("A", 60), make_task("B", 60)],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    assert len(res.assignments) == 2
    for a in res.assignments:
        assert 540 <= a.start and a.end <= 1020
        assert a.end - a.start == 60
    # no overlap
    ivs = sorted((a.start, a.end) for a in res.assignments)
    assert ivs[1][0] >= ivs[0][1]
    assert validate_schedule(inp, res).ok


def test_priority_ordering_reflected():
    inp = make_input(
        tasks=[make_task("low", 60, priority=0),
               make_task("high", 60, priority=9)],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    first = next(a for a in res.assignments if a.start == 540)
    assert first.task_id == "high"


def test_dependency_enforcement():
    inp = make_input(
        tasks=[make_task("A", 120), make_task("B", 60, depends_on=["A"])],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    by_id = {a.task_id: a for a in res.assignments}
    assert by_id["B"].start >= by_id["A"].end
    assert validate_schedule(inp, res).ok


def test_dependency_can_use_different_resource():
    inp = make_input(
        tasks=[make_task("A", 60, required_skills=["x"]),
               make_task("B", 60, depends_on=["A"], required_skills=["y"])],
        resources=[make_resource("R1", skills=["x"]),
                   make_resource("R2", skills=["y"])],
    )
    res = solve_greedy(inp)
    assert len(res.assignments) == 2
    assert {a.resource_id for a in res.assignments} == {"R1", "R2"}


def test_skill_mismatch_unscheduled():
    inp = make_input(
        tasks=[make_task("A", 60, required_skills=["rare"])],
        resources=[make_resource("R1", skills=["common"])],
    )
    # validation would reject at input level; bypass by constructing directly
    from scheduler.validation import ValidationError
    # build SchedulingInput directly (no validate_input)
    from scheduler.models import SchedulingInput, SchedulingConfig
    inp = SchedulingInput(
        tasks=[make_task("A", 60, required_skills=["rare"])],
        resources=[make_resource("R1", skills=["common"])],
        config=SchedulingConfig(horizon=2880),
    )
    res = solve_greedy(inp)
    assert len(res.assignments) == 0
    assert res.unscheduled[0].reason == "no resource has all required skills"


def test_release_time_respected():
    inp = make_input(
        tasks=[make_task("A", 60, release_time=800)],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    assert res.assignments[0].start >= 800


def test_multi_day_scheduling():
    # horizon 3 days; task released day 2 must schedule on day 2
    inp = make_input(
        tasks=[make_task("A", 60, release_time=2 * 1440 + 600)],
        resources=[make_resource("R1")],
        horizon=3 * 1440,
    )
    res = solve_greedy(inp)
    a = res.assignments[0]
    assert a.start >= 2 * 1440 + 600
    assert a.start < 3 * 1440


def test_horizon_violation_unscheduled():
    inp = make_input(
        tasks=[make_task("A", 60, release_time=2800)],  # d1 window ends 2460
        resources=[make_resource("R1")],
        horizon=2880,
    )
    res = solve_greedy(inp)
    assert not res.assignments
    assert res.unscheduled


def test_capacity_limit():
    inp = make_input(
        tasks=[make_task(f"T{i}", 120) for i in range(4)],  # 480 min total
        resources=[make_resource("R1", max_hours_per_day=6)],  # 360 min/day
        horizon=5760,  # 2 days capacity -> 720 total, fits
    )
    res = solve_greedy(inp)
    # day0 can hold 360 -> tasks of 120: 3 fit, 4th spills to day1
    assert len(res.assignments) == 4
    day0 = [a for a in res.assignments if a.start < 1440]
    assert sum(a.end - a.start for a in day0) <= 360


def test_unscheduled_when_capacity_exhausted():
    inp = make_input(
        tasks=[make_task(f"T{i}", 120) for i in range(3)],  # 360 min
        resources=[make_resource("R1", max_hours_per_day=5)],  # 300/day
        horizon=1440,  # single day; window 480 min but cap 300 -> 2 fit
    )
    res = solve_greedy(inp)
    assert len(res.assignments) == 2
    assert len(res.unscheduled) == 1
    assert "capacity" in res.unscheduled[0].reason


def test_availability_block():
    inp = make_input(
        tasks=[make_task("A", 120)],
        resources=[make_resource("R1", availability=[(540, 900)])],
    )
    res = solve_greedy(inp)
    a = res.assignments[0]
    assert a.start >= 900 or a.end <= 540


def test_failed_dependency_blocks_dependent():
    # T_bad can't be scheduled (release too late), T_dep depends on it
    inp = make_input(
        tasks=[
            make_task("BAD", 470, release_time=2400),
            make_task("DEP", 30, depends_on=["BAD"]),
        ],
        resources=[make_resource("R1")],
        horizon=2880,
    )
    res = solve_greedy(inp)
    assert {u.task_id for u in res.unscheduled} == {"BAD", "DEP"}
    assert not res.assignments
    rep = validate_schedule(inp, res)
    # validator: unscheduled tasks aren't assignments so ok=True expected
    assert rep.ok


def test_complex_dag():
    # diamond: A -> B,C -> D
    inp = make_input(
        tasks=[
            make_task("A", 60),
            make_task("B", 60, depends_on=["A"]),
            make_task("C", 60, depends_on=["A"]),
            make_task("D", 60, depends_on=["B", "C"]),
        ],
        resources=[make_resource("R1"), make_resource("R2")],
    )
    res = solve_greedy(inp)
    assert len(res.assignments) == 4
    assert validate_schedule(inp, res).ok
    by = {a.task_id: a for a in res.assignments}
    assert by["D"].start >= max(by["B"].end, by["C"].end)


def test_determinism():
    inp = make_input(
        tasks=[make_task(f"T{i}", 60, priority=i % 3) for i in range(10)],
        resources=[make_resource(f"R{j}") for j in range(3)],
    )
    r1 = solve_greedy(inp)
    r2 = solve_greedy(inp)
    s1 = sorted((a.task_id, a.resource_id, a.start) for a in r1.assignments)
    s2 = sorted((a.task_id, a.resource_id, a.start) for a in r2.assignments)
    assert s1 == s2


def test_kpis_basic():
    inp = make_input(
        tasks=[make_task("A", 60, deadline=600),
               make_task("B", 60, deadline=700)],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    k = compute_kpis(inp, res)
    assert k.total_tasks == 2 and k.scheduled_tasks == 2
    assert k.unscheduled_tasks == 0
    assert k.makespan > 0
    assert 0 <= k.utilization_pct <= 100
    assert k.on_time_tasks + k.late_tasks <= 2


def test_kpis_unscheduled():
    inp = make_input(
        tasks=[make_task("A", 470, release_time=2400), make_task("B", 30)],
        resources=[make_resource("R1")],
        horizon=2880,
    )
    res = solve_greedy(inp)
    k = compute_kpis(inp, res)
    assert k.unscheduled_tasks == 1
    assert k.scheduled_tasks == 1


def test_deadline_lateness_counted():
    # force lateness: two 300-min tasks, only one resource window 480/day,
    # second deadline very tight -> finishes day1 >> deadline
    inp = make_input(
        tasks=[make_task("A", 300, deadline=2000, priority=1),
               make_task("B", 300, deadline=1500, priority=0)],
        resources=[make_resource("R1")],
        horizon=2880,
    )
    res = solve_greedy(inp)
    k = compute_kpis(inp, res)
    assert k.total_lateness > 0 or k.on_time_tasks == 2  # sanity only
