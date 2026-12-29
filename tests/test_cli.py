import json
from pathlib import Path

from scheduler.cli import main

DATA = Path(__file__).resolve().parent.parent / "data"


def test_cli_json(capsys):
    rc = main(["--json", str(DATA / "sample.json")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Validation: PASS" in out
    assert "T8" in out  # unscheduled task is reported
    assert '"scheduled_tasks": 7' in out


def test_cli_csv(capsys):
    rc = main(["--csv-dir", str(DATA / "csv_sample")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Validation: PASS" in out
    assert '"total_tasks": 4' in out
