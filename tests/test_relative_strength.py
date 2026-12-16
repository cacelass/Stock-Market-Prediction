"""Tests for add_relative_strength_features (cross-sectional relative strength).

Deterministic panels only: hand-computed cross-sections, documented guards,
a no-lookahead tamper check and self-exclusion of the ticker in the
equal-weight beta benchmark.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from inversion.features.relative_strength import add_relative_strength_features

FEATURE_COLS = (
    "xs_rank", "xs_spread", "xs_rel", "beta_ew", "corr_ew",
)


def _long(
    values: dict[str, list[float]],
    dates: list[str] | None = None,
    col: str = "close",
) -> pd.DataFrame:
    n = len(next(iter(values.values())))
    dates = dates or [f"2020-01-{i + 1:02d}" for i in range(n)]
    rows = [
        {"timestamp": date, "ticker": ticker, col: value}
        for ticker, series in values.items()
        for date, value in zip(dates, series)
    ]
    return pd.DataFrame(rows)


def _feature_cols(df: pd.DataFrame, panel: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in panel.columns]


# ── Hand-computed cross-section ──────────────────────────────────────────────

def test_hand_computed_rank_spread_and_zscore():
    # 2-day returns at the last date: A=+0.3, B=0.0, C=-0.3
    # -> mean 0, sample std 0.3, ranks C<B<A -> percentiles 0, 0.5, 1.
    panel = _long({
        "A": [100.0, 100.0, 130.0],
        "B": [100.0, 100.0, 100.0],
        "C": [100.0, 100.0, 70.0],
    })
    out = add_relative_strength_features(panel, windows=(2,))
    row = out[out["timestamp"] == "2020-01-03"].set_index("ticker")

    assert row.loc["A", "xs_rank_2"] == pytest.approx(1.0)
    assert row.loc["B", "xs_rank_2"] == pytest.approx(0.5)
    assert row.loc["C", "xs_rank_2"] == pytest.approx(0.0)

    assert row.loc["A", "xs_spread_2"] == pytest.approx(0.3)
    assert row.loc["B", "xs_spread_2"] == pytest.approx(0.0)
    assert row.loc["C", "xs_spread_2"] == pytest.approx(-0.3)

    assert row.loc["A", "xs_rel_2"] == pytest.approx(1.0)
    assert row.loc["B", "xs_rel_2"] == pytest.approx(0.0)
    assert row.loc["C", "xs_rel_2"] == pytest.approx(-1.0)

    # Warmup: no 2-day return before the third date.
    warmup = out[out["timestamp"] == "2020-01-02"]
    assert warmup["xs_rank_2"].isna().all()
    assert warmup["xs_spread_2"].isna().all()
    assert warmup["xs_rel_2"].isna().all()


# ── Documented guards ───────────────────────────────────────────────────────

def test_constant_panel_guards():
    panel = _long({t: [100.0] * 10 for t in ("A", "B", "C")})
    out = add_relative_strength_features(panel, windows=(3,))

    # Fully tied cross-section: average rank -> 0.5 percentile.
    assert out["xs_rank_3"].dropna().eq(0.5).all()
    assert out["xs_spread_3"].dropna().eq(0.0).all()
    # Zero cross-sectional std -> neutral 0.0 z-score (documented).
    assert out["xs_rel_3"].dropna().eq(0.0).all()
    # Zero benchmark variance -> beta/corr undefined -> NaN, never inf.
    assert out["beta_ew_3"].isna().all()
    assert out["corr_ew_3"].isna().all()


def test_single_ticker_day_has_nan_cross_section():
    dates = [f"2020-01-{i + 1:02d}" for i in range(6)]
    rows = []
    for i, date in enumerate(dates):
        rows.append({"timestamp": date, "ticker": "A", "close": 100.0 + i})
        if i < 5:  # only A trades on the last date
            rows.append({"timestamp": date, "ticker": "B", "close": 100.0 + 2 * i})
            rows.append({"timestamp": date, "ticker": "C", "close": 100.0 - i})
    out = add_relative_strength_features(pd.DataFrame(rows), windows=(2,))

    last = out[out["timestamp"] == dates[-1]]
    assert len(last) == 1 and last["ticker"].iloc[0] == "A"
    assert last[["xs_rank_2", "xs_spread_2", "xs_rel_2"]].isna().all().all()


# ── No lookahead ────────────────────────────────────────────────────────────

def test_no_lookahead_future_tampering_does_not_change_past():
    n = 40
    dates = [f"2021-01-{i + 1:02d}" for i in range(n)]
    closes = {
        ticker: [100.0 + 10 * np.sin((i + 3 * k) / 4.0) + 0.5 * i for i in range(n)]
        for k, ticker in enumerate(("A", "B", "C"))
    }
    panel = _long(closes, dates)
    base = add_relative_strength_features(panel, windows=(5,))

    tampered = panel.copy()
    first_future = dates[-6]
    tampered.loc[tampered["timestamp"] >= first_future, "close"] = 9999.0
    out = add_relative_strength_features(tampered, windows=(5,))

    cols = _feature_cols(base, panel)
    past = base["timestamp"] < first_future
    pd.testing.assert_frame_equal(
        base.loc[past, cols].reset_index(drop=True),
        out.loc[past, cols].reset_index(drop=True),
    )
    # Sanity: the tampering really did change the tail.
    assert not np.allclose(
        base.loc[~past, "xs_rank_5"].to_numpy(dtype=float),
        out.loc[~past, "xs_rank_5"].to_numpy(dtype=float),
        equal_nan=True,
    )


# ── Missing columns ────────────────────────────────────────────────────────

def test_missing_columns_return_unchanged_copy():
    no_date = pd.DataFrame({"ticker": ["A", "A"], "close": [1.0, 2.0]})
    out = add_relative_strength_features(no_date)
    pd.testing.assert_frame_equal(out, no_date)
    assert out is not no_date
    out.loc[0, "close"] = 42.0
    assert no_date.loc[0, "close"] == 1.0

    no_price = pd.DataFrame({"timestamp": ["2020-01-01"], "ticker": ["A"]})
    pd.testing.assert_frame_equal(
        add_relative_strength_features(no_price), no_price
    )

    # A single wide column is not a cross-section -> unchanged.
    single_wide = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    pd.testing.assert_frame_equal(
        add_relative_strength_features(single_wide), single_wide
    )


# ── Self-exclusion in the equal-weight benchmark ───────────────────────────

def test_beta_uses_equal_weight_of_others_only():
    rets = {
        "A": [0.01, -0.02, 0.03, 0.01, -0.01, 0.02],
        "B": [0.02, 0.01, -0.01, 0.02, 0.03, -0.01],
        "C": [-0.01, 0.03, 0.02, -0.02, 0.01, 0.04],
    }
    dates = [f"2020-02-{i + 1:02d}" for i in range(6)]
    out = add_relative_strength_features(_long(rets, dates, col="return"), windows=(3,))
    row = out[(out["timestamp"] == dates[-1]) & (out["ticker"] == "A")].iloc[0]

    a = np.asarray(rets["A"][-3:])
    b = np.asarray(rets["B"][-3:])
    c = np.asarray(rets["C"][-3:])
    y_others = (b + c) / 2.0  # equal weight of the OTHER tickers
    expected_beta = np.cov(a, y_others, ddof=1)[0, 1] / np.var(y_others, ddof=1)
    expected_corr = np.corrcoef(a, y_others)[0, 1]

    assert row["beta_ew_3"] == pytest.approx(expected_beta)
    assert row["corr_ew_3"] == pytest.approx(expected_corr)

    # Negative control: including self in the index gives a different beta.
    y_all = (a + b + c) / 3.0
    wrong_beta = np.cov(a, y_all, ddof=1)[0, 1] / np.var(y_all, ddof=1)
    assert not np.isclose(expected_beta, wrong_beta)


# ── Inf-free output on degenerate data ─────────────────────────────────────

def test_output_is_inf_free_with_degenerate_and_missing_data():
    dates = [f"2020-03-{i + 1:02d}" for i in range(30)]
    closes = {
        "A": [100.0] * 30,  # constant -> zero variance
        "B": [100.0 + i for i in range(30)],
        "C": [100.0 + 5 * np.sin(i / 2.0) for i in range(30)],
    }
    panel = _long(closes, dates)
    # Drop some ticker-dates: they must stay NaN on the union, never shift.
    panel = panel[
        ~((panel["ticker"] == "C") & (panel["timestamp"].isin(dates[10:13])))
    ]
    assert list(panel.columns) == ["timestamp", "ticker", "close"]

    out = add_relative_strength_features(panel, windows=(5, 20))
    cols = _feature_cols(out, panel)
    assert len(cols) == len(FEATURE_COLS) * 2
    arr = out[cols].to_numpy(dtype=float)
    assert not np.isinf(arr).any()
    assert np.isfinite(arr[~np.isnan(arr)]).all()
    # Missing ticker-dates keep NaN instead of borrowing a neighbour's value.
    missing = out[(out["ticker"] == "C") & (out["timestamp"].isin(dates[10:13]))]
    assert missing.empty


# ── Close and return inputs agree on a complete panel ──────────────────────

def test_close_and_return_inputs_agree_on_complete_panel():
    n = 12
    dates = [f"2020-05-{i + 1:02d}" for i in range(n)]
    closes = {
        ticker: [100.0 + 3 * np.sin((i + k) / 2.0) + i for i in range(n)]
        for k, ticker in enumerate(("A", "B", "C"))
    }
    close_panel = _long(closes, dates)
    ret_panel = close_panel.copy()
    ret_panel["return"] = ret_panel.groupby("ticker")["close"].pct_change()
    ret_panel = ret_panel.drop(columns="close").dropna(subset=["return"])

    a = add_relative_strength_features(close_panel, windows=(3,))
    b = add_relative_strength_features(ret_panel, windows=(3,))
    merged = a.merge(b, on=["timestamp", "ticker"], suffixes=("_close", "_ret"))
    assert len(merged) == len(ret_panel)
    for name in FEATURE_COLS:
        np.testing.assert_allclose(
            merged[f"{name}_3_close"].to_numpy(dtype=float),
            merged[f"{name}_3_ret"].to_numpy(dtype=float),
            rtol=1e-10,
            atol=1e-12,
            equal_nan=True,
        )


# ── Wide returns input ─────────────────────────────────────────────────────

def test_wide_returns_input_appends_prefixed_columns():
    dates = [f"2020-04-{i + 1:02d}" for i in range(5)]
    wide = pd.DataFrame({
        "timestamp": dates,
        "A": [np.nan, 0.02, -0.01, 0.03, 0.01],
        "B": [np.nan, -0.01, 0.02, 0.00, -0.02],
        "C": [np.nan, 0.01, 0.01, -0.03, 0.02],
    })
    out = add_relative_strength_features(wide, windows=(2,))
    for name in FEATURE_COLS:
        for ticker in ("A", "B", "C"):
            assert f"{name}_2__{ticker}" in out.columns

    # Last date, 2-day compounded returns: A=+0.0403, B=-0.02, C=-0.0106.
    assert out["xs_rank_2__A"].iloc[-1] == pytest.approx(1.0)
    assert out["xs_rank_2__B"].iloc[-1] == pytest.approx(0.0)
    assert out["xs_rank_2__C"].iloc[-1] == pytest.approx(0.5)

    # Row 2: A and B tie (0.99*1.02 in both orders) at average rank 1.5
    # -> percentile (1.5-1)/(3-1) = 0.25; C leads with rank 3 -> 1.0.
    assert out["xs_rank_2__A"].iloc[2] == pytest.approx(0.25)
    assert out["xs_rank_2__B"].iloc[2] == pytest.approx(0.25)
    assert out["xs_rank_2__C"].iloc[2] == pytest.approx(1.0)
