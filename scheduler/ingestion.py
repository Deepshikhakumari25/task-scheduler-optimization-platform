"""Data ingestion: JSON and CSV loaders.

JSON format mirrors ``SchedulingInput``:
    {
      "config": {"horizon": 10080, "time_unit": "minutes", ...},
      "tasks":    [ {task_id, duration, deadline, ...}, ... ],
      "resources":[ {resource_id, skills, shift_start, ...}, ... ]
    }

CSV format is a *directory* containing:
    tasks.csv      - one row per task
    resources.csv  - one row per resource
    config.json    - scheduling config (optional; defaults applied)

CSV times are expressed in ``config.time_unit`` (default minutes). When the
unit is "hours", duration/deadline/release_time/shift times are multiplied
by 60. Availability blocks in CSV are expressed as
``start-end;start-end`` absolute times in the configured unit.

Original files are never modified; loaders return fresh model objects.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import SchedulingInput, Task, Resource, SchedulingConfig, TimeUnit
from .validation import validate_input


def _split(v: str | None) -> list[str]:
    if not v:
        return []
    return [x.strip() for x in v.split(";") if x.strip()]


def _f(v: str | None) -> float | None:
    if v is None or v.strip() == "":
        return None
    return float(v)


def _i(v: str | None, default: int = 0) -> int:
    if v is None or v.strip() == "":
        return default
    return int(float(v))


def load_json(path: str | Path) -> SchedulingInput:
    """Load and validate a SchedulingInput JSON document."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_input(data)


def _conv(value: float, unit: TimeUnit) -> int:
    """Convert a CSV numeric time to integer minutes."""
    if unit == TimeUnit.HOURS:
        return int(round(value * 60))
    return int(round(value))


def load_csv_dataset(directory: str | Path) -> SchedulingInput:
    """Load tasks.csv + resources.csv + optional config.json."""
    d = Path(directory)
    cfg_path = d / "config.json"
    if cfg_path.exists():
        cfg_raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        config = SchedulingConfig.model_validate(cfg_raw)
    else:
        config = SchedulingConfig(horizon=10080)
    unit = config.time_unit

    tasks: list[Task] = []
    with open(d / "tasks.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tasks.append(
                Task(
                    task_id=row["task_id"].strip(),
                    name=row.get("name", ""),
                    description=row.get("description", ""),
                    duration=_conv(_f(row["duration"]) or 0, unit),
                    deadline=(
                        _conv(_f(row["deadline"]), unit)
                        if _f(row.get("deadline")) is not None else None
                    ),
                    priority=_i(row.get("priority")),
                    required_skills=_split(row.get("required_skills")),
                    depends_on=_split(row.get("depends_on")),
                    location=row.get("location") or None,
                    release_time=_conv(_f(row.get("release_time")) or 0, unit),
                    cost=_f(row.get("cost")),
                )
            )

    resources: list[Resource] = []
    with open(d / "resources.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            avail_raw = row.get("availability", "")
            availability: list[tuple[int, int]] = []
            for part in _split(avail_raw):
                if "-" in part:
                    s, e = part.split("-", 1)
                    availability.append(
                        (_conv(float(s), unit), _conv(float(e), unit))
                    )
            resources.append(
                Resource(
                    resource_id=row["resource_id"].strip(),
                    name=row.get("name", ""),
                    skills=_split(row.get("skills")),
                    shift_start=_conv(_f(row.get("shift_start")) or 0, unit)
                    % 1440,
                    shift_end=_conv(_f(row.get("shift_end")) or 1440, unit)
                    % 1440 or 1440,
                    max_hours_per_day=_f(row.get("max_hours_per_day")),
                    location=row.get("location") or None,
                    availability=availability,
                )
            )

    raw: dict[str, Any] = {
        "config": config.model_dump(mode="json"),
        "tasks": [t.model_dump(mode="json") for t in tasks],
        "resources": [
            {**r.model_dump(mode="json"),
             "availability": [list(iv) for iv in r.availability]}
            for r in resources
        ],
    }
    return validate_input(raw)
