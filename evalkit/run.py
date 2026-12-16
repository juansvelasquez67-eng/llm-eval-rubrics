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
    results, total, earned, gate_failed = [], 0.0, 0.0, False
    for c in rubric["criteria"]:
        if "check" in c:
            fn = REGISTRY[c["check"]["name"]]
            source = task["prompt"] + "\n" + task["context"]  # numbers in the instructions count as given
            passed, detail = fn(response, source, **c["check"].get("params", {}))
            kind = "code"
        else:
            passed, detail = judge.grade(task["prompt"], task["context"], response, c["description"])
            kind = "judge"
        total += c["weight"]
        earned += c["weight"] if passed else 0
        gate_failed |= c.get("gate", False) and not passed
        results.append({"id": c["id"], "kind": kind, "weight": c["weight"], "pass": passed, "detail": detail})
    score = 0.0 if gate_failed else round(earned / total, 3)
    return {"score": score, "gate_failed": gate_failed, "criteria": results}


def grade_band(score: float, bands: dict) -> str:
    return next(name for name, floor in sorted(bands.items(), key=lambda kv: -kv[1]) if score >= floor)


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
            failed = [c["id"] for c in r["criteria"] if not c["pass"]]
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
