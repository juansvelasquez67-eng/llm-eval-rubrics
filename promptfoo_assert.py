"""promptfoo custom assertion: score a live model output with this repo's rubric.

promptfoo calls get_assert(output, context) for every model response. Each
rubric criterion is also reported as a named score (1 = pass, 0 = fail), so
`promptfoo view` shows one column per criterion and `evalkit.labels` can export
the judge's verdicts for human labeling.

Judge: Claude by default; set EVAL_JUDGE=offline for a keyless smoke test.
"""
import json
import os
from pathlib import Path

from evalkit.judge import ClaudeJudge, KeywordJudge
from evalkit.run import grade_band, score_response

ROOT = Path(__file__).parent
_JUDGE = None


def _judge(rubric: dict):
    global _JUDGE
    if os.getenv("EVAL_JUDGE", "claude") == "offline":
        return KeywordJudge({c["description"]: c.get("offline_hint", []) for c in rubric["criteria"]})
    if _JUDGE is None:
        _JUDGE = ClaudeJudge()
    return _JUDGE


def get_assert(output: str, context: dict) -> dict:
    task = json.loads((ROOT / context["vars"]["task_file"]).read_text())
    rubric = json.loads((ROOT / "rubrics" / f"{task['rubric']}.json").read_text())
    r = score_response(task, rubric, output, _judge(rubric))
    failed = [c["id"] for c in r["criteria"] if c["status"] == "fail"]
    band = grade_band(r["score"], rubric["bands"])
    reason = f"{band}; failed: {', '.join(failed) or 'none'}"
    if r["needs_review"]:
        reason += f"; NEEDS REVIEW, judge error on: {', '.join(r['errors'])}"
    return {
        # A response the judge could not fully grade never passes silently.
        "pass": r["score"] >= rubric["bands"]["acceptable"] and not r["needs_review"],
        "score": r["score"],
        "reason": reason,
        "namedScores": {c["id"]: float(c["pass"]) for c in r["criteria"] if c["status"] != "error"},
    }
