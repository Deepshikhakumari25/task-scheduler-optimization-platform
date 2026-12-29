"""SQLite persistence for scheduling runs.

Tables
------
runs          one row per solve/whatif execution
assignments   one row per task->resource placement
unscheduled   one row per unscheduled task with reason

All writes use transactions; the DB file defaults to ./scheduler_runs.db
(configurable via SCHEDULER_DB env var).
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

DB_PATH = Path(os.environ.get("SCHEDULER_DB", "scheduler_runs.db"))
_lock = threading.Lock()


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: Optional[Path] = None) -> None:
    global DB_PATH
    if path is not None:
        DB_PATH = Path(path)
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                engine TEXT NOT NULL,
                objective TEXT,
                solver_status TEXT,
                runtime_seconds REAL,
                dataset TEXT,
                scenario_ops TEXT,
                kpis_json TEXT,
                meta_json TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                task_id TEXT NOT NULL,
                resource_id TEXT NOT NULL,
                start INTEGER NOT NULL,
                end INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS unscheduled (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                task_id TEXT NOT NULL,
                reason TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_assign_run ON assignments(run_id);
            CREATE INDEX IF NOT EXISTS idx_unsched_run ON unscheduled(run_id);
            """
        )


def save_run(engine: str, objective: Optional[str], solver_status: Optional[str],
             runtime: float, dataset: str, kpis: dict, meta: dict,
             assignments: list[dict], unscheduled: list[dict],
             scenario_ops: Optional[list] = None) -> int:
    """Persist a run + its assignments atomically. Returns run id."""
    with _lock, _conn() as c:
        cur = c.execute(
            """INSERT INTO runs
               (engine, objective, solver_status, runtime_seconds, dataset,
                scenario_ops, kpis_json, meta_json, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (engine, objective, solver_status, runtime,
             dataset, json.dumps(scenario_ops) if scenario_ops else None,
             json.dumps(kpis), json.dumps(meta),
             datetime.now(timezone.utc).isoformat()),
        )
        run_id = cur.lastrowid
        c.executemany(
            "INSERT INTO assignments (run_id, task_id, resource_id, start, end)"
            " VALUES (?,?,?,?,?)",
            [(run_id, a["task_id"], a["resource_id"], a["start"], a["end"])
             for a in assignments],
        )
        c.executemany(
            "INSERT INTO unscheduled (run_id, task_id, reason)"
            " VALUES (?,?,?)",
            [(run_id, u["task_id"], u["reason"]) for u in unscheduled],
        )
    return run_id


def list_runs(limit: int = 50) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            """SELECT r.id, r.engine, r.objective, r.solver_status,
                      r.runtime_seconds, r.dataset, r.created_at,
                      r.kpis_json, r.scenario_ops
               FROM runs r ORDER BY r.id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["kpis"] = json.loads(d.pop("kpis_json") or "{}")
        except Exception:
            d["kpis"] = {}
        out.append(d)
    return out


def get_run(run_id: int) -> Optional[dict]:
    with _conn() as c:
        row = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        assigns = c.execute(
            "SELECT task_id, resource_id, start, end FROM assignments"
            " WHERE run_id=? ORDER BY start", (run_id,)).fetchall()
        uns = c.execute(
            "SELECT task_id, reason FROM unscheduled WHERE run_id=?",
            (run_id,)).fetchall()
        for key in ("kpis_json", "meta_json", "scenario_ops"):
            raw = d.pop(key, None)
            try:
                d[{"kpis_json": "kpis", "meta_json": "meta",
                   "scenario_ops": "scenario_ops"}[key]] = \
                    json.loads(raw) if raw else None
            except Exception:
                pass
        d["assignments"] = [dict(a) for a in assigns]
        d["unscheduled"] = [dict(u) for u in uns]
        return d


def count_runs() -> int:
    with _conn() as c:
        return c.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
