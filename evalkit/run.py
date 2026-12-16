"""Score responses with weighted rubrics and check the rubric against human grades.

    python -m evalkit.run              # offline (deterministic checks + keyword judge)
    python -m evalkit.run --judge claude
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .checks import REGISTRY
from .judge import ClaudeJudge, KeywordJudge

ROOT = Path(__file__).resolve().parents[1]


def load(folder: str) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text()) for p in sorted((ROOT / folder).glob("*.json"))}


def score_response(task: dict, rubric: dict, response: str, judge) -> dict:
    """Weighted score in [0, 1]. A failed gate zeroes it. Criteria the judge could
    not grade (status "error") are left out of the denominator and the response is
    flagged `needs_review`, so infrastructure problems never lower a score silently."""
    results, total, earned, gate_failed = [], 0.0, 0.0, False
    for c in rubric["criteria"]:
        if "check" in c:
            fn = REGISTRY[c["check"]["name"]]
            source = task["prompt"] + "\n" + task["context"]  # numbers in the instructions count as given
            passed, detail = fn(response, source, **c["check"].get("params", {}))
            status, kind = ("pass" if passed else "fail"), "code"
        else:
            v = judge.grade(task["prompt"], task["context"], response, c["description"])
            status, detail, kind = v.status, v.reason, "judge"
        if status != "error":
            total += c["weight"]
            earned += c["weight"] if status == "pass" else 0
            gate_failed |= c.get("gate", False) and status == "fail"
        results.append({"id": c["id"], "kind": kind, "weight": c["weight"], "status": status,
                        "pass": status == "pass", "detail": detail})
    errors = [r["id"] for r in results if r["status"] == "error"]
    score = 0.0 if gate_failed or not total else round(earned / total, 3)
    return {"score": score, "gate_failed": gate_failed, "needs_review": bool(errors),
            "errors": errors, "criteria": results}


def grade_band(score: float, bands: dict) -> str:
    """Highest band whose floor the score reaches. Rubrics must define a band with floor 0."""
    for name, floor in sorted(bands.items(), key=lambda kv: -kv[1]):
        if score >= floor:
            return name
    raise ValueError(f"score {score} is below every band floor {bands}; add a band with floor 0")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--judge", choices=["offline", "claude"], default="offline")
    args = p.parse_args()
    rubrics, tasks = load("rubrics"), load("tasks")

    rows, agree = [], 0
    for tid, task in tasks.items():
        rubric = rubrics[task["rubric"]]
        hints = {c["description"]: c.get("offline_hint", []) for c in rubric["criteria"]}
        judge = ClaudeJudge() if args.judge == "claude" else KeywordJudge(hints)
        for resp in task["calibration_responses"]:
            r = score_response(task, rubric, resp["text"], judge)
            band = grade_band(r["score"], rubric["bands"])
            agree += band == resp["human_grade"]
            failed = [c["id"] for c in r["criteria"] if c["status"] == "fail"]
            failed += [f"{e} (judge error)" for e in r["errors"]]
            rows.append((tid, resp["id"], r["score"], band, resp["human_grade"], ", ".join(failed) or "-"))

    lines = ["# Rubric calibration report", "",
             f"Judge: `{args.judge}` · Responses: {len(rows)} · Agreement with human grade: "
             f"**{agree}/{len(rows)} ({agree / len(rows):.0%})**", "",
             "| task | response | score | rubric grade | human grade | failed criteria |",
             "|---|---|---:|---|---|---|"]
    lines += [f"| {t} | {r} | {s:.2f} | {b} | {h} | {f} |" for t, r, s, b, h, f in rows]
    out = ROOT / "outputs" / f"calibration_{args.judge}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())


if __name__ == "__main__":
    main()
