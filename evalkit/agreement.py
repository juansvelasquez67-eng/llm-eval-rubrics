"""Judge-vs-human agreement: raw agreement and Cohen's kappa, overall and per criterion.

Raw agreement overstates quality when one label dominates (a judge that always
says "pass" agrees 90% with a human who passes 90% of answers). Cohen's kappa
corrects for that: 1 = perfect, 0 = no better than chance, < 0 = worse.
Rule of thumb (Landis & Koch): > 0.6 substantial, > 0.8 almost perfect.

    python -m evalkit.agreement calibration/labels.csv   # after filling human_pass
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from typing import Hashable, Sequence

ROOT = Path(__file__).resolve().parents[1]


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable], order: Sequence[Hashable] | None = None) -> float | None:
    """Cohen's kappa between two raters. With `order` (ordinal labels such as
    poor < acceptable < excellent) it is linearly weighted, so "excellent vs
    acceptable" costs less than "excellent vs poor". Returns None when kappa is
    undefined (fewer than 2 items, or both raters used one and the same label)."""
    if len(a) != len(b):
        raise ValueError("raters must label the same items")
    n = len(a)
    if n < 2:
        return None
    cats = list(order) if order else sorted(set(a) | set(b), key=str)
    idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)

    def w(i: int, j: int) -> float:  # disagreement weight
        return abs(i - j) / (k - 1) if order and k > 1 else float(i != j)

    pa, pb = Counter(a), Counter(b)
    observed = sum(w(idx[x], idx[y]) for x, y in zip(a, b)) / n
    expected = sum(w(idx[x], idx[y]) * pa[x] * pb[y] for x in cats for y in cats) / n**2
    if expected == 0:
        return None
    return round(1 - observed / expected, 3)


def agreement(a: Sequence, b: Sequence) -> float:
    return sum(x == y for x, y in zip(a, b)) / len(a) if a else 0.0


def per_criterion(rows: list[dict]) -> dict[str, dict]:
    """rows: {"criterion", "judge", "human"} with boolean verdicts. Rows without a
    human label (None) are skipped. Returns n, raw agreement, kappa and the two
    pass rates per criterion, plus "ALL" pooled over criteria."""
    groups: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    for r in rows:
        if r["human"] is None or r["judge"] is None:
            continue
        groups[r["criterion"]].append((r["judge"], r["human"]))
        groups["ALL"].append((r["judge"], r["human"]))
    out = {}
    for crit, pairs in groups.items():
        j, h = [p[0] for p in pairs], [p[1] for p in pairs]
        out[crit] = {"n": len(pairs), "agreement": round(agreement(j, h), 3), "kappa": cohen_kappa(j, h),
                     "judge_pass_rate": round(sum(j) / len(j), 3), "human_pass_rate": round(sum(h) / len(h), 3)}
    return out


def table(stats: dict[str, dict]) -> list[str]:
    lines = ["| criterion | n | agreement | Cohen's kappa | judge pass rate | human pass rate |",
             "|---|---:|---:|---:|---:|---:|"]
    for crit in sorted(stats, key=lambda c: (c == "ALL", c)):
        s = stats[crit]
        kappa = "n/a" if s["kappa"] is None else f"{s['kappa']:.2f}"
        name = "**all criteria**" if crit == "ALL" else crit
        lines.append(f"| {name} | {s['n']} | {s['agreement']:.0%} | {kappa} | "
                     f"{s['judge_pass_rate']:.0%} | {s['human_pass_rate']:.0%} |")
    return lines


def _bool(v: str) -> bool | None:
    v = (v or "").strip().lower()
    if v in ("1", "true", "pass", "yes", "y"):
        return True
    if v in ("0", "false", "fail", "no", "n"):
        return False
    return None


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("labels_csv", type=Path, help="CSV from `python -m evalkit.promptfoo_report labels`")
    p.add_argument("--out", type=Path, default=ROOT / "outputs" / "agreement_fresh.md")
    args = p.parse_args()
    with args.labels_csv.open(newline="", encoding="utf-8") as f:
        rows = [{"criterion": r["criterion"], "judge": _bool(r["judge_pass"]), "human": _bool(r["human_pass"])}
                for r in csv.DictReader(f)]
    labeled = sum(r["human"] is not None for r in rows)
    if not labeled:
        raise SystemExit(f"No human labels in {args.labels_csv}: fill the human_pass column (1/0) first.")
    lines = ["# Judge vs human agreement on fresh model responses", "",
             f"Source: `{args.labels_csv.name}` · labeled verdicts: {labeled} of {len(rows)}", ""]
    lines += table(per_criterion(rows))
    args.out.parent.mkdir(exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n")
    print(args.out.read_text())


if __name__ == "__main__":
    main()
