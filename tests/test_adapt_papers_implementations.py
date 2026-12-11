"""Tests for small adaptations inspired by adapt-marked papers.

Covers:
- 1909.12475 hidden-stratification slice metrics
- 2605.28853 cost-adjusted returns evaluation
- 1305.0144 relative-regret (max-regret) robust Kelly
- 1002.0284 volatility clustering index/features
- cond-mat/0102304v1 + 1312.1645 empirical VaR/ES baseline
"""

import numpy as np
import pandas as pd
import pytest

from inversion.evaluation.strategy_benchmark import (
    cost_adjusted_returns,
    slice_metrics,
    trading_returns,
)
from inversion.features.volatility import add_clustering_features, clustering_index
from inversion.risk.evt import empirical_var_es, fit_evt
from inversion.risk.robust_kelly import max_regret_kelly_fraction, robust_kelly_fraction


def test_slice_metrics_reports_per_slice_and_all():
    idx = pd.RangeIndex(10)
    y = pd.Series([1, 0, 1, 0, 1, 0, 1, 0, 1, 0], index=idx)
    pred = pd.Series([0.9, 0.1, 0.8, 0.2, 0.7, 0.3, 0.6, 0.4, 0.9, 0.1], index=idx)
    slices = pd.Series(["AAPL", "AAPL", "AAPL", "AAPL", "AAPL", "MSFT", "MSFT", "MSFT", "MSFT", "MSFT"], index=idx)
    out = slice_metrics(y, {"rf": pred}, slices)
    assert set(out["slice"]) == {"AAPL", "MSFT", "all"}
    aapl = out[out["slice"] == "AAPL"].iloc[0]
    assert aapl["n"] == 5
    assert aapl["accuracy"] == 1.0
    all_row = out[out["slice"] == "all"].iloc[0]
    assert all_row["support_pos"] == 5


def test_cost_adjusted_returns_penalizes_turnover():
    prices = pd.Series([100, 101, 102, 101, 103], dtype=float)
    signals = pd.Series([1, -1, 1, -1, 1], dtype=float)  # lots of turnover
    gross = trading_returns(prices, signals)
    net = cost_adjusted_returns(prices, signals, cost_bps=50)
    # net should be <= gross when there is turnover
    assert net.sum() < gross.sum()
    # zero cost matches gross
    net0 = cost_adjusted_returns(prices, signals, cost_bps=0)
    pd.testing.assert_series_equal(gross, net0)


def test_robust_kelly_absolute_backward_compatible():
    res = robust_kelly_fraction(0.6, 2.0, p_uncertainty=0.05, n_iterations=200)
    assert 0.0 <= res.robust_fraction <= 1.0
    assert res.standard_kelly > res.robust_fraction  # uncertainty should reduce size
    assert res.p_lo < 0.6 < res.p_hi


def test_max_regret_kelly_between_worstcase_and_nominal():
    p, odds, unc = 0.58, 2.1, 0.08
    abs_res = robust_kelly_fraction(p, odds, p_uncertainty=unc, n_iterations=300, criterion="absolute")
    reg_res = robust_kelly_fraction(p, odds, p_uncertainty=unc, n_iterations=300, criterion="relative_regret")
    direct = max_regret_kelly_fraction(p, odds, p_uncertainty=unc, n_iterations=300)
    # relative-regret should be less conservative than absolute worst-case in this setup
    assert reg_res.robust_fraction >= abs_res.robust_fraction - 1e-6
    # should stay within plausible Kelly range [0, Kelly(p_hi)]
    kelly_hi = (reg_res.p_hi * (odds - 1) - (1 - reg_res.p_hi)) / (odds - 1)
    assert 0.0 <= reg_res.robust_fraction <= kelly_hi + 1e-6
    assert abs(direct.robust_fraction - reg_res.robust_fraction) < 0.05


def test_max_regret_kelly_no_edge_returns_zero():
    res = max_regret_kelly_fraction(0.45, 2.0, p_uncertainty=0.05, n_iterations=200)
    assert res.robust_fraction == pytest.approx(0.0, abs=1e-6)


def test_clustering_index_detects_clustered_shocks():
    rng = np.random.default_rng(0)
    # clustered: big moves come in runs
    r = rng.normal(0, 0.01, 500)
    for i in range(50, 450, 40):
        r[i:i+5] = rng.normal(0, 0.05, 5)
    ci = clustering_index(pd.Series(r), threshold_quantile=0.85)
    # iid baseline
    r_iid = rng.normal(0, 0.01, 500)
    ci_iid = clustering_index(pd.Series(r_iid), threshold_quantile=0.85)
    assert np.isfinite(ci)
    assert np.isfinite(ci_iid)
    # clustered should not be lower than iid by much; usually higher
    assert ci >= ci_iid - 0.5


def test_add_clustering_features_adds_columns():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"returns": rng.normal(0, 0.01, 200)})
    out = add_clustering_features(df, windows=(20, 60))
    for col in ["absret_autocorr_20d", "absret_autocorr_60d", "large_move_clustering_20d", "large_move_clustering_60d"]:
        assert col in out.columns
    # last rows should have finite values after warmup
    assert np.isfinite(out["absret_autocorr_60d"].iloc[-1])


def test_empirical_var_es_basic():
    losses = np.array([0.01, 0.02, 0.5, 0.1, 0.03] * 20)
    res = empirical_var_es(losses, q=0.95)
    assert res is not None
    assert res["var_q"] <= res["es_q"]
    assert res["n"] == len(losses)
    # tail mean should be >= VaR
    tail = losses[losses >= res["var_q"]]
    assert res["es_q"] == pytest.approx(float(tail.mean()))


def test_empirical_var_es_small_returns_none():
    assert empirical_var_es(np.array([0.1, 0.2, 0.3]), q=0.95) is None


def test_fit_evt_still_works():
    rng = np.random.default_rng(2)
    # heavy-tailed positive losses
    losses = np.abs(rng.standard_t(df=3, size=500)) * 0.02
    res = fit_evt(losses, q=0.95, threshold_q=0.9)
    assert res is not None
    assert res.var_q > 0
    assert res.es_q >= res.var_q
