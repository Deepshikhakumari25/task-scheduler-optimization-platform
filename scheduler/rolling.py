"""Rolling-horizon re-optimization helpers.

When the schedule is recalculated mid-horizon (new tasks, delays, resource
absence), work that has already started or completed is frozen and only
the remainder is re-optimized.
"""

from __future__ import annotations

from .models import ScheduleResult, SchedulingInput


def freeze_started(result: ScheduleResult, now: int,
                   include_running: bool = True) -> list[tuple]:
    """Return frozen_assignments tuples for tasks started by ``now``.

    A task is frozen when ``start < now`` (completed or in-progress).
    With ``include_running=False`` only fully completed tasks
    (``end <= now``) are frozen.
    """
    frozen = []
    for a in result.assignments:
        if include_running:
            if a.start < now:
                frozen.append((a.task_id, a.resource_id, a.start, a.end))
        else:
            if a.end <= now:
                frozen.append((a.task_id, a.resource_id, a.start, a.end))
    return frozen


def with_frozen(inp: SchedulingInput, frozen: list[tuple]) -> SchedulingInput:
    """Return a NEW SchedulingInput with frozen assignments configured."""
    new = inp.model_copy(deep=True)
    new.config.freeze.frozen_assignments = list(frozen)
    return new


def reoptimize(inp: SchedulingInput, previous: ScheduleResult, now: int,
               solver):
    """Freeze started work from ``previous`` and re-solve ``inp``.

    ``solver`` is a callable (SchedulingInput) -> ScheduleResult.
    """
    frozen = freeze_started(previous, now)
    new_inp = with_frozen(inp, frozen)
    result = solver(new_inp)
    result.meta = {**result.meta, "frozen_tasks": len(frozen),
                   "reoptimization_now": now}
    return result
