"""Cobertura de inversion/risk/probability_lower_bound.py."""

import math

import pytest

from inversion.risk.probability_lower_bound import (
    CalibrationBin,
    fit_calibration_table,
    jeffreys_lower_bound,
    lower_bound_probability,
    overconfidence_for,
    wilson_lower_bound,
)


# ── CalibrationBin ──────────────────────────────────────────────────────────

def test_calibration_bin_overconfidence():
    b = CalibrationBin(lo=0.3, hi=0.4, n=10, mean_p=0.36, win_rate=0.30, se=0.05)
    assert b.overconfidence == pytest.approx(0.06)


# ── fit_calibration_table ──────────────────────────────────────────────────

def test_fit_table_length_mismatch_raises():
    with pytest.raises(ValueError, match="misma longitud"):
        fit_calibration_table([0.1, 0.2], [True])


def test_fit_table_empty_returns_empty():
    assert fit_calibration_table([], []) == []


def test_fit_table_two_bins_hand_computed():
    # Bin [0, 0.5): p=0.2 (win), p=0.4 (loss) → mean_p=0.3, win=0.5
    # Bin [0.5, 1.0]: p=0.6 (win), p=1.0 (win)  → mean_p=0.8, win=1.0
    table = fit_calibration_table(
        [0.2, 0.4, 0.6, 1.0], [True, False, True, True], n_bins=2
    )
    assert len(table) == 2
    lo, hi = table
    assert (lo.lo, lo.hi) == (0.0, 0.5)
    assert lo.n == 2
    assert lo.mean_p == pytest.approx(0.3)
    assert lo.win_rate == pytest.approx(0.5)
    assert lo.se == pytest.approx(math.sqrt(max(0.25, 1e-9) / 2))
    assert (hi.lo, hi.hi) == (0.5, 1.0)
    assert hi.n == 2
    assert hi.mean_p == pytest.approx(0.8)
    assert hi.win_rate == pytest.approx(1.0)


def test_fit_table_skips_empty_bins():
    table = fit_calibration_table([0.05], [True], n_bins=10)
    assert len(table) == 1
    assert table[0].lo == 0.0


def test_fit_table_clamps_n_bins_to_at_least_one():
    table = fit_calibration_table([0.3, 0.8], [True, False], n_bins=0)
    assert len(table) == 1
    assert table[0].lo == 0.0 and table[0].hi == 1.0


# ── overconfidence_for ─────────────────────────────────────────────────────

def test_overconfidence_for_matching_bin():
    table = [CalibrationBin(lo=0.2, hi=0.4, n=5, mean_p=0.35, win_rate=0.2, se=0.1)]
    over, se = overconfidence_for(0.3, table)
    assert over == pytest.approx(0.15)
    assert se == pytest.approx(0.1)


def test_overconfidence_for_empty_table():
    assert overconfidence_for(0.3, []) == (0.0, 0.0)


def test_overconfidence_for_p_one_uses_last_bin():
    table = [CalibrationBin(lo=0.8, hi=1.0, n=5, mean_p=0.9, win_rate=0.8, se=0.05)]
    over, se = overconfidence_for(1.0, table)
    assert over == pytest.approx(0.1)
    assert se == pytest.approx(0.05)


def test_overconfidence_negative_is_clipped_to_zero():
    table = [CalibrationBin(lo=0.2, hi=0.4, n=5, mean_p=0.2, win_rate=0.4, se=0.1)]
    over, _ = overconfidence_for(0.3, table)
    assert over == 0.0


# ── wilson_lower_bound ─────────────────────────────────────────────────────

def test_wilson_n_non_positive_returns_zero():
    assert wilson_lower_bound(0.5, 0) == 0.0
    assert wilson_lower_bound(0.5, -3) == 0.0


def test_wilson_p_one_hand_computed():
    # p=1 → centre = 1 + z²/2n, margin = z²/2n → resultado = 1 / (1 + z²/n)
    z, n = 1.64, 10
    assert wilson_lower_bound(1.0, n, z=z) == pytest.approx(n / (n + z * z))


def test_wilson_p_zero_is_zero():
    assert wilson_lower_bound(0.0, 20) == pytest.approx(0.0)


def test_wilson_is_below_point_estimate_and_grows_with_n():
    p = 0.5
    lb_small = wilson_lower_bound(p, 10)
    lb_big = wilson_lower_bound(p, 1000)
    assert 0.0 <= lb_small < p
    assert lb_small < lb_big < p


def test_wilson_clips_probability_outside_unit_interval():
    assert wilson_lower_bound(-0.5, 10) == pytest.approx(wilson_lower_bound(0.0, 10))
    assert wilson_lower_bound(1.5, 10) == pytest.approx(wilson_lower_bound(1.0, 10))


# ── jeffreys_lower_bound ──────────────────────────────────────────────────

def test_jeffreys_n_non_positive_returns_zero():
    assert jeffreys_lower_bound(3, 0) == 0.0


def test_jeffreys_hand_computed():
    # k=5, n=10 → p=(5+0.5)/11, se=sqrt(p(1-p)/11)
    k, n, z = 5, 10, 1.64
    p = (k + 0.5) / (n + 1.0)
    se = math.sqrt(p * (1.0 - p) / (n + 1.0))
    assert jeffreys_lower_bound(k, n, z=z) == pytest.approx(p - z * se)


def test_jeffreys_clips_k_to_valid_range():
    low = jeffreys_lower_bound(-5, 10)
    high = jeffreys_lower_bound(50, 10)
    assert low == pytest.approx(jeffreys_lower_bound(0, 10))
    assert high == pytest.approx(jeffreys_lower_bound(10, 10))


def test_jeffreys_never_negative():
    assert jeffreys_lower_bound(0, 1, z=10.0) == 0.0


# ── lower_bound_probability ───────────────────────────────────────────────

def test_lower_bound_without_inputs_returns_p_model_clipped():
    assert lower_bound_probability(0.42) == pytest.approx(0.42)
    assert lower_bound_probability(-1.0) == 0.0
    assert lower_bound_probability(2.0) == 1.0


def test_lower_bound_with_table_subtracts_overconfidence_and_se():
    table = [CalibrationBin(lo=0.2, hi=0.4, n=10, mean_p=0.35, win_rate=0.30, se=0.05)]
    z = 1.64
    expected = max(0.0, 0.3 - 0.05 - z * 0.05)
    assert lower_bound_probability(0.3, table=table, z=z) == pytest.approx(expected)


def test_lower_bound_with_n_effective_applies_wilson_floor():
    p = lower_bound_probability(0.5, n_effective=100)
    assert p == pytest.approx(wilson_lower_bound(0.5, 100))
    assert p < 0.5


def test_lower_bound_combines_table_and_wilson():
    table = [CalibrationBin(lo=0.2, hi=0.4, n=10, mean_p=0.35, win_rate=0.30, se=0.0)]
    p_after_table = 0.3 - 0.05
    expected = min(p_after_table, wilson_lower_bound(p_after_table, 50))
    assert lower_bound_probability(0.3, table=table, n_effective=50) == pytest.approx(expected)


def test_lower_bound_ignores_non_positive_n_effective():
    assert lower_bound_probability(0.5, n_effective=0) == pytest.approx(0.5)
