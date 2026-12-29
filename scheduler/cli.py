"""Command-line entry point: run the greedy scheduler on a dataset."""

from __future__ import annotations

import argparse
import json
import sys
import time

from .engine import solve_greedy
from .ingestion import load_csv_dataset, load_json
from .metrics import compute_kpis
from .validator import validate_schedule


def _fmt_min(m: int) -> str:
    """Format absolute minutes as day.hh:mm."""
    day = m // 1440
    rem = m % 1440
    return f"d{day} {rem // 60:02d}:{rem % 60:02d}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="schedule",
        description="Task Scheduler Optimization Platform (Phase 1 greedy)",
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--json", help="Path to SchedulingInput JSON file")
    src.add_argument("--csv-dir", help="Directory with tasks.csv/resources.csv")
    args = p.parse_args(argv)

    inp = load_json(args.json) if args.json else load_csv_dataset(args.csv_dir)

    t0 = time.perf_counter()
    result = solve_greedy(inp)
    elapsed = time.perf_counter() - t0

    report = validate_schedule(inp, result)
    kpis = compute_kpis(inp, result)

    print(f"Engine: {result.engine}   Runtime: {elapsed*1000:.1f} ms")
    print(f"Validation: {'PASS' if report.ok else 'FAIL'}")
    for e in report.errors:
        print(f"  ERROR: {e}")
    print()
    print("Assignments:")
    for a in sorted(result.assignments, key=lambda x: (x.start, x.task_id)):
        print(f"  {a.task_id:>10} -> {a.resource_id:<8} "
              f"{_fmt_min(a.start)} - {_fmt_min(a.end)}")
    if result.unscheduled:
        print("Unscheduled:")
        for u in result.unscheduled:
            print(f"  {u.task_id:>10}  ({u.reason})")
    print()
    print("KPIs:")
    print(json.dumps(kpis.model_dump(), indent=2))
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
