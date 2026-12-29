import json
from pathlib import Path

import pytest

from scheduler.ingestion import load_csv_dataset, load_json
from scheduler.models import SchedulingInput
from scheduler.validation import ValidationError, validate_input
from conftest import make_input, make_resource, make_task

DATA = Path(__file__).resolve().parent.parent / "data"


def test_load_sample_json():
    inp = load_json(DATA / "sample.json")
    assert isinstance(inp, SchedulingInput)
    assert len(inp.tasks) == 9
    assert len(inp.resources) == 4
    assert inp.config.horizon == 2880


def test_load_csv_dataset():
    inp = load_csv_dataset(DATA / "csv_sample")
    assert len(inp.tasks) == 4
    assert len(inp.resources) == 2
    # verify skill splitting and dependency parsing
    t2 = next(t for t in inp.tasks if t.task_id == "A2")
    assert t2.required_skills == ["field-work", "electrical"]
    assert t2.depends_on == ["A1"]


def test_validate_input_dict_roundtrip():
    inp = make_input(tasks=[make_task("A", 60)],
                     resources=[make_resource("R1")])
    raw = inp.model_dump(mode="json")
    # availability tuples become lists; pydantic accepts both
    out = validate_input(raw)
    assert out.tasks[0].task_id == "A"


def test_validation_error_on_bad_json_structure(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"config": {"horizon": -5}, "tasks": [],
                               "resources": []}))
    with pytest.raises(ValidationError):
        load_json(bad)
