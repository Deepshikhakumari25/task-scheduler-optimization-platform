# LinkedIn Post — Task Scheduler Optimization Platform

After months of building side projects, I'm excited to share one I'm most
proud of: a **Task Scheduler Optimization Platform** that treats scheduling
as the real operations-research problem it is — not a CRUD exercise.

## The problem

Organizations assign tasks to people, machines, and rooms under hard
constraints: working hours, daily capacity, skills, dependencies,
availability/PTO, and deadlines. Doing this in spreadsheets produces
conflicts, uneven workloads, and missed deadlines with no explanation.

## What I built

A full-stack platform that ingests tasks + resources (JSON/CSV), validates
them, builds a dependency graph, and produces a constraint-feasible
schedule with measurable KPIs — plus a what-if engine for "what happens if
this deadline/capacity/priority changes?"

## The technical core

**DSA fundamentals doing real work:**
- Directed dependency graphs with adjacency lists
- Kahn's algorithm for topological ordering + cycle detection
- `heapq` priority queue ordering ready tasks by priority → deadline → id
- Sorted interval lists + gap scanning for earliest-feasible-slot search

**Two scheduling engines on identical inputs:**
- A deterministic **greedy baseline** (fast, explainable, warm-start hint)
- A **Google OR-Tools CP-SAT** optimizer with three objectives:
  minimum lateness, minimum makespan, and a weighted hybrid — with
  configurable time limits, workers, and objective weights

On the bundled sample dataset, CP-SAT reduced makespan from 900 → 780
minutes with a proven OPTIMAL status, while honestly reporting the 2 tasks
that cannot be scheduled (with reasons).

**Honest engineering:** an independent validator re-checks every generated
schedule against all constraints; solver statuses (OPTIMAL / FEASIBLE /
INFEASIBLE / UNKNOWN) are never embellished.

## Stack

Python · Pydantic · Google OR-Tools CP-SAT · FastAPI · SQLite ·
React · Vite · pytest (80+ tests)

## Where it applies

IT sprint planning · QA test benches · field-service dispatch ·
manufacturing maintenance · exam invigilation — anywhere "who does what,
when, with which skills" is a constraint problem.

Code, docs, benchmarks, and dashboard screenshots:
🔗 github.com/Deepshikhakumari25/task-scheduler-optimization-platform

#SoftwareEngineering #OperationsResearch #CP-SAT #OR-Tools #Python
#DataStructures #Algorithms #FastAPI #React #Optimization #PortfolioProject
