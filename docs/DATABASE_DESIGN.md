# Database Design

SQLite via stdlib `sqlite3` (`scheduler/db.py`). Path: `./scheduler_runs.db`
(override with `SCHEDULER_DB` env var). All writes are transactional under a
process lock; `PRAGMA foreign_keys = ON`.

## Schema

```sql
runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  engine TEXT NOT NULL,               -- greedy | cpsat
  objective TEXT,                     -- min_lateness | min_makespan | hybrid
  solver_status TEXT,                 -- OPTIMAL | FEASIBLE | ... | HEURISTIC
  runtime_seconds REAL,
  dataset TEXT,                       -- dataset name or 'inline'
  scenario_ops TEXT,                  -- JSON array of what-if ops (nullable)
  kpis_json TEXT,                     -- full ScheduleKPIs dump
  meta_json TEXT,                     -- solver metadata, warnings, diffs
  created_at TEXT NOT NULL            -- UTC ISO-8601
)

assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  task_id TEXT NOT NULL,
  resource_id TEXT NOT NULL,
  start INTEGER NOT NULL,             -- minutes from horizon start
  end INTEGER NOT NULL
)

unscheduled (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  task_id TEXT NOT NULL,
  reason TEXT NOT NULL
)
```

Indexes on `assignments.run_id` and `unscheduled.run_id`.

## Design notes

- **Scenario isolation:** each `/solve` and `/whatif` creates its own run
  row; scenario ops are stored with the run, never mutating source data.
- **Team tasks** produce multiple `assignments` rows sharing `task_id`
  (one per member resource) — same convention as `ScheduleResult`.
- KPIs are stored as JSON (they evolve with the metric set); assignments
  are relational for querying (e.g. per-resource workload reports).
- Solver metadata (`objective_value`, `best_bound`, `solver_status`,
  warnings) lives in `meta_json` — kept flexible for engine-specific fields.
