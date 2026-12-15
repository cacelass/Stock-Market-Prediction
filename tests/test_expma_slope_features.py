"""Tests for add_expma_slope_features (PAPER-0673, arXiv 2306.07928v1).

Narrowed adaptation: only the trailing EXPMA trend-line slope / rate-of-
change features from the paper's Price Portfolio Forecasting Model.
Mean-variance Monte Carlo allocation is explicitly out of scope.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from inversion.features.market_features import add_expma_slope_features


def _trending(n: int = 120) -> pd.DataFrame:
    # Deterministic uptrend with a small periodic wiggle (no RNG).
    close = 100.0 + np.arange(n, dtype=float) + 0.5 * np.sin(np.arange(n) / 3.0)
    return pd.DataFrame({"close": close})


def _flat(n: int = 120) -> pd.DataFrame:
    return pd.DataFrame({"close": np.full(n, 100.0)})


def test_trending_series_has_positive_slope_features():
    out = add_expma_slope_features(_trending(), spans=(12, 26))
    for span in (12, 26):
        assert (f"expma_{span}" in out.columns)
        assert (f"expma_slope_{span}" in out.columns)
        assert (f"expma_slope_price_{span}" in out.columns)
        assert (f"expma_slope_std_{span}" in out.columns)
        assert (f"expma_roc_{span}" in out.columns)
        tail = out.iloc[-20:]
        assert (tail[f"expma_slope_{span}"] > 0).all()
        assert (tail[f"expma_slope_price_{span}"] > 0).all()
        assert (tail[f"expma_slope_std_{span}"] > 0).all()
        assert (tail[f"expma_roc_{span}"] > 0).all()
        # EXPMA level trails below price on a rising series.
        assert (tail[f"expma_{span}"] < tail["close"]).all()


def test_flat_series_has_zero_slope_features():
    out = add_expma_slope_features(_flat(), spans=(12, 26))
    for span in (12, 26):
        # expma of a constant series is that constant; every diff/ROC is 0.
        assert np.allclose(out[f"expma_{span}"].dropna(), 100.0)
        assert np.allclose(out[f"expma_slope_{span}"].dropna(), 0.0)
        assert np.allclose(out[f"expma_slope_price_{span}"].dropna(), 0.0)
        assert np.allclose(out[f"expma_roc_{span}"].dropna(), 0.0)
        # std-normalized slope is 0/0 on a flat series -> NaN, never inf.
        assert not np.isinf(out[f"expma_slope_std_{span}"].to_numpy()).any()


def test_no_lookahead_future_tampering_does_not_change_past():
    df = _trending()
    base = add_expma_slope_features(df, spans=(12, 26))
    tampered = df.copy()
    tampered.loc[tampered.index[-10:], "close"] = 9999.0
    out = add_expma_slope_features(tampered, spans=(12, 26))
    cols = [c for c in base.columns if c.startswith("expma")]
    past = slice(0, -10)
    pd.testing.assert_frame_equal(
        base[cols].iloc[past].reset_index(drop=True),
        out[cols].iloc[past].reset_index(drop=True),
    )
    # Sanity: tampering really did change the tail.
    assert not np.allclose(
        base["expma_slope_12"].iloc[-1], out["expma_slope_12"].iloc[-1])


def test_missing_column_returns_unchanged_copy():
    df = pd.DataFrame({"open": [1.0, 2.0, 3.0]})
    out = add_expma_slope_features(df, spans=(12,))
    pd.testing.assert_frame_equal(out, df)
    assert out is not df
    # Mutating the result must not leak into the caller's frame.
    out.loc[out.index[0], "open"] = 42.0
    assert df.loc[df.index[0], "open"] == 1.0


def test_warmup_is_finite_safe_and_original_unchanged():
    df = _trending(n=15)
    out = add_expma_slope_features(df, spans=(12, 26))
    assert list(df.columns) == ["close"]
    new_cols = [c for c in out.columns if c.startswith("expma")]
    assert len(new_cols) == 10  # 5 features x 2 spans
    arr = out[new_cols].to_numpy(dtype=float)
    assert not np.isinf(arr).any()
    # After a couple of bars the level/slope are defined and finite.
    assert np.isfinite(out["expma_12"].iloc[5])
    assert np.isfinite(out["expma_slope_12"].iloc[5])


def test_custom_price_column_and_span():
    df = pd.DataFrame({"adj_close": 50.0 + np.arange(80, dtype=float)})
    out = add_expma_slope_features(
        df, price_col="adj_close", spans=(20,))
    assert "expma_20" in out.columns
    assert (out["expma_slope_20"].iloc[-10:] > 0).all()
    assert (out["expma_roc_20"].iloc[-10:] > 0).all()
