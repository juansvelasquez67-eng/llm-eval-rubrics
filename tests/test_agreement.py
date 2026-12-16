import pytest

from evalkit.agreement import cohen_kappa, per_criterion
from evalkit.run import calibrate


def test_kappa_textbook_example():
    # 50 items: yes/yes 20, yes/no 5, no/yes 10, no/no 15 -> po 0.70, pe 0.50, kappa 0.40
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert cohen_kappa(a, b) == pytest.approx(0.4)


def test_kappa_perfect_chance_and_undefined():
    assert cohen_kappa([True, False, True], [True, False, True]) == 1.0
    assert cohen_kappa([True, False], [False, True]) == -1.0
    assert cohen_kappa([True, True], [True, True]) is None  # one label only: undefined
    assert cohen_kappa([True], [True]) is None


def test_linear_weighted_kappa_penalizes_near_misses_less():
    order = ["poor", "acceptable", "excellent"]
    human = ["poor", "acceptable", "excellent"]
    near, far = ["poor", "excellent", "excellent"], ["excellent", "acceptable", "excellent"]
    assert cohen_kappa(near, human, order=order) == pytest.approx(0.667, abs=1e-3)
    assert cohen_kappa(near, human, order=order) > cohen_kappa(far, human, order=order)


def test_high_raw_agreement_can_hide_a_useless_judge():
    human = [True] * 9 + [False]
    always_pass = [True] * 10
    stats = per_criterion([{"criterion": "tone", "judge": j, "human": h} for j, h in zip(always_pass, human)])
    assert stats["tone"]["agreement"] == 0.9 and stats["tone"]["kappa"] == 0.0


def test_per_criterion_skips_unlabeled_rows_and_pools_all():
    rows = [{"criterion": "a", "judge": True, "human": True}, {"criterion": "a", "judge": False, "human": None},
            {"criterion": "b", "judge": False, "human": True}]
    s = per_criterion(rows)
    assert s["a"]["n"] == 1 and s["b"]["agreement"] == 0 and s["ALL"]["n"] == 2


def test_offline_calibration_reports_kappa():
    report = calibrate("offline")
    assert "9/9 (100%)" in report and "Cohen's kappa" in report and "**1.00**" in report
