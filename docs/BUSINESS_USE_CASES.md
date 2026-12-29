# Business Use Cases

The domain model is industry-agnostic; the same engine schedules any
"tasks + skilled resources + calendars" problem. Sample mappings:

## 1. IT Sprint Planning

- Tasks: user stories / dev tasks with story-point-ish durations.
- Resources: developers with skill tags (`backend`, `frontend`, `devops`).
- Constraints: sprint deadline (horizon), dependencies (blocked stories),
  capacity (part-time devs via `max_hours_per_day`).
- Value: instantly see which stories fit the sprint and which will slip.

## 2. QA Test Benches

- Tasks: test cases / regression suites.
- Resources: test environments/benches with availability windows
  (maintenance blocks via `availability`).
- Value: avoid bench conflicts, sequence dependent test phases.

## 3. Field-Service Operations

- Tasks: service visits with durations, deadlines (SLA), skills
  (certifications), release times.
- Resources: technicians with shifts and time-off blocks.
- Value: feasible daily routes *without* travel times yet (Phase 2 adds a
  travel-time matrix).
- `data/csv_sample/` demonstrates this scenario.

## 4. Manufacturing & Maintenance

- Tasks: production jobs / maintenance windows.
- Resources: machines with shift calendars and downtime intervals.
- Value: respects maintenance windows as hard unavailability.

## 5. University Examination Scheduling

- Tasks: exam sessions; Resources: invigilators/rooms with availability.
- Value: conflict-free assignment under qualification constraints
  (modeled as skills).

## Cross-cutting value

- **Explainability:** every unscheduled task carries a reason.
- **Honesty:** late tasks are counted, not hidden; no false on-time claims.
- **Comparability:** deterministic output makes A/B evaluation of policy
  changes meaningful (Phase 2 adds scenario comparison).
