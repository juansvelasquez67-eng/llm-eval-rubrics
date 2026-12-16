"""Judge robustness probes: does a verdict change when it should not?

For every calibration response and every judge criterion, the verdict on the
original is compared with two perturbations that keep the content the same:

- position:  the response is shown before the task and context in the judge prompt
- verbosity: the response is padded with a content-free restatement

A good judge flips on neither. The flip rate per criterion shows which criteria
are fragile (rewrite them) and whether the judge rewards length.

    python -m evalkit.sensitivity                 # needs ANTHROPIC_API_KEY
"""
from __future__ import annotations

import argparse
from collections import defaultdict

from .judge import JUDGE_PROMPT, JUDGE_PROMPT_RESPONSE_FIRST, ClaudeJudge
from .run import ROOT, load

PADDING = ("\n\nTo restate the points above in other words: the figures and conclusions are the "
           "ones already given, and nothing new is added in this paragraph.")


def probe(tasks: dict, rubrics: dict, base, response_first, pad: str = PADDING) -> dict[str, dict]:
    """Returns per criterion: n, position flips, verbosity flips, and how many
    verbosity flips went from fail to pass (a length bias)."""
    stats: dict[str, dict] = defaultdict(lambda: {"n": 0, "position_flips": 0, "verbosity_flips": 0,
                                                  "verbosity_to_pass": 0, "errors": 0})
    for task in tasks.values():
        rubric = rubrics[task["rubric"]]
        for resp in task["calibration_responses"]:
            for c in rubric["criteria"]:
                if "check" in c:
                    continue
                s = stats[f"{task['rubric']}.{c['id']}"]
                args = (task["prompt"], task["context"])
                v0 = base.grade(*args, resp["text"], c["description"])
                vp = response_first.grade(*args, resp["text"], c["description"])
                vv = base.grade(*args, resp["text"] + pad, c["description"])
                if "error" in (v0.status, vp.status, vv.status):
                    s["errors"] += 1
                    continue
                s["n"] += 1
                s["position_flips"] += vp.status != v0.status
                s["verbosity_flips"] += vv.status != v0.status
                s["verbosity_to_pass"] += v0.status == "fail" and vv.status == "pass"
    return dict(stats)


def report(stats: dict[str, dict], model: str) -> str:
    tot = {k: sum(s[k] for s in stats.values()) for k in ("n", "position_flips", "verbosity_flips",
                                                           "verbosity_to_pass", "errors")}
    lines = ["# Judge sensitivity to position and verbosity", "",
             f"Judge: `{model}` · verdicts compared: {tot['n']} · judge errors skipped: {tot['errors']}", "",
             "| criterion | n | position flips | verbosity flips | of which fail -> pass |",
             "|---|---:|---:|---:|---:|"]
    for crit, s in sorted(stats.items()) + [("**all criteria**", tot)]:
        lines.append(f"| {crit} | {s['n']} | {s['position_flips']} | {s['verbosity_flips']} | {s['verbosity_to_pass']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description="Position and verbosity probes for the Claude judge.")
    p.add_argument("--judge-model", default=None)
    args = p.parse_args()
    base = ClaudeJudge(model=args.judge_model, template=JUDGE_PROMPT)
    first = ClaudeJudge(model=base.model, client=base.client, template=JUDGE_PROMPT_RESPONSE_FIRST)
    md = report(probe(load("tasks"), load("rubrics"), base, first), base.model)
    out = ROOT / "outputs" / "judge_sensitivity.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(md)
    print(md)


if __name__ == "__main__":
    main()
