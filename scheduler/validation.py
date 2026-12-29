"""Input validation layer.

Validates a raw SchedulingInput dict (or loaded data) into a
``SchedulingInput`` model, performing cross-entity checks that pydantic
cannot express on single models:

- unique task / resource IDs
- dependency references exist
- required skills are satisfiable by at least one resource
- deadlines within horizon sanity (warn-level checks are hard errors only
  when structurally invalid)
- resource availability intervals are well-formed and within horizon
- dependency cycles are detected here (via the graph module) so engines can
  assume an acyclic dependency structure
"""

from __future__ import annotations

from typing import Any

from .graph import DependencyGraph
from .models import SchedulingInput


class ValidationError(Exception):
    """Raised when input fails structural or cross-entity validation."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def validate_input(data: dict[str, Any] | SchedulingInput) -> SchedulingInput:
    """Validate raw input data and return a ``SchedulingInput``.

    Raises ``ValidationError`` with a list of human-readable problems.
    """
    if isinstance(data, SchedulingInput):
        # Already a model; still run cross-checks.
        inp = data
    else:
        try:
            inp = SchedulingInput.model_validate(data)
        except Exception as exc:  # pydantic ValidationError
            raise ValidationError([str(exc)]) from exc

    errors: list[str] = []

    # --- Unique IDs -------------------------------------------------------
    task_ids = [t.task_id for t in inp.tasks]
    if len(task_ids) != len(set(task_ids)):
        errors.append("duplicate task_id values found")
    res_ids = [r.resource_id for r in inp.resources]
    if len(res_ids) != len(set(res_ids)):
        errors.append("duplicate resource_id values found")

    task_map = {t.task_id: t for t in inp.tasks}
    res_map = {r.resource_id: r for r in inp.resources}
    skill_pool = set()
    for r in inp.resources:
        skill_pool.update(r.skills)

    # --- Task-level cross checks ------------------------------------------
    for t in inp.tasks:
        for dep in t.depends_on:
            if dep not in task_map:
                errors.append(f"task {t.task_id}: unknown dependency '{dep}'")
            elif dep == t.task_id:
                errors.append(f"task {t.task_id}: self-dependency")
        missing_skills = set(t.required_skills) - skill_pool
        if missing_skills:
            errors.append(
                f"task {t.task_id}: required skills {sorted(missing_skills)} "
                "are not provided by any resource"
            )
        if t.release_time >= inp.config.horizon:
            errors.append(
                f"task {t.task_id}: release_time {t.release_time} >= horizon"
            )
        if t.deadline is not None and t.deadline <= t.release_time:
            errors.append(
                f"task {t.task_id}: deadline {t.deadline} <= release_time "
                f"{t.release_time}"
            )
        # A task that cannot fit in a single shift window anywhere is
        # structurally unschedulable; flag it but do not hard-fail because a
        # resource may legitimately have a custom availability calendar.
        max_shift = max((r.shift_end - r.shift_start for r in inp.resources),
                        default=0)
        if max_shift and t.duration > max_shift:
            errors.append(
                f"task {t.task_id}: duration {t.duration} exceeds the longest "
                f"shift window ({max_shift} minutes)"
            )

    # --- Resource-level cross checks --------------------------------------
    for r in inp.resources:
        for start, end in r.availability:
            if end <= start:
                errors.append(
                    f"resource {r.resource_id}: availability interval "
                    f"[{start},{end}) is invalid"
                )
            if end > inp.config.horizon:
                errors.append(
                    f"resource {r.resource_id}: availability interval end "
                    f"{end} exceeds horizon {inp.config.horizon}"
                )

    if errors:
        raise ValidationError(errors)

    # --- Dependency graph (cycle detection) --------------------------------
    try:
        graph = DependencyGraph.from_tasks(inp.tasks)
        graph.topological_order()
    except ValueError as exc:
        raise ValidationError([str(exc)]) from exc

    return inp
