from evalkit.checks import (ends_with_question_or_cta, max_bullets, must_not_include, numbers_grounded,
                            word_limit)
from evalkit.run import grade_band, load, score_response
from evalkit.judge import KeywordJudge

CTX = "NA | 2,000 | 160\nLATAM | 600 | 66"


def test_numbers_from_source_pass():
    assert numbers_grounded("LATAM closed 66 deals from 600 leads.", CTX)[0]


def test_derived_percentage_passes_but_invented_fails():
    assert numbers_grounded("LATAM converted 11% (66/600).", CTX)[0]
    ok, detail = numbers_grounded("LATAM converted 15% and grew 300%.", CTX)
    assert not ok and "15%" in detail and "300%" in detail


def test_thousand_separators_are_normalized():
    assert numbers_grounded("NA had 2000 leads", CTX)[0]


def test_simple_checks():
    assert word_limit("one two three", "", 3)[0]
    assert not word_limit("one two three four", "", 3)[0]
    assert not must_not_include("A revolutionary tool", "", ["revolutionary"])[0]
    assert ends_with_question_or_cta("Text.\nWorth a call next week?", "")[0]
    assert max_bullets("- a\n- b", "", 3)[0]
    assert not max_bullets("no bullets here", "", 3)[0]


def test_gate_criterion_zeroes_the_score():
    rubric = {"criteria": [{"id": "g", "weight": 1, "gate": True, "description": "x", "check": {"name": "numbers_grounded"}},
                           {"id": "w", "weight": 9, "description": "y", "check": {"name": "word_limit", "params": {"max_words": 99}}}]}
    task = {"prompt": "", "context": "10 apples"}
    r = score_response(task, rubric, "We sold 12 apples", KeywordJudge({}))
    assert r["gate_failed"] and r["score"] == 0


def test_bands():
    bands = {"excellent": 0.85, "acceptable": 0.6, "poor": 0.0}
    assert grade_band(0.9, bands) == "excellent"
    assert grade_band(0.6, bands) == "acceptable"
    assert grade_band(0.1, bands) == "poor"


def test_every_task_points_to_a_rubric():
    rubrics, tasks = load("rubrics"), load("tasks")
    assert all(t["rubric"] in rubrics for t in tasks.values())


def test_band_without_zero_floor_raises_a_clear_error():
    import pytest
    with pytest.raises(ValueError, match="floor 0"):
        grade_band(0.1, {"excellent": 0.85, "acceptable": 0.6})


# Regression cases from the external review: legitimate derived figures were flagged as invented.
SUBS = ("November vs October: new subscribers 1,240 vs 1,310; monthly churn 4.8% vs 3.1%; "
        "ARPU $42 vs $41; support tickets about billing 380 vs 150.")


def test_absolute_difference_in_points_is_grounded():
    assert numbers_grounded("Churn rose 1.7 pts to 4.8%.", SUBS)[0]


def test_relative_change_is_grounded():
    assert numbers_grounded("New subscribers fell 5.3% (1,240 vs 1,310).", SUBS)[0]


def test_ratio_is_grounded():
    assert numbers_grounded("Billing tickets grew 2.5x, from 150 to 380.", SUBS)[0]


def test_years_and_ordinals_are_ignored_by_default():
    assert numbers_grounded("In Q4 2026 churn rose for the 3rd month to 4.8%.", SUBS)[0]
    ok, detail = numbers_grounded("Churn in 2026 was 4.8%.", SUBS, ignore_years=False)
    assert not ok and "2026" in detail


def test_ignore_param_skips_listed_tokens():
    assert numbers_grounded("Support is 24/7 and churn is 4.8%.", SUBS, ignore=["24", "7"])[0]


def test_invented_figures_still_fail():
    ok, detail = numbers_grounded("Churn cost about $50,000 and fell 12%.", SUBS)
    assert not ok and "$50,000" in detail and "12%" in detail


def test_numbers_from_unrelated_clauses_do_not_combine():
    # (20 - 5) / 5 = 300%, but "20-minute" and "5 minutes" are different facts.
    src = "Goal: get a 20-minute call.\nOur product routes leads to reps in under 5 minutes."
    assert not numbers_grounded("It grew pipeline 300%.", src)[0]
    assert numbers_grounded("It grew pipeline 300%.", src, derive_scope="all")[0]
