"""Fail CI unless the promptfoo smoke run graded every task with the rubric assertion."""
import json
import sys

results = json.load(open(sys.argv[1]))["results"]["results"]
assert len(results) == 3, f"expected 3 test cases, got {len(results)}"
for r in results:
    assert r.get("failureReason") != 2, f"promptfoo error: {r.get('error')}"
    assert "grounded_numbers" in (r.get("namedScores") or {}), f"rubric assertion did not run: {r.get('vars')}"
print(f"smoke ok: {len(results)} responses graded by the rubric assertion")
