"""What-if scenario engine.

Applies a list of mutation operations to a ``SchedulingInput`` producing a
NEW input (the original is never mutated), re-solves, and diffs the two
``ScheduleResult`` objects plus their KPIs.

Supported ops (dicts with an ``op`` key):
    add_task        {task: {...}}
    update_task     {task_id, fields: {...}}
    remove_task     {task_id}
    add_resource    {resource: {...}}
    update_resource {resource_id, fields: {...}}
    remove_resource {resource_id}
    set_deadline    {task_id, deadline}
    set_priority    {task_id, priority}
    set_capacity    {resource_id, max_hours_per_day}
    add_block       {resource_id, start, end}          # availability
    add_days_off    {resource_id, days: [..]}
    extend_horizon  {horizon}
    add_dependency  {task_id, depends_on: [..]}
"""

from __future__ import annotations

import copy
from typing import Any, Callable, Optional

from .models import SchedulingInput, Task, Resource
from .validation import validate_input, ValidationError


def _apply_ops(inp: SchedulingInput, ops: list[dict]) -> SchedulingInput:
    """Return a NEW validated SchedulingInput with ops applied."""
    data = inp.model_dump(mode="json")
    # availability tuples -> lists already handled by pydantic
    for op in ops:
        kind = op.get("op")
        if kind == "add_task":
            data["tasks"].append(op["task"])
        elif kind == "update_task":
            for t in data["tasks"]:
                if t["task_id"] == op["task_id"]:
                    t.update(op.get("fields", {}))
                    break
        elif kind == "remove_task":
            data["tasks"] = [t for t in data["tasks"]
                             if t["task_id"] != op["task_id"]]
        elif kind == "add_resource":
            data["resources"].append(op["resource"])
        elif kind == "update_resource":
            for r in data["resources"]:
                if r["resource_id"] == op["resource_id"]:
                    r.update(op.get("fields", {}))
                    break
        elif kind == "remove_resource":
            data["resources"] = [r for r in data["resources"]
                                 if r["resource_id"] != op["resource_id"]]
        elif kind == "set_deadline":
            for t in data["tasks"]:
                if t["task_id"] == op["task_id"]:
                    t["deadline"] = op["deadline"]
        elif kind == "set_priority":
            for t in data["tasks"]:
                if t["task_id"] == op["task_id"]:
                    t["priority"] = op["priority"]
        elif kind == "set_capacity":
            for r in data["resources"]:
                if r["resource_id"] == op["resource_id"]:
                    r["max_hours_per_day"] = op["max_hours_per_day"]
        elif kind == "add_block":
            for r in data["resources"]:
                if r["resource_id"] == op["resource_id"]:
                    avail = r.setdefault("availability", [])
                    avail.append([op["start"], op["end"]])
        elif kind == "add_days_off":
            for r in data["resources"]:
                if r["resource_id"] == op["resource_id"]:
                    days = r.setdefault("days_off", [])
                    days.extend(op["days"])
        elif kind == "extend_horizon":
            data["config"]["horizon"] = op["horizon"]
        elif kind == "add_dependency":
            for t in data["tasks"]:
                if t["task_id"] == op["task_id"]:
                    deps = t.setdefault("depends_on", [])
                    deps.extend(op.get("depends_on", []))
        else:
            raise ValueError(f"unknown what-if op: {kind}")
    return validate_input(data)


def build_scenario(inp: SchedulingInput, ops: list[dict]) -> SchedulingInput:
    """Public API: apply ops -> new validated input. Original untouched."""
    return _apply_ops(inp, ops)


# ------------------------------------------------------------------ diffing
def diff_results(base_result, new_result,
                 base_kpis=None, new_kpis=None) -> dict[str, Any]:
    """Compare two schedule results.

    Returns a dict with changed/added/removed assignments, newly late and
    newly unscheduled tasks, and KPI deltas.
    """
    def key(a):
        return (a.task_id, a.resource_id)

    base_map = {key(a): a for a in base_result.assignments}
    new_map = {key(a): a for a in new_result.assignments}

    changed = []
    for k, na in new_map.items():
        ba = base_map.get(k)
        if ba is None:
            changed.append({"task_id": k[0], "resource_id": k[1],
                            "change": "added",
                            "start": na.start, "end": na.end})
        elif ba.start != na.start or ba.end != na.end:
            changed.append({"task_id": k[0], "resource_id": k[1],
                            "change": "moved",
                            "from": [ba.start, ba.end],
                            "to": [na.start, na.end]})
    for k, ba in base_map.items():
        if k not in new_map:
            changed.append({"task_id": k[0], "resource_id": k[1],
                            "change": "removed",
                            "from": [ba.start, ba.end]})

    base_uns = {u.task_id: u.reason for u in base_result.unscheduled}
    new_uns = {u.task_id: u.reason for u in new_result.unscheduled}
    newly_unscheduled = sorted(set(new_uns) - set(base_uns))
    newly_scheduled = sorted(
        {a.task_id for a in new_result.assignments}
        - {a.task_id for a in base_result.assignments})

    kpi_delta = None
    if base_kpis is not None and new_kpis is not None:
        kpi_delta = {
            name: getattr(new_kpis, name) - getattr(base_kpis, name)
            for name in type(new_kpis).model_fields
            if isinstance(getattr(new_kpis, name), (int, float))
            and not isinstance(getattr(new_kpis, name), bool)
        }

    return {
        "changed_assignments": changed,
        "newly_unscheduled": newly_unscheduled,
        "newly_scheduled": newly_scheduled,
        "still_unscheduled": sorted(set(new_uns) & set(base_uns)),
        "kpi_delta": kpi_delta,
    }


def compare_scenarios(base_result, new_result,
                      base_kpis=None, new_kpis=None) -> dict[str, Any]:
    """Alias kept for API clarity."""
    return diff_results(base_result, new_result, base_kpis, new_kpis)
