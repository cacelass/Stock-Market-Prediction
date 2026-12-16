"""Tests for add_trend_ratio_features (scale-invariant trend ratios)."""

import numpy as np
import pandas as pd
import pytest

from inversion.features.trend_ratios import add_trend_ratio_features

FEATURE_COLUMNS = [
    "ret_ma20",
    "ret_ma50",
    "ret_ma200",
    "ma50_ma200",
    "price_rolling_max_20",
    "price_rolling_max_60",
    "price_rolling_max_252",
    "price_rolling_min_20",
    "price_rolling_min_60",
    "price_rolling_min_252",
    "bb_position_ratio",
]


def test_explicit_ma_columns_give_exact_ratios():
    df = pd.DataFrame(
        {
            "close": [110.0, 90.0, 100.0],
            "ma_50": [100.0, 100.0, 0.0],
            "ma_200": [88.0, 100.0, 0.0],
        }
    )
    out = add_trend_ratio_features(df)

    assert out["ret_ma50"].tolist()[:2] == pytest.approx([0.1, -0.1])
    assert out["ret_ma200"].tolist()[:2] == pytest.approx([0.25, -0.1])
    assert out["ma50_ma200"].iloc[0] == pytest.approx(100.0 / 88.0 - 1.0)
    assert out["ma50_ma200"].iloc[1] == pytest.approx(0.0)
    # denominador cero -> NaN, nunca inf
    assert np.isnan(out["ret_ma50"].iloc[2])
    assert np.isnan(out["ma50_ma200"].iloc[2])


def test_computed_moving_averages_when_absent():
    prices = np.arange(1.0, 21.0)  # 1..20
    out = add_trend_ratio_features(pd.DataFrame({"close": prices}))

    assert out["ret_ma20"].iloc[-1] == pytest.approx(20.0 / prices.mean() - 1.0)
    # ventanas más largas siguen en warmup
    assert pd.isna(out["ret_ma50"].iloc[-1])
    assert pd.isna(out["ret_ma200"].iloc[-1])


def test_rolling_max_min_exact_on_monotonic_series():
    up = add_trend_ratio_features(pd.DataFrame({"close": np.arange(1.0, 31.0)}))
    # creciente: la barra actual es el máximo de la ventana -> drawdown 0
    assert up["price_rolling_max_20"].iloc[-1] == pytest.approx(0.0)
    # última barra (precio 30): mínimo de la ventana (índices 10..29) = 11
    assert up["price_rolling_min_20"].iloc[-1] == pytest.approx(30.0 / 11.0 - 1.0)
    # barra intermedia 25: ventana índices 6..25 -> valores 7..26
    assert up["price_rolling_max_20"].iloc[25] == pytest.approx(0.0)
    assert up["price_rolling_min_20"].iloc[25] == pytest.approx(26.0 / 7.0 - 1.0)

    down = add_trend_ratio_features(pd.DataFrame({"close": np.arange(20.0, 0.0, -1.0)}))
    assert down["price_rolling_min_20"].iloc[-1] == pytest.approx(0.0)
    assert down["price_rolling_max_20"].iloc[-1] == pytest.approx(1.0 / 20.0 - 1.0)


def test_bb_position_ratio_prefers_existing_bands_and_guards_zero_width():
    df = pd.DataFrame(
        {
            "close": [105.0, 100.0],
            "bb_upper": [110.0, 100.0],
            "bb_lower": [100.0, 100.0],
        }
    )
    out = add_trend_ratio_features(df)

    assert out["bb_position_ratio"].iloc[0] == pytest.approx(0.5)
    assert np.isnan(out["bb_position_ratio"].iloc[1])  # ancho cero


def test_bb_position_ratio_fallback_bands():
    prices = np.arange(1.0, 21.0)
    out = add_trend_ratio_features(pd.DataFrame({"close": prices}))

    mid = prices.mean()
    std = prices.std(ddof=1)  # rolling(20).std() de pandas usa ddof=1
    upper, lower = mid + 2.0 * std, mid - 2.0 * std
    expected = (prices[-1] - lower) / (upper - lower)
    assert out["bb_position_ratio"].iloc[-1] == pytest.approx(expected)


def test_constant_series_ratios_zero_and_bb_nan():
    out = add_trend_ratio_features(pd.DataFrame({"close": [100.0] * 300}))
    row = out.iloc[-1]

    for col in FEATURE_COLUMNS:
        if col == "bb_position_ratio":
            continue
        assert row[col] == pytest.approx(0.0), col
    assert np.isnan(row["bb_position_ratio"])  # anchura cero


def test_no_lookahead_future_changes_do_not_alter_past():
    rng = np.random.default_rng(0)
    close = 100.0 + np.cumsum(rng.normal(0.0, 1.0, size=120))
    df = pd.DataFrame({"close": close})
    cutoff = 80
    perturbed = df.copy()
    perturbed.loc[perturbed.index > cutoff, "close"] *= 3.0

    base = add_trend_ratio_features(df)
    after = add_trend_ratio_features(perturbed)

    pd.testing.assert_frame_equal(
        base[FEATURE_COLUMNS].iloc[: cutoff + 1],
        after[FEATURE_COLUMNS].iloc[: cutoff + 1],
    )
    # sanity: la perturbación sí cambia el futuro
    assert base["price_rolling_max_20"].iloc[100] != after["price_rolling_max_20"].iloc[100]


def test_missing_price_column_returns_unchanged_copy():
    df = pd.DataFrame({"volume": [1.0, 2.0, 3.0]})
    out = add_trend_ratio_features(df)

    pd.testing.assert_frame_equal(out, df)
    assert out is not df
    assert "ret_ma20" not in df.columns  # entrada intacta


def test_single_row_warmup_nan_safe():
    out = add_trend_ratio_features(pd.DataFrame({"close": [100.0]}))

    for col in FEATURE_COLUMNS:
        assert col in out.columns
        assert pd.isna(out[col].iloc[0]), col


def test_no_inf_in_output():
    rng = np.random.default_rng(1)
    close = 100.0 + np.cumsum(rng.normal(0.0, 2.0, size=400))
    out = add_trend_ratio_features(pd.DataFrame({"close": close}))

    for col in FEATURE_COLUMNS:
        values = out[col].dropna()
        assert np.isfinite(values).all(), col
