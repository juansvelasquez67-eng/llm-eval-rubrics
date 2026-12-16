"""Deterministic checks. Cheap, exact, and the first line of any rubric.

Every check returns (passed: bool, detail: str).
"""
from __future__ import annotations

import re

# A number token. Ordinals ("3rd", "21st") are not quantities, so they are skipped.
NUM = re.compile(r"(?<![\w.])[-+\u2212]?\$?\d[\d,]*(?:\.\d+)?%?(?!\d|st\b|nd\b|rd\b|th\b)")
# Clauses inside the source: a line, a ';'-separated part or a sentence. Derived numbers are
# only built from pairs that sit in the same clause ("churn 4.8% vs 3.1%", "LATAM | 600 | 66"),
# so unrelated figures (a "20-minute call" and "5 minutes") cannot combine into a fake "300%".
CLAUSE = re.compile(r"[\n;]|(?<=[.!?])\s+")


def _norm_number(tok: str) -> str:
    return tok.replace("$", "").replace(",", "").lstrip("+-\u2212").rstrip("%.")


def _value(tok: str) -> float | None:
    try:
        return float(_norm_number(tok))
    except ValueError:
        return None


def _decimals(tok: str) -> int:
    n = _norm_number(tok)
    return len(n.split(".")[1]) if "." in n else 0


def _derived(values: list[float]) -> set[float]:
    """Numbers a careful analyst can compute from two source numbers a and b:
    share a/b (as % and as ratio), absolute difference a-b ("+1.7 pts") and
    relative change (a-b)/b ("fell 5.3%"). Signs are dropped: the response says
    "fell" or "rose" in words."""
    out: set[float] = set()
    for a in values:
        for b in values:
            if a == b or not b:
                continue
            out |= {abs(a / b * 100), abs(a / b), abs(a - b), abs((a - b) / b * 100)}
    return out


def _is_year(tok: str) -> bool:
    return tok.isdigit() and 1900 <= int(tok) <= 2100


def _matches(tok: str, candidates: set[float]) -> bool:
    """A response number matches a candidate when the candidate, rounded to the
    precision the response used, gives the same value (11 matches 11.0, 5.3 matches 5.34)."""
    v, d = _value(tok), _decimals(tok)
    return v is not None and any(round(c, d) == v for c in candidates)


def word_limit(response: str, context: str, max_words: int) -> tuple[bool, str]:
    n = len(response.split())
    return n <= max_words, f"{n} words (limit {max_words})"


def must_include(response: str, context: str, terms: list[str]) -> tuple[bool, str]:
    missing = [t for t in terms if t.lower() not in response.lower()]
    return not missing, "all present" if not missing else f"missing: {', '.join(missing)}"


def must_not_include(response: str, context: str, terms: list[str]) -> tuple[bool, str]:
    found = [t for t in terms if t.lower() in response.lower()]
    return not found, "none found" if not found else f"found: {', '.join(found)}"


def numbers_grounded(response: str, context: str, ignore: list[str] | None = None,
                     ignore_years: bool = True, derive_scope: str = "clause") -> tuple[bool, str]:
    """Every number in the response must be in the source or be derivable from two
    source numbers (share, ratio, difference or relative change; see `_derived`).
    Anything else is invented.

    Params: `ignore` lists tokens that never count (e.g. ["24/7"] parts),
    `ignore_years` skips plain 1900-2100 integers ("Q4 2026"), `derive_scope` is
    "clause" (pairs in the same line/sentence, default) or "all" (any two numbers)."""
    ignored = {_norm_number(t) for t in (ignore or [])}
    exact = {v for v in map(_value, NUM.findall(context)) if v is not None}
    groups = [context] if derive_scope == "all" else CLAUSE.split(context)
    derived: set[float] = set()
    for g in groups:
        derived |= _derived([abs(v) for v in map(_value, NUM.findall(g)) if v is not None])
    invented = sorted({t for t in NUM.findall(response)
                       if _norm_number(t) not in ignored
                       and not (ignore_years and _is_year(_norm_number(t)) and "%" not in t)
                       and _value(t) not in exact
                       and not _matches(t, derived)})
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
