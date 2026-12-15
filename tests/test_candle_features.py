"""Tests for add_candle_features (OHLC candle-shape + gap features)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from inversion.features.candle_features import add_candle_features

NEW_COLS = [
    "body_ratio",
    "upper_shadow_ratio",
    "lower_shadow_ratio",
    "close_location_value",
    "gap_open",
    "gap_filled",
    "range_expansion_5d",
    "range_expansion_20d",
    "direction_streak",
]


def _ohlc(rows):
    """rows: iterable of (open, high, low, close) tuples."""
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], dtype=float)


def test_doji_bull_and_hammer_exact_ratios():
    df = _ohlc([
        (100.0, 110.0, 90.0, 100.0),   # doji: close == open, mid-range
        (100.0, 112.0, 100.0, 110.0),  # strong bull: big body, no lower shadow
        (100.0, 102.0, 90.0, 101.0),   # hammer-like: long lower shadow, small body up top
    ])
    out = add_candle_features(df, windows=(5, 20))

    doji, bull, hammer = out.iloc[0], out.iloc[1], out.iloc[2]

    # doji: body 0, shadows split the range evenly, close at mid-range
    assert doji["body_ratio"] == pytest.approx(0.0)
    assert doji["upper_shadow_ratio"] == pytest.approx(10.0 / 20.0)
    assert doji["lower_shadow_ratio"] == pytest.approx(10.0 / 20.0)
    assert doji["close_location_value"] == pytest.approx(0.5)

    # strong bull: |110-100|/12 body, 2/12 upper shadow, close near the high
    assert bull["body_ratio"] == pytest.approx(10.0 / 12.0)
    assert bull["upper_shadow_ratio"] == pytest.approx(2.0 / 12.0)
    assert bull["lower_shadow_ratio"] == pytest.approx(0.0)
    assert bull["close_location_value"] == pytest.approx(10.0 / 12.0)

    # hammer-like: 1/12 body, 1/12 upper shadow, 10/12 lower shadow
    assert hammer["body_ratio"] == pytest.approx(1.0 / 12.0)
    assert hammer["upper_shadow_ratio"] == pytest.approx(1.0 / 12.0)
    assert hammer["lower_shadow_ratio"] == pytest.approx(10.0 / 12.0)
    assert hammer["close_location_value"] == pytest.approx(11.0 / 12.0)

    # body + shadows partition the range on every sane bar
    for col_idx in range(3):
        row = out.iloc[col_idx]
        total = row["body_ratio"] + row["upper_shadow_ratio"] + row["lower_shadow_ratio"]
        assert total == pytest.approx(1.0)
        assert 0.0 <= row["close_location_value"] <= 1.0


def test_zero_range_bar_guard_is_nan_not_inf():
    df = _ohlc([
        (100.0, 110.0, 90.0, 105.0),
        (50.0, 50.0, 50.0, 50.0),  # zero-range bar: high == low
    ])
    out = add_candle_features(df, windows=(5,))
    flat = out.iloc[1]
    for col in ("body_ratio", "upper_shadow_ratio", "lower_shadow_ratio", "close_location_value"):
        assert pd.isna(flat[col])
    new_cols = [c for c in out.columns if c not in df.columns]
    assert not np.isinf(out[new_cols].to_numpy(dtype=float)).any()


def test_gap_open_and_gap_filled_on_known_prev_close():
    df = _ohlc([
        (100.0, 101.0, 99.0, 100.0),
        (102.0, 103.0, 101.0, 102.5),  # opens +2% vs prev close; prev close below the bar's low
        (103.0, 104.0, 99.0, 103.0),   # prev close (102.5) inside this bar's range
    ])
    out = add_candle_features(df, windows=(5,))

    assert pd.isna(out["gap_open"].iloc[0])  # no prev close on the first bar
    assert pd.isna(out["gap_filled"].iloc[0])
    assert out["gap_open"].iloc[1] == pytest.approx(102.0 / 100.0 - 1.0)
    assert out["gap_filled"].iloc[1] == pytest.approx(0.0)
    assert out["gap_open"].iloc[2] == pytest.approx(103.0 / 102.5 - 1.0)
    assert out["gap_filled"].iloc[2] == pytest.approx(1.0)


def test_range_expansion_trailing_mean_includes_current_bar():
    # ranges: five bars of 10, then one bar of 20
    rows = [(100.0, 105.0, 95.0, 100.0)] * 5 + [(100.0, 110.0, 90.0, 100.0)]
    out = add_candle_features(_ohlc(rows), windows=(5,))

    assert out["range_expansion_5d"].iloc[:4].isna().all()  # warmup: full window required
    assert out["range_expansion_5d"].iloc[4] == pytest.approx(10.0 / 10.0)
    # last bar: trailing-5 mean range is (10*4 + 20)/5 = 12 -> 20/12
    assert out["range_expansion_5d"].iloc[5] == pytest.approx(20.0 / 12.0)


def test_direction_streak_signed_runs_flat_reset_and_cap():
    closes = [100.0, 101.0, 102.0, 103.0, 102.0, 101.0, 101.0, 102.0]
    df = _ohlc([(c, c + 1.0, c - 1.0, c) for c in closes])
    out = add_candle_features(df, windows=(5,))
    expected = [np.nan, 1.0, 2.0, 3.0, -1.0, -2.0, 0.0, 1.0]
    for got, want in zip(out["direction_streak"], expected):  # elementwise: NaN != NaN
        if np.isnan(want):
            assert pd.isna(got)
        else:
            assert got == pytest.approx(want)

    # cap: 12 strictly rising closes saturate at +10 (documented cap)
    closes = [100.0 + i for i in range(12)]
    df = _ohlc([(c, c + 1.0, c - 1.0, c) for c in closes])
    out = add_candle_features(df, windows=(5,))
    assert out["direction_streak"].iloc[-1] == pytest.approx(10.0)
    assert out["direction_streak"].iloc[-2] == pytest.approx(10.0)


def test_columns_present_and_input_not_mutated():
    df = _ohlc([(100.0, 105.0, 95.0, 102.0)] * 25)
    out = add_candle_features(df)  # default windows=(5, 20)

    for col in NEW_COLS:
        assert col in out.columns
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert out is not df


def test_no_lookahead_future_tampering_does_not_change_past():
    # deterministic, valid OHLC bars with varied shapes
    rows = []
    price = 100.0
    for i in range(40):
        o = price
        c = price + (1.0 if i % 3 else -0.5)
        h = max(o, c) + 1.0 + (i % 4)
        low = min(o, c) - 1.0 - (i % 5)
        rows.append((o, h, low, c))
        price = c
    df = _ohlc(rows)
    cutoff = 25

    base = add_candle_features(df)
    tampered = df.copy()
    tampered.iloc[cutoff + 1:] = tampered.iloc[cutoff + 1:] * 3.0 + 50.0
    after = add_candle_features(tampered)

    pd.testing.assert_frame_equal(
        base[NEW_COLS].iloc[: cutoff + 1],
        after[NEW_COLS].iloc[: cutoff + 1],
    )
    # sanity: the perturbation really does change later features
    changed = (base[NEW_COLS].iloc[cutoff + 1:] != after[NEW_COLS].iloc[cutoff + 1:]).any().any()
    assert changed


@pytest.mark.parametrize("missing", ["open", "high", "low", "close"])
def test_missing_column_returns_unchanged_copy(missing):
    df = _ohlc([(100.0, 110.0, 90.0, 105.0)] * 3).drop(columns=[missing])
    out = add_candle_features(df, windows=(5, 20))
    pd.testing.assert_frame_equal(out, df)
    assert out is not df
    out.iloc[0, 0] = 42.0  # mutating the result must not leak into the caller's frame
    assert df.iloc[0, 0] == pytest.approx(100.0 if missing != "open" else 110.0)


def test_non_numeric_and_inf_inputs_degrade_to_nan():
    df = pd.DataFrame({
        "open": [100.0, 100.0, 100.0],
        "high": [110.0, 110.0, np.inf],
        "low": [90.0, 90.0, 90.0],
        "close": ["105", "bad", 105.0],  # numeric-like strings coerce; "bad" -> NaN
    })
    out = add_candle_features(df, windows=(5,))
    assert out["body_ratio"].iloc[0] == pytest.approx(5.0 / 20.0)
    assert pd.isna(out["body_ratio"].iloc[1])
    assert pd.isna(out["body_ratio"].iloc[2])  # inf high -> NaN input, never inf out
    new_cols = [c for c in out.columns if c not in df.columns]
    assert not np.isinf(out[new_cols].to_numpy(dtype=float)).any()
