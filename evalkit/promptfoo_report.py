"""Turn a promptfoo results file into evidence: a model comparison and a label sheet.

    python -m evalkit.promptfoo_report summary outputs/promptfoo_results.json
        -> outputs/live_run_summary.md: per model pass rate, mean rubric score,
           mean latency, tokens and cost; per task scores; judge-error count.
    python -m evalkit.promptfoo_report labels outputs/promptfoo_results.json
        -> calibration/labels_<date>.csv: one row per (model response, judge
           criterion) with the judge's verdict and an empty human_pass column.
           Fill it in blind (hide judge_pass), then run `python -m evalkit.agreement`.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]


def load_results(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    return data["results"]["results"]


def _provider(r: dict) -> str:
    p = r.get("provider") or {}
    return p.get("label") or p.get("id") or "?"


def _task(r: dict) -> str:
    return Path((r.get("vars") or {}).get("task_file", "?")).stem


def summary(results: list[dict], source: str) -> str:
    by_model: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_model[_provider(r)].append(r)
    tasks = sorted({_task(r) for r in results})

    lines = ["# Live model comparison (promptfoo)", "",
             f"Source: `{source}` · {len(results)} responses · {len(by_model)} models · {len(tasks)} tasks", "",
             "| model | pass rate | mean rubric score | mean latency (s) | tokens | cost (USD) | needs review |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for model, rs in sorted(by_model.items()):
        tokens = sum((r.get("response") or {}).get("tokenUsage", {}).get("total", 0) or 0 for r in rs)
        cost = sum(r.get("cost") or 0 for r in rs)
        review = sum("NEEDS REVIEW" in ((r.get("gradingResult") or {}).get("reason") or "")
                     or any("NEEDS REVIEW" in (c.get("reason") or "")
                            for c in (r.get("gradingResult") or {}).get("componentResults", []))
                     for r in rs)
        lines.append(f"| {model} | {sum(bool(r.get('success')) for r in rs) / len(rs):.0%} | "
                     f"{mean(r.get('score') or 0 for r in rs):.2f} | "
                     f"{mean((r.get('latencyMs') or 0) for r in rs) / 1000:.1f} | {tokens:,} | {cost:.4f} | {review} |")
    lines += ["", "Rubric score per task:", "", "| model | " + " | ".join(tasks) + " |",
              "|---|" + "---:|" * len(tasks)]
    for model, rs in sorted(by_model.items()):
        cell = {_task(r): f"{r.get('score') or 0:.2f}" for r in rs}
        lines.append(f"| {model} | " + " | ".join(cell.get(t, "-") for t in tasks) + " |")
    lines += ["", "Cost and latency are promptfoo's measurements for the answering model only; "
              "judge calls are not included."]
    return "\n".join(lines) + "\n"


def label_rows(results: list[dict]) -> list[dict]:
    """One row per judge criterion of each response. Code checks are left out:
    they are deterministic, the open question is whether the LLM judge agrees with a human."""
    rubrics = {p.stem: json.loads(p.read_text()) for p in (ROOT / "rubrics").glob("*.json")}
    rows = []
    for i, r in enumerate(results):
        task_file = (r.get("vars") or {}).get("task_file")
        if not task_file:
            continue
        task = json.loads((ROOT / task_file).read_text())
        rubric = rubrics[task["rubric"]]
        named = r.get("namedScores") or (r.get("gradingResult") or {}).get("namedScores") or {}
        output = (r.get("response") or {}).get("output", "")
        for c in rubric["criteria"]:
            if "check" in c:
                continue
            verdict = named.get(c["id"])
            rows.append({"response_id": f"{_task(r)}#{i}", "model": _provider(r), "task": _task(r),
                         "criterion": f"{task['rubric']}.{c['id']}", "criterion_text": c["description"],
                         "response": output if isinstance(output, str) else json.dumps(output),
                         "judge_pass": "" if verdict is None else int(verdict >= 0.5), "human_pass": ""})
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description="Summaries and label sheets from promptfoo results.")
    p.add_argument("command", choices=["summary", "labels"])
    p.add_argument("results", type=Path, help="promptfoo eval -o <file>.json")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    results = load_results(args.results)
    if args.command == "summary":
        out = args.out or ROOT / "outputs" / "live_run_summary.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text(summary(results, args.results.name))
        print(out.read_text())
    else:
        out = args.out or ROOT / "calibration" / f"labels_{date.today():%Y%m%d}.csv"
        out.parent.mkdir(exist_ok=True)
        rows = label_rows(results)
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["criterion", "judge_pass", "human_pass"])
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
