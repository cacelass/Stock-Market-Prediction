"""Tests for the feature-adoption gate (arXiv 2603.14288v2, adapt fragment).

The agentic/self-evolving factor engine from the paper does not transfer;
only its discipline does: a candidate feature must show out-of-sample gain
over the baseline on the *same* walk-forward folds, without a collapsing
worst fold, and must carry an explicit economic rationale before adoption.
These tests pin that gate behaviour deterministically.
"""

import numpy as np
import pytest

from inversion.backtest.walk_forward_framework import evaluate_feature_adoption

RATIONALE = "candidate captures overnight momentum reversal not in baseline features"


def test_clear_win_candidate_is_adopted():
    baseline = [0.50, 0.52, 0.48, 0.51]
    candidate = [0.53, 0.55, 0.51, 0.54]  # +0.03 on every fold

    out = evaluate_feature_adoption(baseline, candidate, rationale=RATIONALE)

    assert out["verdict"] == "adopt"
    assert out["adopt"] is True
    assert out["n_periods"] == 4
    assert out["deltas"] == pytest.approx([0.03, 0.03, 0.03, 0.03])
    assert out["per_period_deltas"] == out["deltas"]
    assert out["mean_delta"] == pytest.approx(0.03)
    assert out["median_delta"] == pytest.approx(0.03)
    assert out["worst_fold_delta"] == pytest.approx(0.03)
    assert out["reasons"] == []


def test_mean_win_but_worst_fold_collapse_is_rejected():
    baseline = [0.50, 0.50, 0.50, 0.50]
    candidate = [0.60, 0.60, 0.60, 0.30]  # mean +0.025, worst fold -0.20

    out = evaluate_feature_adoption(baseline, candidate, rationale=RATIONALE)

    assert out["verdict"] == "reject"
    assert out["adopt"] is False
    assert out["mean_delta"] == pytest.approx(0.025)
    assert out["median_delta"] == pytest.approx(0.10)
    assert out["worst_fold_delta"] == pytest.approx(-0.20)
    assert any("worst" in reason for reason in out["reasons"])


def test_worst_fold_drop_within_allowance_is_adopted():
    baseline = [0.50, 0.50, 0.50, 0.50]
    candidate = [0.60, 0.60, 0.60, 0.30]

    out = evaluate_feature_adoption(
        baseline,
        candidate,
        max_worst_fold_drop=0.25,
        rationale=RATIONALE,
    )

    assert out["verdict"] == "adopt"
    assert out["adopt"] is True


@pytest.mark.parametrize("rationale", [None, "", "   ", 123])
def test_missing_rationale_rejects_even_a_clear_win(rationale):
    baseline = [0.50, 0.50, 0.50]
    candidate = [0.55, 0.55, 0.55]

    out = evaluate_feature_adoption(baseline, candidate, rationale=rationale)

    assert out["verdict"] == "reject"
    assert out["adopt"] is False
    assert out["mean_delta"] == pytest.approx(0.05)
    assert any("rationale" in reason for reason in out["reasons"])


def test_nonfinite_pairs_are_filtered_before_comparison():
    baseline = [0.50, np.nan, 0.50, 0.50, 0.50]
    candidate = [0.53, 0.90, np.inf, 0.52, 0.54]

    out = evaluate_feature_adoption(baseline, candidate, rationale=RATIONALE)

    # pairs 1 (NaN baseline) and 2 (inf candidate) are dropped, order preserved
    assert out["n_periods"] == 3
    assert out["n_dropped_nonfinite"] == 2
    assert out["deltas"] == pytest.approx([0.03, 0.02, 0.04])
    assert out["mean_delta"] == pytest.approx(0.03)
    assert out["verdict"] == "adopt"


def test_length_mismatch_raises():
    with pytest.raises(ValueError, match="same length"):
        evaluate_feature_adoption([0.5, 0.5], [0.5], rationale=RATIONALE)


def test_min_periods_guard_rejects_short_history():
    baseline = [0.50, 0.50]
    candidate = [0.60, 0.60]  # clear win, but only 2 paired periods (< default 3)

    out = evaluate_feature_adoption(baseline, candidate, rationale=RATIONALE)

    assert out["verdict"] == "reject"
    assert out["adopt"] is False
    assert out["n_periods"] == 2
    assert any("min_periods" in reason for reason in out["reasons"])


def test_no_mean_improvement_is_rejected():
    scores = [0.50, 0.51, 0.52]

    out = evaluate_feature_adoption(scores, list(scores), rationale=RATIONALE)

    assert out["verdict"] == "reject"
    assert out["mean_delta"] == pytest.approx(0.0)
    assert any("mean" in reason for reason in out["reasons"])


def test_small_win_below_min_mean_delta_is_rejected():
    baseline = [0.50, 0.50, 0.50]
    candidate = [0.505, 0.505, 0.505]  # +0.005 mean, below the 0.01 minimum

    out = evaluate_feature_adoption(baseline, candidate, min_mean_delta=0.01, rationale=RATIONALE)

    assert out["verdict"] == "reject"
    assert any("mean" in reason for reason in out["reasons"])


def test_no_finite_pairs_rejects_without_stats():
    out = evaluate_feature_adoption([np.nan, np.nan], [0.5, 0.6], rationale=RATIONALE)

    assert out["verdict"] == "reject"
    assert out["n_periods"] == 0
    assert out["deltas"] == []
    assert out["mean_delta"] is None
    assert out["median_delta"] is None
    assert out["worst_fold_delta"] is None
    assert out["reasons"]


def test_invalid_thresholds_raise():
    with pytest.raises(ValueError):
        evaluate_feature_adoption([0.5], [0.6], min_periods=0, rationale=RATIONALE)
    with pytest.raises(ValueError):
        evaluate_feature_adoption([0.5], [0.6], max_worst_fold_drop=-0.1, rationale=RATIONALE)
