from scheduler.engine import solve_greedy
from scheduler.models import Assignment, ScheduleResult, UnscheduledTask
from scheduler.validator import validate_schedule
from conftest import make_input, make_resource, make_task


def _res(assignments, unscheduled=()):
    return ScheduleResult(
        assignments=[Assignment(**a) for a in assignments],
        unscheduled=[UnscheduledTask(**u) for u in unscheduled],
        engine="test",
    )


def test_valid_schedule_passes():
    inp = make_input(
        tasks=[make_task("A", 60), make_task("B", 60, depends_on=["A"])],
        resources=[make_resource("R1")],
    )
    res = solve_greedy(inp)
    assert validate_schedule(inp, res).ok


def test_duplicate_assignment_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    res = _res([
        dict(task_id="A", resource_id="R1", start=540, end=600),
        dict(task_id="A", resource_id="R1", start=600, end=660),
    ])
    rep = validate_schedule(inp, res)
    assert not rep.ok
    assert any("duplicate" in e for e in rep.errors)


def test_unknown_task_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    res = _res([dict(task_id="GHOST", resource_id="R1", start=540, end=600)])
    rep = validate_schedule(inp, res)
    assert any("unknown task" in e for e in rep.errors)


def test_unknown_resource_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    res = _res([dict(task_id="A", resource_id="GHOST", start=540, end=600)])
    rep = validate_schedule(inp, res)
    assert any("unknown resource" in e for e in rep.errors)


def test_duration_mismatch_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    res = _res([dict(task_id="A", resource_id="R1", start=540, end=700)])
    rep = validate_schedule(inp, res)
    assert any("scheduled duration" in e for e in rep.errors)


def test_skill_mismatch_detected():
    inp = make_input(tasks=[make_task("A", 60, required_skills=["x"])],
                     resources=[make_resource("R1", skills=["y"])])
    res = _res([dict(task_id="A", resource_id="R1", start=540, end=600)])
    rep = validate_schedule(inp, res)
    assert any("lacks skills" in e for e in rep.errors)


def test_dependency_violation_detected():
    # B depends on A but starts before A ends
    inp = make_input(
        tasks=[make_task("A", 120), make_task("B", 60, depends_on=["A"])],
        resources=[make_resource("R1")],
    )
    res = _res([
        dict(task_id="A", resource_id="R1", start=540, end=660),
        dict(task_id="B", resource_id="R1", start=600, end=660),  # overlap + early
    ])
    rep = validate_schedule(inp, res)
    assert any("before" in e and "dependency" in e for e in rep.errors)
    assert any("overlap" in e for e in rep.errors)


def test_overlap_detected():
    inp = make_input(tasks=[make_task("A", 60), make_task("B", 60)],
                     resources=[make_resource("R1")])
    res = _res([
        dict(task_id="A", resource_id="R1", start=540, end=600),
        dict(task_id="B", resource_id="R1", start=570, end=630),
    ])
    rep = validate_schedule(inp, res)
    assert any("overlap" in e for e in rep.errors)


def test_shift_violation_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1", shift=(540, 600))])
    res = _res([dict(task_id="A", resource_id="R1", start=560, end=620)])
    rep = validate_schedule(inp, res)
    assert any("shift window" in e for e in rep.errors)


def test_availability_violation_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1", availability=[(540, 700)])])
    res = _res([dict(task_id="A", resource_id="R1", start=660, end=720)])
    rep = validate_schedule(inp, res)
    assert any("availability" in e for e in rep.errors)


def test_horizon_violation_detected():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")], horizon=1000)
    res = _res([dict(task_id="A", resource_id="R1", start=990, end=1050)])
    rep = validate_schedule(inp, res)
    assert any("horizon" in e for e in rep.errors)


def test_missing_task_reported():
    inp = make_input(tasks=[make_task("A", 60), make_task("B", 60)],
                     resources=[make_resource("R1")])
    res = _res([dict(task_id="A", resource_id="R1", start=540, end=600)])
    rep = validate_schedule(inp, res)
    assert any("missing from schedule" in e for e in rep.errors)


def test_capacity_violation_detected():
    inp = make_input(tasks=[make_task("A", 200), make_task("B", 200)],
                     resources=[make_resource("R1", max_hours_per_day=5)],
                     horizon=1440)
    # both on day0: 400 > 300 cap, but window 480 allows overlap-free placement
    res = _res([
        dict(task_id="A", resource_id="R1", start=540, end=740),
        dict(task_id="B", resource_id="R1", start=740, end=940),
    ])
    rep = validate_schedule(inp, res)
    assert any("exceeds" in e and "capacity" in e for e in rep.errors)


def test_release_time_violation_detected():
    inp = make_input(tasks=[make_task("A", 60, release_time=800)],
                     resources=[make_resource("R1")])
    res = _res([dict(task_id="A", resource_id="R1", start=600, end=660)])
    rep = validate_schedule(inp, res)
    assert any("release" in e for e in rep.errors)
