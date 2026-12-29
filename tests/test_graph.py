import pytest

from scheduler.graph import DependencyGraph
from scheduler.models import Task
from scheduler.validation import ValidationError, validate_input
from conftest import make_input, make_resource, make_task


def test_topological_order_linear():
    g = DependencyGraph.from_tasks([
        make_task("A", depends_on=["B"]),
        make_task("B", depends_on=["C"]),
        make_task("C"),
    ])
    order = g.topological_order()
    assert order.index("C") < order.index("B") < order.index("A")


def test_topological_order_deterministic():
    tasks = [make_task(t) for t in ["D", "C", "B", "A"]]
    g1 = DependencyGraph.from_tasks(tasks)
    g2 = DependencyGraph.from_tasks(list(reversed(tasks)))
    assert g1.topological_order() == g2.topological_order() == ["A", "B", "C", "D"]


def test_independent_tasks():
    g = DependencyGraph.from_tasks([make_task("X"), make_task("Y")])
    assert set(g.topological_order()) == {"X", "Y"}


def test_cycle_detection():
    g = DependencyGraph.from_tasks([
        make_task("A", depends_on=["B"]),
        make_task("B", depends_on=["A"]),
    ])
    assert g.has_cycle()
    cyc = g.find_cycle_nodes()
    assert cyc is not None and {"A", "B"} <= cyc
    with pytest.raises(ValueError, match="cycle"):
        g.topological_order()


def test_self_cycle():
    g = DependencyGraph.from_tasks([make_task("A", depends_on=["A"])])
    assert g.has_cycle()


def test_indegree_and_neighbors():
    g = DependencyGraph.from_tasks([
        make_task("A", depends_on=["B", "C"]),
        make_task("B"), make_task("C"),
    ])
    assert g.indegree("A") == 2
    assert set(g.predecessors("A")) == {"B", "C"}
    assert set(g.successors("B")) == {"A"}
    assert g.all_indegrees()["A"] == 2


def test_validation_rejects_cycle():
    inp = make_input(
        tasks=[make_task("A", depends_on=["B"]), make_task("B", depends_on=["A"])],
        resources=[make_resource("R1")],
    )
    from scheduler.validation import validate_input
    with pytest.raises(ValidationError):
        validate_input(inp)


def test_validation_unknown_dependency():
    inp = make_input(
        tasks=[make_task("A", depends_on=["NOPE"])],
        resources=[make_resource("R1")],
    )
    with pytest.raises(ValidationError, match="unknown dependency"):
        validate_input(inp)


def test_validation_duplicate_ids():
    inp = make_input(
        tasks=[make_task("A"), make_task("A")],
        resources=[make_resource("R1")],
    )
    with pytest.raises(ValidationError, match="duplicate task_id"):
        validate_input(inp)


def test_validation_unsatisfiable_skill():
    inp = make_input(
        tasks=[make_task("A", required_skills=["unobtainium"])],
        resources=[make_resource("R1", skills=["x"])],
    )
    with pytest.raises(ValidationError, match="not provided"):
        validate_input(inp)


def test_validation_bad_shift():
    with pytest.raises(Exception):
        make_resource("R1", shift=(100, 50))


def test_validation_duration_exceeds_shift():
    inp = make_input(
        tasks=[make_task("A", duration=1000)],
        resources=[make_resource("R1")],  # 480-min window
    )
    with pytest.raises(ValidationError, match="exceeds the longest"):
        validate_input(inp)
