"""Tests for add_range_volatility_features (range-based OHLC volatility).

Expected values are recomputed here with plain ``math``/``statistics``
loops from the documented formulas, independently of the pandas
implementation under test.
"""
import math
import statistics

import numpy as np
import pandas as pd
import pytest

from inversion.features.range_volatility import add_range_volatility_features

# (open, high, low, close) bars with asymmetry so the estimators differ.
BARS = [
    (100.0, 102.0, 99.0, 101.0),
    (101.0, 103.0, 100.0, 102.0),
    (102.0, 104.0, 101.0, 100.0),
    (100.0, 101.0, 98.0, 99.0),
    (99.0, 102.0, 99.0, 101.0),
    (101.0, 103.0, 100.0, 103.0),
]

NEW_PREFIXES = (
    "parkinson_vol",
    "garman_klass_vol",
    "rogers_satchell_vol",
    "yang_zhang_vol",
    "semivar_down_up_ratio",
)


def _df(bars=BARS):
    return pd.DataFrame(bars, columns=["open", "high", "low", "close"])


def _expected(bars, end, w):
    """Hand-compute every estimator for the window bars[end-w+1..end]."""
    window = bars[end - w + 1 : end + 1]
    ln2 = math.log(2.0)

    parkinson = [math.log(h / lo) ** 2 / (4.0 * ln2) for _, h, lo, _ in window]
    gk = [
        0.5 * math.log(h / lo) ** 2 - (2.0 * ln2 - 1.0) * math.log(c / o) ** 2
        for o, h, lo, c in window
    ]
    rs = [
        math.log(h / c) * math.log(h / o) + math.log(lo / c) * math.log(lo / o)
        for o, h, lo, c in window
    ]

    overnight = [
        math.log(bars[i][0] / bars[i - 1][3])
        for i in range(end - w + 1, end + 1)
        if i > 0
    ]
    open_close = [math.log(c / o) for o, _, _, c in window]
    logret = [
        math.log(bars[i][3] / bars[i - 1][3])
        for i in range(end - w + 1, end + 1)
        if i > 0
    ]
    k = 0.34 / (1.34 + (w + 1) / (w - 1))
    yz_var = (
        statistics.variance(overnight)
        + k * statistics.variance(open_close)
        + (1.0 - k) * statistics.mean(rs)
    )

    down = statistics.mean([r * r if r < 0 else 0.0 for r in logret])
    up = statistics.mean([r * r if r > 0 else 0.0 for r in logret])

    def sqrt_clip(x):
        return math.sqrt(max(x, 0.0))

    return {
        "parkinson_vol": sqrt_clip(statistics.mean(parkinson)),
        "garman_klass_vol": sqrt_clip(statistics.mean(gk)),
        "rogers_satchell_vol": sqrt_clip(statistics.mean(rs)),
        "yang_zhang_vol": sqrt_clip(yz_var),
        "semivar_down_up_ratio": down / up if up > 0 else float("nan"),
    }


def test_hand_computed_values_match():
    out = add_range_volatility_features(_df(), windows=(5,))
    # Last window (bars 1..5): overnight/logret exist for every bar.
    expected = _expected(BARS, end=5, w=5)
    row = out.iloc[5]
    for prefix, value in expected.items():
        assert row[f"{prefix}_5d"] == pytest.approx(value, rel=1e-9)

    # Parkinson/GK/RS need no previous close: window bars 0..4 ends at row 4.
    expected4 = _expected(BARS, end=4, w=5)
    for prefix in ("parkinson_vol", "garman_klass_vol", "rogers_satchell_vol"):
        assert out[f"{prefix}_5d"].iloc[4] == pytest.approx(
            expected4[prefix], rel=1e-9
        )


def test_closed_form_symmetric_bars():
    # O=C=100, H/L symmetric +-0.02 in log space, repeating.
    h = 100.0 * math.exp(0.02)
    lo = 100.0 * math.exp(-0.02)
    bars = [(100.0, h, lo, 100.0)] * 10
    out = add_range_volatility_features(_df(bars), windows=(5,))
    row = out.iloc[-1]

    # ln(H/L) = 0.04 every bar; ln(C/O) = ln(O/prev C) = 0.
    assert row["parkinson_vol_5d"] == pytest.approx(
        0.04 / (2.0 * math.sqrt(math.log(2.0))), rel=1e-9
    )
    # GK and RS both reduce to 0.5 * 0.04^2 per bar here.
    assert row["garman_klass_vol_5d"] == pytest.approx(math.sqrt(0.0008), rel=1e-9)
    assert row["rogers_satchell_vol_5d"] == pytest.approx(math.sqrt(0.0008), rel=1e-9)
    # YZ: zero overnight/open-close variance, RS mean 0.0008 weighted by (1-k).
    k = 0.34 / (1.34 + 6.0 / 4.0)
    assert row["yang_zhang_vol_5d"] == pytest.approx(
        math.sqrt((1.0 - k) * 0.0008), rel=1e-9
    )
    # All close returns are 0: 0/0 semivariance ratio is NaN, not inf.
    assert pd.isna(row["semivar_down_up_ratio_5d"])


def test_constant_price_series_is_zero_or_nan_no_inf():
    bars = [(100.0, 100.0, 100.0, 100.0)] * 30
    out = add_range_volatility_features(_df(bars), windows=(5, 20))
    for w in (5, 20):
        for prefix in NEW_PREFIXES[:4]:
            assert out[f"{prefix}_{w}d"].iloc[-1] == 0.0
        assert pd.isna(out[f"semivar_down_up_ratio_{w}d"].iloc[-1])
    new_cols = [c for c in out.columns if c.startswith(NEW_PREFIXES)]
    assert not np.isinf(out[new_cols].to_numpy()).any()


def test_no_lookahead_future_changes_do_not_alter_past():
    df = _df(BARS * 4)  # 24 bars
    cutoff = 15
    perturbed = df.copy()
    perturbed.loc[perturbed.index > cutoff, "high"] *= 2.0
    perturbed.loc[perturbed.index > cutoff, "close"] *= 0.5

    base = add_range_volatility_features(df, windows=(5, 20))
    after = add_range_volatility_features(perturbed, windows=(5, 20))

    new_cols = [c for c in base.columns if c.startswith(NEW_PREFIXES)]
    pd.testing.assert_frame_equal(
        base[new_cols].iloc[: cutoff + 1],
        after[new_cols].iloc[: cutoff + 1],
    )
    changed = (base[new_cols].iloc[cutoff + 1 :] != after[new_cols].iloc[cutoff + 1 :]).any().any()
    assert changed


def test_missing_columns_returns_unchanged_copy():
    df = _df()
    for dropped in ("open", "high", "low", "close"):
        out = add_range_volatility_features(df.drop(columns=[dropped]), windows=(5,))
        pd.testing.assert_frame_equal(out, df.drop(columns=[dropped]))
    assert not any(c.startswith(NEW_PREFIXES) for c in out.columns)


def test_single_row_and_warmup_are_nan_safe():
    out = add_range_volatility_features(_df(BARS[:1]), windows=(5,))
    for prefix in NEW_PREFIXES:
        assert f"{prefix}_5d" in out.columns
        assert pd.isna(out[f"{prefix}_5d"].iloc[0])

    out = add_range_volatility_features(_df(), windows=(5,))
    # Parkinson/GK/RS defined from bar 4; YZ/semivar need w valid
    # overnight/return values, so first defined at bar 5.
    assert out["parkinson_vol_5d"].iloc[:4].isna().all()
    assert out["parkinson_vol_5d"].iloc[4] == pytest.approx(
        _expected(BARS, end=4, w=5)["parkinson_vol"], rel=1e-9
    )
    assert out["yang_zhang_vol_5d"].iloc[:5].isna().all()
    assert out["semivar_down_up_ratio_5d"].iloc[:5].isna().all()
    assert out["yang_zhang_vol_5d"].iloc[5] == pytest.approx(
        _expected(BARS, end=5, w=5)["yang_zhang_vol"], rel=1e-9
    )


def test_zero_prices_never_produce_inf():
    bars = list(BARS)
    bars[2] = (0.0, 0.0, 0.0, 0.0)
    out = add_range_volatility_features(_df(bars), windows=(2, 5))
    new_cols = [c for c in out.columns if c.startswith(NEW_PREFIXES)]
    assert not np.isinf(out[new_cols].to_numpy()).any()


def test_input_not_mutated_and_custom_price_col():
    bars = [(o, h, lo, c) for o, h, lo, c in BARS]
    df = pd.DataFrame(bars, columns=["open", "high", "low", "adj_close"])
    snapshot = df.copy()
    out = add_range_volatility_features(df, windows=(5,), price_col="adj_close")
    pd.testing.assert_frame_equal(df, snapshot)
    assert out["parkinson_vol_5d"].iloc[5] == pytest.approx(
        _expected(BARS, end=5, w=5)["parkinson_vol"], rel=1e-9
    )
