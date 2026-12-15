"""Tests for the Wasserstein-DRO robust Kelly comparator (PAPER-0229).

Deterministic, numpy-only: no randomness anywhere in this file.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from inversion.risk.robust_kelly import (
    robust_kelly_fraction,
    wasserstein_kelly_fraction,
    wasserstein_kelly_from_win_loss,
    wasserstein_kelly_result,
)

# Binary edge with an interior classic-Kelly optimum:
# win +0.5 with prob 0.55, loss -0.5 with prob 0.45 ->
# f* = (p*a - (1-p)*b) / (a*b) = 0.10 / 0.5 = 0.20 (a = b = 0.5).
EDGE = np.array([0.5] * 55 + [-0.5] * 45, dtype=float)


def test_robust_fraction_not_above_classic():
    classic = wasserstein_kelly_fraction(EDGE, epsilon=0.0)
    robust = wasserstein_kelly_fraction(EDGE, epsilon=0.5)
    assert classic == pytest.approx(0.20, abs=0.002)
    assert 0.0 <= robust <= classic
    assert robust < classic


def test_epsilon_zero_recovers_classic_in_result():
    res = wasserstein_kelly_result(EDGE, epsilon=0.0)
    assert res.robust_fraction == res.classic_fraction
    assert res.robust_fraction == pytest.approx(0.20, abs=0.002)
    assert res.n_samples == EDGE.size


def test_robust_mean_shifted_down_by_epsilon_times_dispersion():
    res = wasserstein_kelly_result(EDGE, epsilon=0.25)
    assert res.dispersion == pytest.approx(float(np.std(EDGE)), abs=1e-12)
    assert res.empirical_mean == pytest.approx(float(np.mean(EDGE)), abs=1e-12)
    assert res.robust_mean == pytest.approx(
        res.empirical_mean - 0.25 * res.dispersion, abs=1e-12
    )
    assert math.isfinite(res.robust_log_growth)


def test_monotone_nonincreasing_in_epsilon():
    epsilons = [0.0, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0]
    fractions = [wasserstein_kelly_fraction(EDGE, epsilon=e) for e in epsilons]
    assert all(math.isfinite(f) for f in fractions)
    for larger_eps_fraction, smaller_eps_fraction in zip(fractions[1:], fractions):
        assert larger_eps_fraction <= smaller_eps_fraction + 1e-12
    # A large enough ambiguity radius wipes out this edge entirely.
    assert fractions[-1] == 0.0


def test_all_losses_give_zero():
    losses = np.array([-1.0, -0.2, -0.05], dtype=float)
    assert wasserstein_kelly_fraction(losses, epsilon=0.0) == 0.0
    assert wasserstein_kelly_fraction(losses, epsilon=1.0) == 0.0
    res = wasserstein_kelly_result(losses, epsilon=0.5)
    assert res.robust_fraction == 0.0
    assert res.classic_fraction == 0.0


def test_empty_returns_give_zero():
    assert wasserstein_kelly_fraction([], epsilon=0.5) == 0.0
    assert wasserstein_kelly_fraction(np.array([], dtype=float)) == 0.0
    res = wasserstein_kelly_result([], epsilon=0.5)
    assert res.robust_fraction == 0.0
    assert res.classic_fraction == 0.0
    assert res.n_samples == 0
    assert math.isfinite(res.robust_log_growth)


def test_constant_returns_are_finite():
    # Constant positive: no dispersion to penalise, optimum sits at fmax.
    pos = wasserstein_kelly_result(np.full(20, 0.05), epsilon=0.5, fmax=0.8)
    assert math.isfinite(pos.robust_fraction)
    assert 0.0 <= pos.robust_fraction <= 0.8
    assert pos.robust_fraction == pytest.approx(0.8)
    assert pos.dispersion == pytest.approx(0.0, abs=1e-12)

    # Constant zero / negative: no edge, fraction 0 and finite.
    assert wasserstein_kelly_fraction(np.zeros(10), epsilon=0.5) == 0.0
    assert wasserstein_kelly_fraction(np.full(10, -0.05), epsilon=0.5) == 0.0


def test_fraction_bounded_by_fmax():
    for epsilon in (0.0, 0.1, 0.5, 1.0):
        f = wasserstein_kelly_fraction(EDGE, epsilon=epsilon, fmax=0.05)
        assert 0.0 <= f <= 0.05


def test_win_loss_variant_matches_classic_formula_at_epsilon_zero():
    classic = wasserstein_kelly_from_win_loss(
        p_win=0.55, win_return=0.5, loss_return=-0.5, epsilon=0.0
    )
    assert classic == pytest.approx(0.20, abs=0.002)

    robust = wasserstein_kelly_from_win_loss(
        p_win=0.55, win_return=0.5, loss_return=-0.5, epsilon=0.5
    )
    assert 0.0 <= robust <= classic
    assert math.isfinite(robust)


def test_deterministic_repeated_calls():
    first = wasserstein_kelly_fraction(EDGE, epsilon=0.1)
    second = wasserstein_kelly_fraction(EDGE, epsilon=0.1)
    assert first == second


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        wasserstein_kelly_fraction(EDGE, epsilon=-0.1)
    with pytest.raises(ValueError):
        wasserstein_kelly_from_win_loss(p_win=1.5, win_return=0.5)


def test_existing_robust_kelly_api_preserved():
    res = robust_kelly_fraction(0.6, 2.0, p_uncertainty=0.05)
    assert 0.0 <= res.robust_fraction <= res.standard_kelly
