# What-If Scenarios

`POST /whatif` (and `ops` on `/solve`) applies mutation ops to a copy of the
input, re-solves **base and scenario with the same engine**, and returns a
structured diff. Source data is never modified.

## Supported ops

| op | fields | effect |
|---|---|---|
| `add_task` | `task: {...}` | append a task (validated) |
| `update_task` | `task_id`, `fields:{}` | patch task fields |
| `remove_task` | `task_id` | drop a task |
| `add_resource` | `resource: {...}` | append a resource |
| `update_resource` | `resource_id`, `fields:{}` | patch resource fields |
| `remove_resource` | `resource_id` | drop a resource |
| `set_deadline` | `task_id`, `deadline` | change deadline (null allowed) |
| `set_priority` | `task_id`, `priority` | change priority |
| `set_capacity` | `resource_id`, `max_hours_per_day` | daily cap (null = uncapped) |
| `add_block` | `resource_id`, `start`, `end` | add availability block (PTO/downtime) |
| `add_days_off` | `resource_id`, `days:[...]` | add off days |
| `extend_horizon` | `horizon` | new horizon in minutes |
| `add_dependency` | `task_id`, `depends_on:[...]` | add prerequisites |

The modified input is re-validated — cyclic dependencies or unknown IDs
return `422`, never a corrupt schedule.

## Diff output (`diff_vs_base`)

- `changed_assignments`: `added` / `removed` / `moved` (with from→to times)
- `newly_unscheduled` / `newly_scheduled` / `still_unscheduled`
- `kpi_delta`: per-KPI numeric differences (scheduled count, on-time %,
  lateness, makespan, utilization…)

## Example

```json
POST /whatif
{
  "dataset": "sample", "engine": "greedy",
  "ops": [
    {"op": "set_capacity", "resource_id": "dev3", "max_hours_per_day": 4},
    {"op": "set_deadline", "task_id": "T5", "deadline": 1200},
    {"op": "add_block", "resource_id": "dev1", "start": 600, "end": 700}
  ]
}
```

The dashboard's What-If panel builds these ops interactively and renders
the diff table.
