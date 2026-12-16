"""Deterministic checks. Cheap, exact, and the first line of any rubric.

Every check returns (passed: bool, detail: str).
"""
from __future__ import annotations

import re

NUM = re.compile(r"(?<![\w.])[-+]?\$?\d[\d,]*(?:\.\d+)?%?")


def _norm_number(tok: str) -> str:
    return tok.replace("$", "").replace(",", "").replace("+", "").rstrip("%").rstrip(".")


def word_limit(response: str, context: str, max_words: int) -> tuple[bool, str]:
    n = len(response.split())
    return n <= max_words, f"{n} words (limit {max_words})"


def must_include(response: str, context: str, terms: list[str]) -> tuple[bool, str]:
    missing = [t for t in terms if t.lower() not in response.lower()]
    return not missing, "all present" if not missing else f"missing: {', '.join(missing)}"


def must_not_include(response: str, context: str, terms: list[str]) -> tuple[bool, str]:
    found = [t for t in terms if t.lower() in response.lower()]
    return not found, "none found" if not found else f"found: {', '.join(found)}"


def _derived_percentages(values: list[float]) -> set[str]:
    """Percentages a careful analyst could compute from two source numbers (a / b)."""
    out = set()
    for a in values:
        for b in values:
            if b and 0 < a < b:
                pct = a / b * 100
                out |= {f"{round(pct)}", f"{pct:.1f}", f"{round(b / a, 1)}"}
    return out


def numbers_grounded(response: str, context: str) -> tuple[bool, str]:
    """Every number in the response must come from the source, or be a simple
    percentage of two source numbers (e.g. 66 / 600 = 11%). Anything else is invented."""
    raw = [_norm_number(t) for t in NUM.findall(context)]
    source = set(raw) | _derived_percentages([float(x) for x in raw if x.replace(".", "", 1).isdigit()])
    invented = sorted({t for t in NUM.findall(response) if _norm_number(t) not in source})
    return not invented, "all numbers found in source" if not invented else f"not in source: {', '.join(invented)}"


def ends_with_question_or_cta(response: str, context: str) -> tuple[bool, str]:
    last = response.strip().splitlines()[-1] if response.strip() else ""
    tail = " ".join(response.strip().split()[-40:]).lower()
    ok = "?" in tail or any(k in tail for k in ("book", "schedule", "reply", "call", "meeting", "let me know"))
    return ok, "has a clear next step" if ok else f"no next step near the end: {last[:60]!r}"


def max_bullets(response: str, context: str, n: int) -> tuple[bool, str]:
    bullets = [l for l in response.splitlines() if l.strip().startswith(("-", "*", "•"))]
    return 0 < len(bullets) <= n, f"{len(bullets)} bullets (expected 1-{n})"


REGISTRY = {f.__name__: f for f in (word_limit, must_include, must_not_include, numbers_grounded,
                                    ends_with_question_or_cta, max_bullets)}
