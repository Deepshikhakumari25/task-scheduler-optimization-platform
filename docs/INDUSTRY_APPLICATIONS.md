# Industry Applications

The domain model is industry-agnostic. Bundled datasets demonstrate three
verticals; the same engine covers the rest.

## Demonstrated in-repo

### IT Sprint Planning — `data/sample.json`

9 tasks (API design → backend → tests → review), 4 resources
(3 devs + QA), skills (`backend`, `frontend`, `db`, `testing`),
dependencies, deadlines, daily capacity cap, release times.
Result: 7/9 scheduled, 2 honestly reported unschedulable.

### Field Service — `data/csv_sample/`

CSV-ingested technician dispatch: skills + certifications, shifts,
mid-day availability block, release times, dependencies, costs.

### Manufacturing / Mixed Ops — `data/advanced.json`

Machine with setup times, availability block, and a day off; a
multi-skill TEAM task (electrician + safety officer, same interval);
field visits at different locations with a travel-time matrix;
documentation task.

## Supported mappings

| Vertical | Tasks | Resources | Key constraints used |
|---|---|---|---|
| QA test benches | test cases/suites | benches, environments | availability, capacity, deps |
| University exams | exam sessions | invigilators, rooms | skills=qualifications, no-overlap |
| Maintenance | work orders | machines/techs | days_off, setup, travel |
| Sprint planning | stories/tasks | developers | skills, deps, deadlines, capacity |

## Explicitly not claimed

- No measured cost savings — KPIs report utilization/lateness/makespan;
  business impact depends on the deployment context.
- Travel times and team formation are greedy-only in Phase 2.
- Sequence-dependent (changeover) setups are not modeled.
