"""Rubrics and tasks are data; validate them like code."""
import inspect
import json

import jsonschema
import pytest

from evalkit.checks import REGISTRY
from evalkit.run import ROOT, load

SCHEMA = json.loads((ROOT / "evalkit" / "rubric.schema.json").read_text())
RUBRICS, TASKS = load("rubrics"), load("tasks")


@pytest.mark.parametrize("name", sorted(RUBRICS))
def test_rubric_matches_schema_and_semantics(name):
    rubric = RUBRICS[name]
    jsonschema.validate(rubric, SCHEMA)
    assert 0 in rubric["bands"].values(), "a band with floor 0 is required"
    ids = [c["id"] for c in rubric["criteria"]]
    assert len(ids) == len(set(ids)), "criterion ids must be unique"
    for c in rubric["criteria"]:
        if "check" in c:
            fn = REGISTRY[c["check"]["name"]]  # KeyError = unknown check
            inspect.signature(fn).bind("response", "context", **c["check"].get("params", {}))


def test_schema_rejects_bad_rubrics():
    bad = {"name": "x", "bands": {"acceptable": 0.6, "poor": 0}, "criteria": [{"id": "a", "weight": 0, "description": "abc"}]}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, SCHEMA)


@pytest.mark.parametrize("tid", sorted(TASKS))
def test_task_points_to_a_rubric_and_uses_its_grades(tid):
    task = TASKS[tid]
    bands = RUBRICS[task["rubric"]]["bands"]
    assert task["prompt"] and task["context"]
    for r in task["calibration_responses"]:
        assert r["human_grade"] in bands
