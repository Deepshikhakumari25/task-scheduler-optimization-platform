# Screenshots & Social Media Assets

All images in this directory were captured/generated from the **actual
running application** — no mockups or fabricated KPIs.

## application/

Real screenshots of the FastAPI + React dashboard (`http://127.0.0.1:8000`),
captured with headless Chrome via `web/scripts/capture.mjs`.

| file | shows |
|------|-------|
| 01-dashboard-overview.png | dashboard before solving (controls + run history) |
| 02-kpi-cards.png | KPI cards from a real greedy run |
| 03-gantt-chart.png | Gantt chart: tasks on resources, shift windows, availability blocks, late-task highlighting |
| 04-resource-analytics.png | per-resource utilization vs. available hours |
| 05-greedy-result.png | full greedy schedule result (assignments, KPIs, solver status, unscheduled reasons) |
| 06-cpsat-result.png | full CP-SAT result (OPTIMAL status, objective value, best bound) |
| 07-engine-comparison.png | greedy vs CP-SAT metric table on identical input |
| 08-objective-variants.png | run history across min_lateness / min_makespan / hybrid objectives |
| 09-whatif-scenario.png | what-if diff: changed assignments + KPI deltas |
| 10-advanced-constraints.png | advanced dataset: team task (2 resources, same interval), setup times, days_off, availability, travel config |
| 11-validation-results.png | independent validation PASS + unscheduled-task reasons |

## linkedin/ — 1200×627 creatives

01 project overview · 02 problem & use cases · 03 DSA architecture ·
04 greedy vs CP-SAT · 05 dashboard · 06 honest results.

## instagram/ — 1080×1350 carousel slides

7-slide carousel: intro → problem → DSA → CP-SAT → comparison →
dashboard → learnings.

## Regenerating

```bash
# 1. run backend + built frontend
py -m scheduler.server
cd web && npm run build

# 2. capture app screenshots
cd web && node scripts/capture.mjs

# 3. generate creatives
py ../scripts/make_creatives.py   # from repo root: py scripts/make_creatives.py
```

`_contact_sheet.png` is an internal QA overview of all assets.
