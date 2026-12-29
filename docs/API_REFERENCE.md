# API Reference

Base URL: `http://127.0.0.1:8000` (uvicorn). Interactive docs at `/docs`.

## GET /health

```json
{"status": "ok"}
```

## GET /datasets

Lists loadable datasets in `data/` (`{"name": ..., "format": ...}`).

## POST /solve

Request (`SolveRequest`):

```json
{
  "dataset": "sample",            // or "csv_sample", "advanced", or inline "input"
  "input": null,                  // optional raw SchedulingInput dict
  "engine": "greedy",             // "greedy" | "cpsat"
  "objective": "hybrid",          // min_lateness | min_makespan | hybrid
  "time_limit_seconds": 10,
  "workers": 4,
  "late_weight": 1.0,
  "makespan_weight": 1.0,
  "overtime_weight": 1.0,
  "warm_start": true,
  "ops": null                     // optional what-if ops (same as /whatif)
}
```

Response: `{run_id, problem, assignments[], unscheduled[], kpis{},
meta{}, validation{ok, errors[]}}`.

`meta` includes `solver_status`, `runtime_seconds`, `objective_value`,
`best_bound`, `engine`, `wall_runtime_seconds`, and warnings
(e.g. travel not modeled by CP-SAT).

Errors: `404` unknown dataset · `422` invalid input/scenario.

## POST /whatif

Same body as `/solve` plus required `ops` (see WHAT_IF_SCENARIOS.md).
Solves **base and scenario with the same engine**, returns the scenario
payload plus:

- `diff_vs_base`: changed/added/removed assignments, newly scheduled /
  unscheduled tasks, `kpi_delta`
- `base`: full base-engine result for comparison

## GET /runs?limit=50

Run history summaries: id, engine, objective, solver_status,
runtime_seconds, dataset, kpis, created_at.

## GET /runs/{id}

Full run: meta, kpis, assignments, unscheduled, scenario_ops.

## Static frontend

`web/dist` is served at `/` when built (`cd web && npm run build`).
