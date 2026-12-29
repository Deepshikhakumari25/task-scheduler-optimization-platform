"""Domain models for the scheduling platform.

TIME REPRESENTATION
-------------------
All times in the platform are INTEGER MINUTES measured from the start of the
scheduling horizon (time 0 = first minute of day 0 of the horizon).

The canonical time unit is configurable via ``SchedulingConfig.time_unit``
but only ``"minutes"`` is currently supported for scheduling arithmetic; other
units (e.g. "hours") are accepted by the models and converted by the ingestion
layer (1 hour = 60 minutes).

A task must fit entirely inside a single daily working window of a resource
(working window = [day_start + shift_start, day_start + shift_end) where
day_start = day_index * 1440). Tasks are never split across days.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

MINUTES_PER_DAY = 1440


class TimeUnit(str, Enum):
    MINUTES = "minutes"
    HOURS = "hours"  # converted to minutes at ingestion time


class Objective(str, Enum):
    """Scheduling objective used by engines that support selection."""

    EARLIEST_DEADLINE = "earliest_deadline"
    PRIORITY_FIRST = "priority_first"
    BALANCED = "balanced"


class TravelMatrix(BaseModel):
    """Location-to-location travel times in minutes (field service).

    Missing pairs default to 0. Currently consumed by the greedy engine;
    CP-SAT support is documented as a limitation.
    """

    times: dict[str, dict[str, int]] = Field(default_factory=dict)

    def get(self, origin: Optional[str], dest: Optional[str]) -> int:
        if not origin or not dest or origin == dest:
            return 0
        return int(self.times.get(origin, {}).get(dest, 0))


class OvertimePolicy(BaseModel):
    """Optional overtime allowance beyond max_hours_per_day.

    When ``allow_overtime`` is False (default) capacity is a hard cap.
    When True, minutes beyond the daily cap are permitted at
    ``penalty_per_minute`` cost in optimization objectives.
    """

    allow_overtime: bool = False
    penalty_per_minute: float = Field(default=1.0, ge=0)


class SchedulingPolicy(BaseModel):
    """Tunable scheduling policies."""

    # When True, tasks that cannot be placed are reported as unscheduled with a
    # reason. When False (default is always report; kept for future strict mode).
    allow_partial_schedule: bool = True
    # Resource tie-break strategy: "least_loaded" | "earliest_finish" | "resource_id"
    resource_selection: str = "least_loaded"

    @field_validator("resource_selection")
    @classmethod
    def _check_policy(cls, v: str) -> str:
        allowed = {"least_loaded", "earliest_finish", "resource_id"}
        if v not in allowed:
            raise ValueError(f"resource_selection must be one of {sorted(allowed)}")
        return v


class FreezePolicy(BaseModel):
    """Rolling-horizon / re-optimization policy.

    ``frozen_assignments`` are (task_id, resource_id, start, end) tuples
    that must be preserved exactly; the engine schedules only the
    remaining tasks around them. ``freeze_started_before`` optionally
    auto-freezes any task that would start before the given minute.
    """

    frozen_assignments: list[tuple[str, str, int, int]] = Field(
        default_factory=list
    )
    freeze_started_before: Optional[int] = None


class Task(BaseModel):
    """A unit of work to be scheduled on a resource (or resource team)."""

    task_id: str
    name: str = ""
    description: str = ""
    duration: int = Field(gt=0, description="Duration in minutes; must be > 0")
    deadline: Optional[int] = Field(
        default=None, ge=0, description="Absolute minute offset; None = no deadline"
    )
    priority: int = Field(default=0, description="Higher value = higher priority")
    required_skills: list[str] = Field(default_factory=list)
    # Multi-skill team formation (Phase 2): when non-empty, each inner list
    # is a skill group that must be covered by a DISTINCT resource. All team
    # members share the same [start,end) interval. Empty -> single-resource
    # mode using required_skills.
    skill_groups: list[list[str]] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    location: Optional[str] = None
    release_time: int = Field(default=0, ge=0, description="Earliest start, minutes")
    # Fixed setup time (minutes) consumed on the resource BEFORE the task
    # starts. Sequence-dependent setups are a documented Phase-2 limitation.
    setup_time: int = Field(default=0, ge=0)
    cost: Optional[float] = Field(
        default=None, ge=0, description="Optional scheduling cost weight"
    )
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def needs_team(self) -> bool:
        return bool(self.skill_groups)

    @field_validator("task_id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("task_id must be non-empty")
        return v.strip()


class Resource(BaseModel):
    """A schedulable resource (person, machine, room, bench...)."""

    resource_id: str
    name: str = ""
    skills: list[str] = Field(default_factory=list)
    shift_start: int = Field(default=0, ge=0, lt=MINUTES_PER_DAY)
    shift_end: int = Field(default=MINUTES_PER_DAY, gt=0, le=MINUTES_PER_DAY)
    max_hours_per_day: Optional[float] = Field(
        default=None, gt=0, description="Cap on assigned minutes per day"
    )
    location: Optional[str] = None
    # Absolute minute intervals during which the resource is unavailable
    # (PTO, machine downtime, breaks, holidays expressed as blocks).
    availability: list[tuple[int, int]] = Field(default_factory=list)
    # Whole day indices (0-based from horizon start) on which the resource
    # does not work at all (holidays, shutdowns).
    days_off: list[int] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("resource_id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("resource_id must be non-empty")
        return v.strip()

    @model_validator(mode="after")
    def _check_shift(self) -> "Resource":
        if self.shift_end <= self.shift_start:
            raise ValueError(
                f"resource {self.resource_id}: shift_end must be > shift_start"
            )
        return self


class SchedulingConfig(BaseModel):
    """Global scheduling configuration."""

    horizon: int = Field(gt=0, description="Total scheduling horizon in minutes")
    time_unit: TimeUnit = TimeUnit.MINUTES
    objective: Objective = Objective.BALANCED
    priority_weights: dict[str, float] = Field(
        default_factory=dict,
        description="Optional weights keyed by priority level or 'default'",
    )
    policy: SchedulingPolicy = Field(default_factory=SchedulingPolicy)
    overtime: OvertimePolicy = Field(default_factory=OvertimePolicy)
    travel: TravelMatrix = Field(default_factory=TravelMatrix)
    freeze: FreezePolicy = Field(default_factory=FreezePolicy)


class SchedulingInput(BaseModel):
    """Complete validated input to a scheduling engine."""

    tasks: list[Task]
    resources: list[Resource]
    config: SchedulingConfig


class Assignment(BaseModel):
    """A committed task->resource placement."""

    task_id: str
    resource_id: str
    start: int
    end: int

    @property
    def duration(self) -> int:
        return self.end - self.start


class UnscheduledTask(BaseModel):
    """A task that could not be placed, with an explicit reason."""

    task_id: str
    reason: str


class ScheduleResult(BaseModel):
    """Output of a scheduling engine run."""

    assignments: list[Assignment]
    unscheduled: list[UnscheduledTask]
    engine: str = "unknown"
    meta: dict[str, Any] = Field(default_factory=dict)


class ScheduleKPIs(BaseModel):
    """Computed key performance indicators for a schedule."""

    total_tasks: int
    scheduled_tasks: int
    unscheduled_tasks: int
    on_time_tasks: int
    late_tasks: int
    on_time_pct: float
    total_lateness: int
    average_lateness: float
    makespan: int
    utilization_hours: float
    utilization_pct: float
    cost_total: Optional[float] = None
    per_resource_utilization: dict[str, float] = Field(default_factory=dict)
    per_resource_workload_minutes: dict[str, int] = Field(default_factory=dict)
