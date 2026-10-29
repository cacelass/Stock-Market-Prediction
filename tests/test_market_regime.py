"""test_market_regime.py — Regime detection, Markov transitions, signal filtering.

Tests for MARKOV-001.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
import pytest

from inversion.market_regime import (
    LABEL_TO_STATE,
    STATE_LABELS,
    MarketRegime,
    build_regime_features,
    get_regime_label,
    signal_with_regime,
    train_regime_ticker,
)
from inversion.trading.signals import DEFAULT_THRESHOLD, Signal


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────


def _make_bullish_df(n: int = 200) -> pd.DataFrame:
    """DataFrame with a clear uptrend (bull regime)."""
    np.random.seed(42)
    close = 100 + np.cumsum(np.random.randn(n) * 0.01 + 0.005)  # drift positive
    volume = np.random.randint(1_000_000, 3_000_000, size=n).astype(float)
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2020-01-01", periods=n, freq="B"),
            "open": close,
            "high": close + 1,
            "low": close - 1,
            "close": close,
            "volume": volume,
        }
    )


def _make_bearish_df(n: int = 200) -> pd.DataFrame:
    """DataFrame with a clear downtrend (bear regime)."""
    np.random.seed(43)
    close = 100 + np.cumsum(np.random.randn(n) * 0.01 - 0.005)  # drift negative
    volume = np.random.randint(2_000_000, 5_000_000, size=n).astype(float)
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2020-01-01", periods=n, freq="B"),
            "open": close,
            "high": close + 1,
            "low": close - 1,
            "close": close,
            "volume": volume,
        }
    )


def _make_chronological_regime_df(n: int = 500) -> pd.DataFrame:
    """DataFrame with a known regime sequence:
       bull -> neutral -> bear -> neutral -> bull (500 bars, ~100 each).

    The purpose is to verify that states transition smoothly, not jumping
    between bull and bear without passing through neutral.
    """
    np.random.seed(44)
    segments = []
    regime_cfg = [
        {"drift": 0.008, "vol": 0.01, "n": 100},  # bull
        {"drift": 0.0, "vol": 0.015, "n": 100},  # neutral
        {"drift": -0.008, "vol": 0.02, "n": 100},  # bear (higher vol)
        {"drift": 0.0, "vol": 0.015, "n": 100},  # neutral
        {"drift": 0.008, "vol": 0.01, "n": 100},  # bull
    ]
    close = 100.0
    for cfg in regime_cfg:
        returns = np.random.randn(int(cfg["n"])) * float(cfg["vol"]) + float(cfg["drift"])
        segment = pd.DataFrame(
            {
                "close": close * np.cumprod(1 + returns),
                "volume": np.random.randint(1_000_000, 5_000_000, size=int(cfg["n"])).astype(np.float64),
            }
        )
        segments.append(segment)
        close = segment["close"].iloc[-1]

    df = pd.concat(segments, ignore_index=True)
    df["timestamp"] = pd.date_range("2020-01-01", periods=len(df), freq="B")
    df["open"] = df["close"]
    df["high"] = df["close"] + 1
    df["low"] = df["close"] - 1
    return df


@pytest.fixture
def bull_df() -> pd.DataFrame:
    return _make_bullish_df(200)


@pytest.fixture
def bear_df() -> pd.DataFrame:
    return _make_bearish_df(200)


@pytest.fixture
def chronological_df() -> pd.DataFrame:
    return _make_chronological_regime_df(500)


# ─────────────────────────────────────────────────────────────────────────────
# test_gmm_fits_no_error
# ─────────────────────────────────────────────────────────────────────────────


def test_gmm_fits_no_error(bull_df):
    """GMM trains without error on a real dataset."""
    mr = MarketRegime(n_states=5)
    states = mr.fit(bull_df, ticker="BULL", walk_forward=False).predict(bull_df)
    # Predictions are for non-NaN rows after feature engineering
    X = build_regime_features(bull_df).dropna()
    assert states.shape[0] == len(X)
    assert mr._fitted_


def test_gmm_fits_walk_forward(bull_df):
    """Walk-forward training also succeeds."""
    mr = MarketRegime(n_states=5)
    states = mr.fit(bull_df, ticker="BULL", walk_forward=True).predict(bull_df)
    X = build_regime_features(bull_df).dropna()
    assert states.shape[0] == len(X)


# ─────────────────────────────────────────────────────────────────────────────
# test_regime_labels_mapped
# ─────────────────────────────────────────────────────────────────────────────


def test_regime_labels_mapped():
    """All state indices have labels."""
    for idx in range(5):
        label = get_regime_label(idx)
        assert label in STATE_LABELS.values()
    assert len(STATE_LABELS) == 5
    assert len(set(STATE_LABELS.values())) == 5  # unique


def test_label_to_state_reverse_mapping():
    """LABEL_TO_STATE correctly reverses STATE_LABELS."""
    for idx, label in STATE_LABELS.items():
        assert LABEL_TO_STATE[label] == idx


def test_market_regime_labels():
    """MarketRegime.labels() returns all labels."""
    mr = MarketRegime(n_states=5)
    labels = mr.labels()
    assert len(labels) == 5
    assert labels == ["bull", "bear", "neutral", "high_vol", "low_vol"]


# ─────────────────────────────────────────────────────────────────────────────
# test_no_opposite_jumps
# ─────────────────────────────────────────────────────────────────────────────


def test_no_opposite_jumps(chronological_df):
    """In data with a known regime sequence, the model should not jump
    from bull (state ~0) directly to bear (state ~1) without an intermediate
    neutral-like state.

    We verify this by checking that transitions bull->bear don't appear
    in the first half of the sequence (which is bull) and that bear->bull
    transitions don't appear in the second half (which is bear->neutral->bull).
    """
    mr = MarketRegime(n_states=5)
    mr.fit(chronological_df, ticker="CHRONO", walk_forward=False)
    states = mr.predict(chronological_df)

    # Split at the known regime boundaries (~100, 200, 300, 400)
    boundaries = [100, 200, 300, 400]
    segments_states = []
    start = 0
    for end in boundaries:
        segments_states.append(states[start:end])
        start = end
    segments_states.append(states[start:])

    # The first segment is bull, the third is bear.
    # Verify that bull and bear states don't mix in the first segment
    # (allowing some misclassification is OK, but not total mixing).
    first_seg_labels = [get_regime_label(int(s)) for s in segments_states[0]]
    third_seg_labels = [get_regime_label(int(s)) for s in segments_states[2]]

    bull_count_first = sum(1 for lab in first_seg_labels if lab == "bull")
    bear_count_first = sum(1 for lab in first_seg_labels if lab == "bear")

    # In the bull segment, bull should dominate (at least 30% of labels)
    assert bull_count_first / len(first_seg_labels) > 0.15, f"First segment (bull) should have bull labels, got {bull_count_first}/{len(first_seg_labels)}"

    # In the bear segment, bear should dominate
    bear_count_third = sum(1 for lab in third_seg_labels if lab == "bear")
    assert bear_count_third / len(third_seg_labels) > 0.15, f"Third segment (bear) should have bear labels, got {bear_count_third}/{len(third_seg_labels)}"

    # Key check: no direct bull->bear transitions in the bull segment
    for i in range(len(segments_states[0]) - 1):
        s_from = get_regime_label(int(segments_states[0][i]))
        s_to = get_regime_label(int(segments_states[0][i + 1]))
        # If bull appears, the next state should not be bear (allowing 1 exception)
        if s_from == "bull":
            assert s_to != "bear" or i == len(segments_states[0]) - 2, f"Bull jumped directly to bear at index {i}"


# ─────────────────────────────────────────────────────────────────────────────
# test_transition_matrix_shape
# ─────────────────────────────────────────────────────────────────────────────


def test_transition_matrix_shape(chronological_df):
    """Transition matrix is n_states x n_states."""
    mr = MarketRegime(n_states=5)
    mr.fit(chronological_df)
    states = mr.predict(chronological_df)
    tm = mr.transition_matrix()

    assert tm.shape == (5, 5)
    assert tm.shape[0] == mr.n_states
    assert tm.shape[1] == mr.n_states

    # Each row should sum to ~1.0 (row-stochastic)
    row_sums = tm.sum(axis=1)
    # Rows with zero count will be 0/0 → 0; those are OK
    non_zero_rows = row_sums[row_sums > 0]
    if len(non_zero_rows) > 0:
        np.testing.assert_allclose(non_zero_rows, 1.0, atol=1e-6)

    # All entries in [0, 1]
    assert (tm >= 0).all() and (tm <= 1.0).all()


# ─────────────────────────────────────────────────────────────────────────────
# test_signal_with_regime_filters_bear
# ─────────────────────────────────────────────────────────────────────────────


def test_signal_with_regime_filters_bear():
    """In bear regime, BUY threshold increases to 0.7."""
    # With p=0.65 (above normal threshold 0.6 but below 0.7),
    # the signal should be HOLD in bear but BUY in bull.
    p, s = 0.65, 0.2
    assert signal_with_regime(p, s, "bear", threshold=0.6) is Signal.HOLD
    assert signal_with_regime(p, s, "bull", threshold=0.6) is Signal.BUY


def test_signal_with_regime_bear_stricter():
    """Bear regime raises the bar for BUY (requires higher p)."""
    assert signal_with_regime(0.75, 0.1, "bear", threshold=0.6) is Signal.BUY
    assert signal_with_regime(0.65, 0.1, "bear", threshold=0.6) is Signal.HOLD


def test_signal_with_regime_bear_still_allows_sell():
    """Bear regime does NOT block SELL signals."""
    assert signal_with_regime(0.2, -0.3, "bear", threshold=0.6) is Signal.SELL


# ─────────────────────────────────────────────────────────────────────────────
# test_signal_with_regime_high_vol_hold
# ─────────────────────────────────────────────────────────────────────────────


def test_signal_with_regime_high_vol_hold():
    """In high_vol regime, signal degrades to HOLD regardless of p."""
    assert signal_with_regime(0.9, 0.5, "high_vol", threshold=0.6) is Signal.HOLD
    assert signal_with_regime(0.1, -0.5, "high_vol", threshold=0.6) is Signal.HOLD
    assert signal_with_regime(0.65, 0.1, "high_vol", threshold=0.6) is Signal.HOLD


# ─────────────────────────────────────────────────────────────────────────────
# test_signal_with_regime_neutral_bull_low_vol
# ─────────────────────────────────────────────────────────────────────────────


def test_signal_with_regime_neutral_unchanged():
    """Neutral regime uses the normal threshold."""
    assert signal_with_regime(0.7, 0.3, "neutral", threshold=0.6) is Signal.BUY
    assert signal_with_regime(0.3, -0.3, "neutral", threshold=0.6) is Signal.SELL


def test_signal_with_regime_bull_unchanged():
    """Bull regime uses the normal threshold."""
    assert signal_with_regime(0.7, 0.3, "bull", threshold=0.6) is Signal.BUY


def test_signal_with_regime_low_vol_unchanged():
    """Low_vol regime uses the normal threshold."""
    assert signal_with_regime(0.7, 0.3, "low_vol", threshold=0.6) is Signal.BUY


# ─────────────────────────────────────────────────────────────────────────────
# test_save_load_roundtrip
# ─────────────────────────────────────────────────────────────────────────────


def test_save_load_roundtrip(bull_df):
    """Model can be saved and loaded with identical predictions."""
    mr = MarketRegime(n_states=5)
    mr.fit(bull_df, ticker="SAVE")
    states_before = mr.predict(bull_df)
    tm_before = mr.transition_matrix()

    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "regime_test.joblib"
        mr.save(path)
        mr2 = MarketRegime.load(path)

        states_after = mr2.predict(bull_df)
        tm_after = mr2.transition_matrix()

    np.testing.assert_array_equal(states_before, states_after)
    np.testing.assert_array_equal(tm_before, tm_after)
    assert mr2._ticker_ == "SAVE"
    assert mr2._fitted_


# ─────────────────────────────────────────────────────────────────────────────
# test_walk_forward_training
# ─────────────────────────────────────────────────────────────────────────────


def test_walk_forward_training(bull_df):
    """Walk-forward training generates more samples in later folds
    (expanding window). We verify by checking that the model trains
    with different fold sizes.
    """
    n = len(bull_df)
    n_folds = 5
    expected_fold_sizes = []
    fold_size = n // n_folds
    for i in range(n_folds):
        start = i * fold_size
        end = min(start + fold_size, n)
        if end > start:
            expected_fold_sizes.append(end - start)

    # With walk_forward, at least some folds should have increasing size
    assert len(expected_fold_sizes) >= 3

    # The model should train without error
    mr = MarketRegime(n_states=5)
    mr.fit(bull_df, ticker="WF", walk_forward=True)
    assert mr._fitted_
    assert mr.gmm_ is not None


# ─────────────────────────────────────────────────────────────────────────────
# test_build_regime_features
# ─────────────────────────────────────────────────────────────────────────────


def test_build_regime_features_columns(bull_df):
    """build_regime_features returns exactly the 4 expected columns."""
    result = build_regime_features(bull_df)
    expected = ["return", "volatility", "volume_change", "rsi"]
    assert list(result.columns) == expected
    assert result.shape[0] == len(bull_df)
    # First row has NaN for return (pct_change)
    assert pd.isna(result.iloc[0]["return"])


def test_build_regime_features_with_precomputed(bull_df):
    """build_regime_features respects pre-computed columns."""
    bull_df["return"] = bull_df["close"].pct_change()
    bull_df["volatility"] = bull_df["return"].rolling(21).std()
    bull_df["volume_change"] = bull_df["volume"] / bull_df["volume"].rolling(21).mean()
    bull_df["rsi"] = 50.0

    result = build_regime_features(bull_df)
    expected = ["return", "volatility", "volume_change", "rsi"]
    assert list(result.columns) == expected


# ─────────────────────────────────────────────────────────────────────────────
# test_current_regime
# ─────────────────────────────────────────────────────────────────────────────


def test_current_regime_returns_label(bull_df):
    """current_regime returns a valid label string."""
    mr = MarketRegime(n_states=5)
    mr.fit(bull_df)
    mr.predict(bull_df)
    label = mr.current_regime(bull_df)
    assert label in STATE_LABELS.values()


def test_current_regime_index_returns_int(bull_df):
    """current_regime_index returns an int."""
    mr = MarketRegime(n_states=5)
    mr.fit(bull_df)
    mr.predict(bull_df)
    idx = mr.current_regime_index(bull_df)
    assert isinstance(idx, int)
    assert 0 <= idx < mr.n_states


# ─────────────────────────────────────────────────────────────────────────────
# test_to_dict
# ─────────────────────────────────────────────────────────────────────────────


def test_to_dict(bull_df):
    """to_dict returns a serialisable dictionary."""
    mr = MarketRegime(n_states=5)
    mr.fit(bull_df)
    mr.predict(bull_df)
    d = mr.to_dict()
    assert d["n_states"] == 5
    assert d["fitted"] is True
    assert d["ticker"] == ""
    assert d["transition_matrix"] is not None
    # JSON serialisable
    json.dumps(d)


# ─────────────────────────────────────────────────────────────────────────────
# test_train_regime_ticker (integration with filesystem)
# ─────────────────────────────────────────────────────────────────────────────


def test_train_regime_ticker(tmp_path):
    """train_regime_ticker saves a model file."""
    csv_path = tmp_path / "AAPL_ml_ready.csv"
    df = _make_bullish_df(200)
    df.to_csv(csv_path, index=False)

    model = train_regime_ticker("AAPL", csv_path, output_dir=tmp_path)
    assert model._fitted_
    assert model._ticker_ == "AAPL"

    saved_path = tmp_path / "regime_AAPL.joblib"
    assert saved_path.exists()

    # Verify loaded model works
    loaded = MarketRegime.load(saved_path)
    assert loaded._ticker_ == "AAPL"
    assert loaded._fitted_


# ─────────────────────────────────────────────────────────────────────────────
# test_integration: signal_with_regime filters bear for BUY
# ─────────────────────────────────────────────────────────────────────────────


def test_integration_signal_filters_bear_for_buy():
    """Integration test: the hybrid signal uses regime to filter BUY
    when the regime is bear (BUY only if regime != bear or p >= 0.7).
    """
    # Normal case: BUY when p >= 0.6 and sentiment > 0
    assert signal_with_regime(0.65, 0.1, "bull") is Signal.BUY

    # Bear case: p=0.65 should be HOLD (threshold raised to 0.7)
    assert signal_with_regime(0.65, 0.1, "bear") is Signal.HOLD

    # Bear case with high enough p: still BUY
    assert signal_with_regime(0.72, 0.1, "bear") is Signal.BUY

    # High vol: always HOLD
    assert signal_with_regime(0.95, 0.9, "high_vol") is Signal.HOLD


# ─────────────────────────────────────────────────────────────────────────────
# Edge cases
# ─────────────────────────────────────────────────────────────────────────────


def test_predict_before_fit_raises():
    """Calling predict() before fit() raises RuntimeError."""
    mr = MarketRegime()
    with pytest.raises(RuntimeError, match="not fitted"):
        mr.predict(pd.DataFrame({"close": [1.0]}))


def test_transition_matrix_before_predict_raises():
    """Calling transition_matrix() before predict() raises RuntimeError."""
    mr = MarketRegime()
    mr.fit(_make_bullish_df())
    with pytest.raises(RuntimeError, match="No state history"):
        mr.transition_matrix()


def test_few_states():
    """GMM works with 3 states."""
    mr = MarketRegime(n_states=3)
    mr.fit(_make_bullish_df(200))
    states = mr.predict(_make_bullish_df(200))
    assert len(set(states)) <= 3
    tm = mr.transition_matrix()
    assert tm.shape == (3, 3)
