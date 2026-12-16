"""promptfoo custom assertion: score a live model output with this repo's rubric.

promptfoo calls get_assert(output, context) for every model response.
"""
import json
from pathlib import Path

from evalkit.judge import ClaudeJudge
from evalkit.run import grade_band, score_response

ROOT = Path(__file__).parent


def get_assert(output: str, context: dict):
    task = json.loads((ROOT / context["vars"]["task_file"]).read_text())
    rubric = json.loads((ROOT / "rubrics" / f"{task['rubric']}.json").read_text())
    r = score_response(task, rubric, output, ClaudeJudge())
    failed = [c["id"] for c in r["criteria"] if not c["pass"]]
    return {"pass": r["score"] >= rubric["bands"]["acceptable"], "score": r["score"],
            "reason": f"{grade_band(r['score'], rubric['bands'])}; failed: {', '.join(failed) or 'none'}"}
