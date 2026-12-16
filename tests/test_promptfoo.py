"""The promptfoo glue: test generator and rubric assertion (offline judge, no key)."""
import json

import promptfoo_assert
from promptfoo_tests import generate_tests
from evalkit.judge import Verdict
from evalkit.run import ROOT


def test_generator_reads_prompts_from_tasks():
    tests = generate_tests()
    assert [t["vars"]["task_file"] for t in tests] == [f"tasks/{p.name}" for p in sorted((ROOT / "tasks").glob("*.json"))]
    for t in tests:
        task = json.loads((ROOT / t["vars"]["task_file"]).read_text())
        assert t["vars"]["prompt"] == task["prompt"] and t["vars"]["context"] == task["context"]


def _ctx(task_file="tasks/03_data_qa.json"):
    return {"vars": {"task_file": task_file}}


def test_assert_scores_a_reference_answer(monkeypatch):
    monkeypatch.setenv("EVAL_JUDGE", "offline")
    task = json.loads((ROOT / "tasks/03_data_qa.json").read_text())
    good = next(r["text"] for r in task["calibration_responses"] if r["human_grade"] == "excellent")
    out = promptfoo_assert.get_assert(good, _ctx())
    assert out["pass"] and out["score"] == 1.0
    assert set(out["namedScores"]) == {"grounded_numbers", "answers_question", "uses_rate_not_volume", "shows_rates", "length"}


def test_assert_never_passes_when_the_judge_errored(monkeypatch):
    class Broken:
        def grade(self, *a):
            return Verdict("error", "judge stopped early (stop_reason=max_tokens)")

    monkeypatch.setattr(promptfoo_assert, "_judge", lambda rubric: Broken())
    task = json.loads((ROOT / "tasks/03_data_qa.json").read_text())
    out = promptfoo_assert.get_assert(task["calibration_responses"][0]["text"], _ctx())
    assert not out["pass"] and "NEEDS REVIEW" in out["reason"]
    assert set(out["namedScores"]) == {"grounded_numbers", "length"}  # errored criteria are not reported as 0
