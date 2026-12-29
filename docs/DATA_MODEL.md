# Data Model

All times are **integer minutes** from the start of the scheduling horizon.
`time_unit` in config documents the source unit; CSV ingestion converts
hours -> minutes (x60) before models are built. Internally everything is
minutes; day boundaries occur every 1440 minutes.

## Task

| field            | type          | constraints / meaning                          |
|------------------|---------------|------------------------------------------------|
| task_id          | str           | unique, non-empty                              |
| name             | str           | optional label                                 |
| description      | str           | optional                                       |
| duration         | int           | > 0 minutes                                    |
| deadline         | int?          | absolute minute; None = no deadline            |
| priority         | int           | higher = more important                        |
| required_skills  | list[str]     | must be subset of ONE resource's skills (P1)   |
| depends_on       | list[str]     | task IDs that must finish first                |
| location         | str?          | informational (travel times are Phase 2)       |
| release_time     | int           | earliest allowed start, >= 0                   |
| cost             | float?        | optional cost weight for KPI reporting         |
| metadata         | dict          | free-form                                     |

## Resource

| field              | type          | constraints / meaning                        |
|--------------------|---------------|----------------------------------------------|
| resource_id        | str           | unique                                       |
| name               | str           | optional                                     |
| skills             | list[str]     | capability set                               |
| shift_start        | int           | minutes-of-day, 0 <= s < 1440                |
| shift_end          | int           | minutes-of-day, s < e <= 1440                |
| max_hours_per_day  | float?        | daily capacity cap (converted to minutes)    |
| location           | str?          | informational                                |
| availability       | [(s,e)]       | absolute blocked intervals (PTO, downtime)   |
| metadata           | dict          | free-form                                    |

The daily window for resource `r` on day `d` is
`[d*1440 + shift_start, min(d*1440 + shift_end, horizon))` minus
`availability` intervals, further capped by `max_hours_per_day`.

## SchedulingConfig

| field              | meaning                                            |
|--------------------|----------------------------------------------------|
| horizon            | total schedule length in minutes (> 0)             |
| time_unit          | "minutes" or "hours" (source-unit documentation)   |
| objective          | scheduling objective preference (advisory in P1)   |
| priority_weights   | reserved for weighted objectives (Phase 2)         |
| policy             | `resource_selection`: least_loaded / earliest_finish / resource_id |

## Output models

- `Assignment(task_id, resource_id, start, end)` — committed placement.
- `UnscheduledTask(task_id, reason)` — explicit reason string.
- `ScheduleResult(assignments, unscheduled, engine, meta)`.
- `ScheduleKPIs` — see `metrics.py`.

## Validation rules enforced

Unique IDs; positive durations; `shift_end > shift_start`; well-formed
availability intervals within horizon; dependencies reference existing
tasks; no self-dependencies; dependency graph acyclic; required skills
covered by at least one resource; task duration fits the longest shift
window; `deadline > release_time`; `release_time < horizon`.
