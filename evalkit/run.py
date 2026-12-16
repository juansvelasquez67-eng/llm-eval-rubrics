"""Score responses with weighted rubrics and check the rubric against reference grades.

    python -m evalkit.run              # offline (deterministic checks + keyword judge)
    python -m evalkit.run --judge claude
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agreement import cohen_kappa, per_criterion, table as agreement_table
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


def calibrate(judge_name: str, judge_model: str | None = None) -> str:
    """Score every calibration response and compare with the reference grades.
    Returns the Markdown report."""
    rubrics, tasks = load("rubrics"), load("tasks")
    claude = ClaudeJudge(model=judge_model) if judge_name == "claude" else None

    rows, bands_h, bands_r, crit_rows, review = [], [], [], [], 0
    band_order: dict[str, float] = {}
    for tid, task in tasks.items():
        rubric = rubrics[task["rubric"]]
        band_order.update(rubric["bands"])
        hints = {c["description"]: c.get("offline_hint", []) for c in rubric["criteria"]}
        judge = claude or KeywordJudge(hints)
        for resp in task["calibration_responses"]:
            r = score_response(task, rubric, resp["text"], judge)
            band = grade_band(r["score"], rubric["bands"])
            review += r["needs_review"]
            if not r["needs_review"]:  # an ungraded criterion would bias the band
                bands_r.append(band)
                bands_h.append(resp["human_grade"])
            # Optional per-criterion human labels: {"criterion_id": true/false}
            for c in r["criteria"]:
                if c["id"] in resp.get("human_labels", {}) and c["status"] != "error":
                    crit_rows.append({"criterion": f"{task['rubric']}.{c['id']}", "judge": c["pass"],
                                      "human": bool(resp["human_labels"][c["id"]])})
            failed = [c["id"] for c in r["criteria"] if c["status"] == "fail"]
            failed += [f"{e} (judge error)" for e in r["errors"]]
            rows.append((tid, resp["id"], r["score"], band, resp["human_grade"], ", ".join(failed) or "-"))

    agree = sum(a == b for a, b in zip(bands_r, bands_h))
    order = sorted(band_order, key=band_order.get)
    kappa = cohen_kappa(bands_r, bands_h, order=order)
    model = f" (`{claude.model}`)" if claude else ""
    lines = ["# Rubric calibration report", "",
             f"Judge: `{judge_name}`{model} · Responses: {len(rows)} · Agreement with reference grade: "
             f"**{agree}/{len(bands_r)} ({agree / max(len(bands_r), 1):.0%})** · "
             f"Cohen's kappa (linear-weighted, {' < '.join(order)}): "
             f"**{'n/a' if kappa is None else f'{kappa:.2f}'}**"]
    if review:
        lines.append(f"\n{review} response(s) had judge errors and are excluded from agreement; see failed criteria.")
    lines += ["", "| task | response | score | rubric grade | reference grade | failed criteria |",
              "|---|---|---:|---|---|---|"]
    lines += [f"| {t} | {r} | {s:.2f} | {b} | {h} | {f} |" for t, r, s, b, h, f in rows]
    lines += ["", "## Per-criterion agreement with human labels", ""]
    if crit_rows:
        lines += agreement_table(per_criterion(crit_rows))
    else:
        lines.append("No per-criterion human labels in `tasks/*.json` (`human_labels`). "
                     "Per-criterion agreement on fresh model responses: `python -m evalkit.agreement`.")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--judge", choices=["offline", "claude"], default="offline")
    p.add_argument("--judge-model", default=None, help="Claude model id for --judge claude (default: JUDGE_MODEL or claude-haiku-5-5)")
    args = p.parse_args()
    report = calibrate(args.judge, args.judge_model)
    out = ROOT / "outputs" / f"calibration_{args.judge}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report)
    print(report)


if __name__ == "__main__":
    main()
