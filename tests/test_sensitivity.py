"""Sensitivity probes with scripted judges (no API)."""
from evalkit.judge import KeywordJudge, Verdict
from evalkit.run import load
from evalkit.sensitivity import PADDING, probe, report


class LengthLover:
    """A biased judge: passes anything long enough."""

    def grade(self, task, context, response, criterion):
        return Verdict("pass" if len(response) > 300 else "fail", "length")


def test_stable_judge_has_no_flips():
    tasks, rubrics = load("tasks"), load("rubrics")
    hints = {c["description"]: c.get("offline_hint", []) for r in rubrics.values() for c in r["criteria"]}
    judge = KeywordJudge(hints)  # deterministic and ignores layout; padding has no hint words
    stats = probe(tasks, rubrics, judge, judge)
    assert sum(s["n"] for s in stats.values()) > 0
    assert all(s["position_flips"] == 0 and s["verbosity_flips"] == 0 for s in stats.values())


def test_length_bias_is_detected():
    tasks, rubrics = load("tasks"), load("rubrics")
    stats = probe(tasks, rubrics, LengthLover(), LengthLover())
    assert sum(s["verbosity_to_pass"] for s in stats.values()) > 0
    assert "of which fail -> pass" in report(stats, "fake")
    assert len(PADDING) > 100
