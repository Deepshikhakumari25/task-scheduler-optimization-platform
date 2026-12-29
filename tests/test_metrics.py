from scheduler.engine import solve_greedy
from scheduler.metrics import compute_kpis
from scheduler.models import ScheduleResult
from conftest import make_input, make_resource, make_task


def test_kpi_counts():
    inp = make_input(
        tasks=[make_task("A", 60, deadline=700),
               make_task("B", 60, deadline=650),
               make_task("C", 60, deadline=None)],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    k = compute_kpis(inp, res)
    assert k.total_tasks == 3
    assert k.scheduled_tasks == 3
    assert k.unscheduled_tasks == 0
    assert k.makespan == max(a.end for a in res.assignments)
    assert k.utilization_hours == 3.0
    assert k.per_resource_workload_minutes["R1"] == 180
    # utilization vs available: 480-min window x 2 horizon days = 960 min
    assert abs(k.utilization_pct - 180 / 960 * 100) < 1e-6
    assert k.cost_total is None


def test_kpi_late_tasks():
    inp = make_input(
        tasks=[make_task("A", 400, deadline=600, priority=1),
               make_task("B", 400, deadline=700, priority=0)],
        resources=[make_resource("R1")],
        horizon=2880,
    )
    res = solve_greedy(inp)
    k = compute_kpis(inp, res)
    # two 400-min tasks can't both fit day0 window (480) -> B goes day1,
    # finishing ~ day1+ -> definitely late vs deadline 700
    assert k.late_tasks >= 1
    assert k.total_lateness > 0
    assert k.average_lateness == k.total_lateness / k.scheduled_tasks


def test_kpi_unscheduled_and_partial():
    inp = make_input(
        tasks=[make_task("A", 470, release_time=2400), make_task("B", 30)],
        resources=[make_resource("R1")],
        horizon=2880,
    )
    res = solve_greedy(inp)
    k = compute_kpis(inp, res)
    assert k.scheduled_tasks == 1
    assert k.unscheduled_tasks == 1
    assert k.on_time_pct == 100.0  # single scheduled task, no deadline


def test_kpi_empty_schedule():
    res = ScheduleResult(assignments=[], unscheduled=[], engine="x")
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    k = compute_kpis(inp, res)
    assert k.scheduled_tasks == 0
    assert k.makespan == 0
    assert k.on_time_pct == 0.0
