"""Tests for pass-3 adapt-paper implementations (evaluation/backtest/risk).

Covers:
- 1408.2462v1 VaR/ES horizon time-scaling (sqrt vs linear)
- 0810.1922v1 look-ahead/leakage guard for walk-forward splits
- 1712.05031v1 market-timing break-even hit rate / expected value
"""

import numpy as np
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier

from inversion.backtest.walk_forward_framework import (
    validate_no_lookahead,
    walk_forward_validate,
)
from inversion.evaluation.strategy_benchmark import (
    break_even_hit_rate,
    timing_expected_value,
)
from inversion.risk.evt import empirical_var_es, fit_evt, scale_var_es_horizon


def test_scale_var_es_horizon_sqrt_and_linear():
    out_sqrt = scale_var_es_horizon(0.01, 0.015, horizon_days=5, method="sqrt")
    assert out_sqrt["horizon_days"] == 5
    assert out_sqrt["scale_factor"] == pytest.approx(np.sqrt(5))
    assert out_sqrt["var_h"] == pytest.approx(0.01 * np.sqrt(5))
    assert out_sqrt["es_h"] == pytest.approx(0.015 * np.sqrt(5))

    out_lin = scale_var_es_horizon(0.01, 0.015, horizon_days=5, method="linear")
    assert out_lin["scale_factor"] == pytest.approx(5.0)
    assert out_lin["var_h"] == pytest.approx(0.05)
    # linear (dependence/clustered bound) must be >= sqrt for horizon>1
    assert out_lin["var_h"] >= out_sqrt["var_h"]
    assert out_lin["es_h"] >= out_sqrt["es_h"]


def test_scale_var_es_horizon_one_day_identity_and_validation():
    out = scale_var_es_horizon(0.02, 0.03, horizon_days=1, method="sqrt")
    assert out["var_h"] == pytest.approx(0.02)
    assert out["es_h"] == pytest.approx(0.03)

    with pytest.raises(ValueError):
        scale_var_es_horizon(0.02, horizon_days=0)
    with pytest.raises(ValueError):
        scale_var_es_horizon(-0.01, horizon_days=5)
    with pytest.raises(ValueError):
        scale_var_es_horizon(0.01, method="bad")


def test_scale_var_es_horizon_integrates_with_evt_outputs():
    rng = np.random.default_rng(7)
    losses = np.abs(rng.standard_t(df=3, size=800)) * 0.01
    evt = fit_evt(losses, q=0.95, threshold_q=0.9)
    assert evt is not None
    scaled = scale_var_es_horizon(evt.var_q, evt.es_q, horizon_days=5, method="sqrt")
    assert scaled["var_h"] > 0
    assert scaled["es_h"] >= scaled["var_h"] * 0.5  # sanity: ES stays in same ballpark

    emp = empirical_var_es(losses, q=0.95)
    assert emp is not None
    scaled_emp = scale_var_es_horizon(emp["var_q"], emp["es_q"], horizon_days=5, method="linear")
    assert scaled_emp["var_h"] >= emp["var_q"]


def _make_df(n=260):
    rng = np.random.default_rng(42)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    x = rng.normal(size=n)
    y = (x > 0).astype(int)
    return pd.DataFrame({"x": x, "y": y}, index=idx)


def test_validate_no_lookahead_accepts_real_walk_forward_output():
    df = _make_df()
    res = walk_forward_validate(
        df,
        ["x"],
        "y",
        model_factory=lambda: DummyClassifier(strategy="most_frequent"),
        train_size=100,
        test_size=30,
        step_size=30,
        embargo=5,
    )
    assert not res.empty
    report = validate_no_lookahead(res, min_embargo=5, index=df.index)
    assert report["ok"] is True
    assert report["n_periods"] == len(res)
    assert report["violations"] == []


def test_validate_no_lookahead_detects_overlap_and_bad_embargo():
    bad = pd.DataFrame(
        [
            {
                "period": 0,
                "train_start": "2020-01-01",
                "train_end": "2020-02-01",
                "test_start": "2020-01-20",  # overlaps train
                "test_end": "2020-02-10",
            }
        ]
    )
    with pytest.raises(ValueError, match="look-ahead/leakage"):
        validate_no_lookahead(bad)

    # no overlap but embargo too small for given index
    idx = pd.date_range("2020-01-01", periods=30, freq="B")
    borderline = pd.DataFrame(
        [
            {
                "period": 0,
                "train_start": idx[0],
                "train_end": idx[9],
                "test_start": idx[10],  # gap_rows = 0
                "test_end": idx[19],
            }
        ]
    )
    with pytest.raises(ValueError, match="look-ahead/leakage"):
        validate_no_lookahead(borderline, min_embargo=2, index=idx)

    # same split is ok when embargo requirement matches
    ok = validate_no_lookahead(borderline, min_embargo=0, index=idx)
    assert ok["ok"] is True


def test_break_even_hit_rate_and_timing_ev():
    # symmetric payoff -> 50%
    assert break_even_hit_rate(0.02, 0.02) == pytest.approx(0.5)
    # 2% win vs 1% loss => need 1/3
    assert break_even_hit_rate(0.02, 0.01) == pytest.approx(1 / 3)
    # costs raise the required hit rate
    no_cost = break_even_hit_rate(0.02, 0.01, cost_per_trade=0.0)
    with_cost = break_even_hit_rate(0.02, 0.01, cost_per_trade=0.001)
    assert with_cost > no_cost

    ev = timing_expected_value(0.5, 0.02, 0.01, cost_per_trade=0.0)
    assert ev == pytest.approx(0.5 * 0.02 - 0.5 * 0.01)
    assert timing_expected_value(1 / 3, 0.02, 0.01) == pytest.approx(0.0, abs=1e-12)

    with pytest.raises(ValueError):
        break_even_hit_rate(0.0, 0.01)
    with pytest.raises(ValueError):
        timing_expected_value(1.2, 0.02, 0.01)
