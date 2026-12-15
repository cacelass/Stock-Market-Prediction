"""Tests for add_mean_reversion_features (2406.17155v1 adaptation)."""
import numpy as np
import pandas as pd
import pytest

from inversion.features.market_features import add_mean_reversion_features

MR_PREFIXES = ("mr_residual", "mr_distance_to_mean", "mr_zscore", "mr_ar1", "mr_half_life")


def _mean_reverting_df(n=300, seed=0):
    """AR(1) around 100 with phi=0.3: fast reversion to the mean."""
    rng = np.random.default_rng(seed)
    x = np.empty(n)
    x[0] = 100.0
    for i in range(1, n):
        x[i] = 100.0 + 0.3 * (x[i - 1] - 100.0) + rng.normal(0.0, 2.0)
    return pd.DataFrame({"close": x})


def _trending_df(n=300, seed=0):
    """Random walk with positive drift: deviations persist (no reversion)."""
    rng = np.random.default_rng(seed)
    close = 100.0 + np.cumsum(rng.normal(0.3, 1.0, size=n))
    return pd.DataFrame({"close": close})


def _mr_columns(out, w):
    return [f"{p}_{w}d" for p in MR_PREFIXES]


def test_zscore_distance_and_residual_signs_follow_deviation():
    # 25 bars at 100, then a single spike/dip in the last bar.
    for last_close, sign in [(120.0, 1.0), (80.0, -1.0)]:
        df = pd.DataFrame({"close": [100.0] * 25 + [last_close]})
        out = add_mean_reversion_features(df, windows=(20,))
        row = out.iloc[-1]
        assert np.sign(row["mr_residual_20d"]) == sign
        assert np.sign(row["mr_zscore_20d"]) == sign
        assert np.sign(row["mr_distance_to_mean_20d"]) == sign
        assert row["mr_distance_to_mean_20d"] == pytest.approx(
            row["mr_residual_20d"] / out["close"].iloc[-20:].mean()
        )


def test_flat_series_is_safe_no_inf():
    df = pd.DataFrame({"close": [100.0] * 60})
    out = add_mean_reversion_features(df, windows=(20,))
    # zero rolling std -> z-score NaN (not inf); residual/distance are 0.
    assert out["mr_zscore_20d"].iloc[-1] != out["mr_zscore_20d"].iloc[-1]  # NaN
    assert out["mr_residual_20d"].iloc[-1] == 0.0
    assert out["mr_distance_to_mean_20d"].iloc[-1] == 0.0
    for col in _mr_columns(out, 20):
        assert not np.isinf(out[col].dropna()).any()


def test_columns_warmup_and_input_not_mutated():
    df = _mean_reverting_df(120)
    out = add_mean_reversion_features(df, windows=(20, 60))

    for w in (20, 60):
        for col in _mr_columns(out, w):
            assert col in out.columns
        # rolling warmup: first bar has no full window yet
        assert pd.isna(out[f"mr_zscore_{w}d"].iloc[0])
        assert out[f"mr_zscore_{w}d"].iloc[w + 5:].notna().all()

    assert "mr_zscore_20d" not in df.columns  # input untouched
    assert "close" in out.columns


def test_half_life_finite_clamped_and_shorter_when_mean_reverting():
    mr = add_mean_reversion_features(_mean_reverting_df(), windows=(20, 60))
    trend = add_mean_reversion_features(_trending_df(), windows=(20, 60))

    for out in (mr, trend):
        for w in (20, 60):
            hl = out[f"mr_half_life_{w}d"]
            defined = hl.dropna()
            assert len(defined) > 0
            assert np.isfinite(defined).all()
            assert defined.between(1.0, float(w)).all()
            # AR(1) proxy stays a correlation-like quantity
            phi = out[f"mr_ar1_{w}d"].dropna()
            assert phi.between(-1.0, 1.0).all()

    # tail behaviour: fast reversion should read as shorter half-life
    # and lower AR(1) persistence than a drifting series.
    assert mr["mr_half_life_20d"].iloc[-100:].median() < trend["mr_half_life_20d"].iloc[-100:].median()
    assert mr["mr_ar1_20d"].iloc[-100:].mean() < trend["mr_ar1_20d"].iloc[-100:].mean()


def test_no_lookahead_future_changes_do_not_alter_past():
    df = _mean_reverting_df(120)
    cutoff = 80
    perturbed = df.copy()
    perturbed.loc[perturbed.index > cutoff, "close"] *= 3.0

    base = add_mean_reversion_features(df, windows=(20, 60))
    after = add_mean_reversion_features(perturbed, windows=(20, 60))

    mr_cols = [c for c in base.columns if c.startswith("mr_")]
    assert mr_cols
    pd.testing.assert_frame_equal(
        base[mr_cols].iloc[: cutoff + 1],
        after[mr_cols].iloc[: cutoff + 1],
    )
    # sanity: the perturbation really does change later features
    changed = (base[mr_cols].iloc[cutoff + 1:] != after[mr_cols].iloc[cutoff + 1:]).any().any()
    assert changed


def test_missing_price_column_returns_copy_unchanged():
    df = pd.DataFrame({"volume": [1.0, 2.0, 3.0]})
    out = add_mean_reversion_features(df, windows=(20,))
    assert list(out.columns) == ["volume"]
    assert not any(c.startswith("mr_") for c in out.columns)
