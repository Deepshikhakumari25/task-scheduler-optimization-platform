import pytest

from scheduler.models import (
    Resource,
    SchedulingConfig,
    SchedulingInput,
    Task,
)


def make_task(tid, duration=60, **kw):
    return Task(task_id=tid, duration=duration, **kw)


def make_resource(rid, skills=None, shift=(540, 1020), **kw):
    return Resource(
        resource_id=rid,
        skills=skills or [],
        shift_start=shift[0],
        shift_end=shift[1],
        **kw,
    )


def make_input(tasks, resources, horizon=2880, **cfg):
    return SchedulingInput(
        tasks=tasks,
        resources=resources,
        config=SchedulingConfig(horizon=horizon, **cfg),
    )


@pytest.fixture
def simple_input():
    return make_input(
        tasks=[make_task("A", 60), make_task("B", 90)],
        resources=[make_resource("R1")],
    )
