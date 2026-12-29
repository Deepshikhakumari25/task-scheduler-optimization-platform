"""FastAPI backend for the Task Scheduler Optimization Platform.

Endpoints
---------
GET  /health                     liveness
POST /solve                      solve a dataset/inline input
POST /whatif                     apply ops, re-solve, diff vs base
GET  /runs                       recent run history
GET  /runs/{id}                  full run detail
GET  /datasets                   available built-in datasets

Static React build (web/dist) is served at / when present.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .cpsat import CPSATOptions, Objective, solve_cpsat
from .engine import solve_greedy
from .ingestion import load_csv_dataset, load_json
from .metrics import compute_kpis
from .models import ScheduleResult, SchedulingInput
from .validation import ValidationError, validate_input
from .validator import validate_schedule
from .whatif import build_scenario, diff_results

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("scheduler.api")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
WEB_DIST = ROOT / "web" / "dist"

app = FastAPI(
    title="Task Scheduler Optimization Platform",
    version="0.2.0",
    description="DSA-driven constraint-aware scheduling: greedy + CP-SAT",
)


# ------------------------------------------------------------------ schemas
class SolveRequest(BaseModel):
    dataset: str = "sample"
    input: Optional[dict] = None
    engine: str = Field(default="greedy", pattern="^(greedy|cpsat)$")
    objective: str = Field(default=Objective.HYBRID,
                           pattern="^(min_lateness|min_makespan|hybrid)$")
    time_limit_seconds: float = Field(default=10.0, gt=0, le=300)
    workers: int = Field(default=4, ge=1, le=16)
    late_weight: float = Field(default=1.0, ge=0)
    makespan_weight: float = Field(default=1.0, ge=0)
    overtime_weight: float = Field(default=1.0, ge=0)
    warm_start: bool = True
    ops: Optional[list[dict]] = None  # inline what-if mutations


class WhatIfRequest(SolveRequest):
    pass


# ------------------------------------------------------------------ helpers
def _load_input(req: SolveRequest) -> tuple[SchedulingInput, str]:
    if req.input is not None:
        try:
            return validate_input(req.input), "inline"
        except ValidationError as e:
            raise HTTPException(422, f"invalid input: {e.errors}")
    if req.dataset == "sample":
        return load_json(DATA_DIR / "sample.json"), "sample"
    if req.dataset == "csv_sample":
        return load_csv_dataset(DATA_DIR / "csv_sample"), "csv_sample"
    # allow path-like dataset names inside data/ (with optional .json)
    p = (DATA_DIR / req.dataset).resolve()
    if not p.exists() and not p.suffix:
        p = p.with_suffix(".json")
    if not str(p).startswith(str(DATA_DIR.resolve())) or not p.exists():
        raise HTTPException(404, f"unknown dataset '{req.dataset}'")
    if p.is_dir():
        return load_csv_dataset(p), req.dataset
    return load_json(p), req.dataset


def _run_engine(inp: SchedulingInput, req: SolveRequest
                ) -> tuple[ScheduleResult, dict]:
    t0 = time.perf_counter()
    if req.engine == "greedy":
        result = solve_greedy(inp)
        meta = {"solver_status": "HEURISTIC", **result.meta}
        runtime = time.perf_counter() - t0
    else:
        opts = CPSATOptions(
            objective=req.objective,
            time_limit_seconds=req.time_limit_seconds,
            workers=req.workers,
            late_weight=req.late_weight,
            makespan_weight=req.makespan_weight,
            overtime_weight=req.overtime_weight,
            warm_start=req.warm_start,
        )
        # warm start from a validated greedy hint
        hint = None
        if req.warm_start:
            g = solve_greedy(inp)
            if validate_schedule(inp, g).ok:
                hint = g
        cr = solve_cpsat(inp, opts, hint=hint)
        result = cr.result
        meta = {**result.meta, "runtime_seconds": cr.runtime_seconds,
                "objective_value": cr.objective_value,
                "best_bound": cr.best_bound}
        runtime = cr.runtime_seconds
    meta["engine"] = req.engine
    meta["wall_runtime_seconds"] = runtime
    return result, meta


def _problem_summary(inp: SchedulingInput) -> dict:
    return {
        "horizon": inp.config.horizon,
        "time_unit": inp.config.time_unit.value,
        "resources": [
            {
                "resource_id": r.resource_id,
                "name": r.name or r.resource_id,
                "skills": r.skills,
                "shift_start": r.shift_start,
                "shift_end": r.shift_end,
                "max_hours_per_day": r.max_hours_per_day,
                "availability": [list(iv) for iv in r.availability],
                "days_off": r.days_off,
                "location": r.location,
            }
            for r in inp.resources
        ],
        "tasks": [
            {
                "task_id": t.task_id,
                "name": t.name or t.task_id,
                "duration": t.duration,
                "deadline": t.deadline,
                "priority": t.priority,
                "required_skills": t.required_skills,
                "depends_on": t.depends_on,
                "location": t.location,
            }
            for t in inp.tasks
        ],
    }


def _serialize(result: ScheduleResult, inp: SchedulingInput,
               meta: dict) -> dict:
    rep = validate_schedule(inp, result)
    kpis = compute_kpis(inp, result)
    return {
        "problem": _problem_summary(inp),
        "assignments": [a.model_dump() for a in result.assignments],
        "unscheduled": [u.model_dump() for u in result.unscheduled],
        "kpis": kpis.model_dump(),
        "validation": {"ok": rep.ok, "errors": rep.errors},
        "meta": meta,
    }


# ------------------------------------------------------------------ routes
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/datasets")
def datasets():
    out = []
    for p in sorted(DATA_DIR.iterdir()):
        if p.is_dir() and (p / "tasks.csv").exists():
            out.append({"name": p.name, "format": "csv"})
        elif p.suffix == ".json":
            out.append({"name": p.stem, "format": "json"})
    return {"datasets": out}


@app.post("/solve")
def solve(req: SolveRequest):
    inp, ds_name = _load_input(req)
    if req.ops:
        try:
            inp = build_scenario(inp, req.ops)
        except (ValidationError, ValueError) as e:
            raise HTTPException(422, f"invalid scenario ops: {e}")
    result, meta = _run_engine(inp, req)
    payload = _serialize(result, inp, meta)
    run_id = db.save_run(
        engine=req.engine, objective=req.objective,
        solver_status=meta.get("solver_status"),
        runtime=meta.get("wall_runtime_seconds", 0.0),
        dataset=ds_name, kpis=payload["kpis"], meta=meta,
        assignments=payload["assignments"],
        unscheduled=payload["unscheduled"],
        scenario_ops=req.ops,
    )
    payload["run_id"] = run_id
    return payload


@app.post("/whatif")
def whatif(req: WhatIfRequest):
    if not req.ops:
        raise HTTPException(422, "whatif requires a non-empty 'ops' list")
    base_inp, ds_name = _load_input(req)
    try:
        scen_inp = build_scenario(base_inp, req.ops)
    except (ValidationError, ValueError) as e:
        raise HTTPException(422, f"invalid scenario: {e}")

    # solve base and scenario with the same engine for comparability
    base_result, base_meta = _run_engine(base_inp, req)
    scen_result, scen_meta = _run_engine(scen_inp, req)

    base_k = compute_kpis(base_inp, base_result)
    scen_k = compute_kpis(scen_inp, scen_result)
    diff = diff_results(base_result, scen_result, base_k, scen_k)

    scen_payload = _serialize(scen_result, scen_inp, scen_meta)
    scen_payload["diff_vs_base"] = diff
    scen_payload["base"] = _serialize(base_result, base_inp, base_meta)

    run_id = db.save_run(
        engine=req.engine, objective=req.objective,
        solver_status=scen_meta.get("solver_status"),
        runtime=scen_meta.get("wall_runtime_seconds", 0.0),
        dataset=ds_name, kpis=scen_payload["kpis"],
        meta={**scen_meta, "whatif": True, "diff": diff},
        assignments=scen_payload["assignments"],
        unscheduled=scen_payload["unscheduled"],
        scenario_ops=req.ops,
    )
    scen_payload["run_id"] = run_id
    return scen_payload


@app.get("/runs")
def runs(limit: int = 50):
    return {"runs": db.list_runs(limit=limit)}


@app.get("/runs/{run_id}")
def run_detail(run_id: int):
    r = db.get_run(run_id)
    if r is None:
        raise HTTPException(404, "run not found")
    return r


db.init_db()


# ------------------------------------------------------------------ static
if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")


def main():
    import uvicorn
    uvicorn.run("scheduler.server:app", host="127.0.0.1", port=8000,
                reload=False)


if __name__ == "__main__":
    main()
