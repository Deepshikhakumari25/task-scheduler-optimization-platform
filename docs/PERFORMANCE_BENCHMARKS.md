# Performance Benchmarks

Measured on the dev machine (Windows, Python 3.14, OR-Tools 9.15,
4 workers). All numbers are real outputs, not estimates.

## Engine runtime — data/sample.json (9 tasks, 4 resources, 2-day horizon)

| engine | objective | status | runtime | scheduled | makespan | lateness |
|---|---|---|---|---|---|---|
| greedy | — | — | ~0.7 ms | 7 | 900 | 0 |
| cpsat | min_lateness | OPTIMAL | ~50 ms | 7 | 2160 | 0 |
| cpsat | min_makespan | OPTIMAL | ~60 ms | 7 | 780 | 0 |
| cpsat | hybrid | OPTIMAL | ~30 ms | 7 | 780 | 0 |

## Interpretation

- Greedy is ~2 orders of magnitude faster — appropriate for interactive
  what-if iteration and warm starts.
- CP-SAT reaches proven OPTIMAL on this instance in <100 ms; makespan
  improves 13% vs greedy (900→780) under `min_makespan`/`hybrid`.
- `min_lateness` trades compactness for deadline safety (makespan 2160)
  — objectives change the answer, as intended.
- API end-to-end (solve + validate + KPIs + SQLite write): single-digit ms
  for greedy, ~100 ms for CP-SAT.

## Scaling notes

- Greedy: roughly O(T·R·days·bookings); tested to ~hundreds of tasks
  interactively. The per-candidate gap scan is the hot path.
- CP-SAT: window/channeling variables scale with
  tasks × resources × horizon-days. Sprint-scale instances (≤ ~100 tasks,
  ≤ ~30 days) are comfortable; very long horizons should prefer greedy or
  rolling-horizon decomposition.
- Reproduce: `py -m scheduler.cli --json data/sample.json` and the API;
  pytest suite includes timing-insensitive correctness tests.
