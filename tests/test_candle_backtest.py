"""Tests para inversion.backtest.candle_backtest (paper 1412.5558)."""

import pandas as pd
import pytest

from inversion.backtest.candle_backtest import (
    AmbiguityPolicy,
    Candle,
    candle_ambiguous,
    resolve_exit,
    simulate_trades,
)


def _candle(o, h, low, cl):
    return Candle(open=o, high=h, low=low, close=cl)


def test_long_sl_only():
    c = _candle(100, 101, 95, 98)  # SL=96
    assert resolve_exit(c, 1, sl=96, tp=110, policy="conservative") == 96


def test_long_tp_only():
    c = _candle(100, 112, 99, 111)
    assert resolve_exit(c, 1, sl=96, tp=110, policy="conservative") == 110


def test_long_ambiguous_conservative_sl():
    c = _candle(100, 112, 94, 100)  # toca SL 96 y TP 110
    assert candle_ambiguous(c, 1, 96, 110)
    assert resolve_exit(c, 1, sl=96, tp=110, policy="conservative") == 96


def test_long_ambiguous_optimistic_tp():
    c = _candle(100, 112, 94, 100)
    assert resolve_exit(c, 1, sl=96, tp=110, policy="optimistic") == 110


def test_long_ambiguous_midpoint():
    c = _candle(100, 112, 94, 100)
    assert resolve_exit(c, 1, sl=96, tp=110, policy="midpoint") == pytest.approx(103.0)


def test_no_hit_returns_none():
    c = _candle(100, 105, 97, 102)
    assert resolve_exit(c, 1, sl=96, tp=110, policy="conservative") is None


def test_gap_exit_long():
    c = _candle(90, 95, 88, 92)  # open ya por debajo del SL 96
    assert resolve_exit(c, 1, sl=96, tp=110, policy="conservative") == 90


def test_short_side():
    # corto: SL arriba (105), TP abajo (90)
    c = _candle(100, 106, 89, 95)  # ambiguo
    assert candle_ambiguous(c, -1, 105, 90)
    assert resolve_exit(c, -1, sl=105, tp=90, policy="conservative") == 105
    assert resolve_exit(c, -1, sl=105, tp=90, policy="optimistic") == 90


def test_simulate_trades_basic():
    df = pd.DataFrame(
        [
            {"open": 100, "high": 101, "low": 99, "close": 100},
            {"open": 100, "high": 112, "low": 94, "close": 100},
        ]
    )
    res = simulate_trades(df, [(0, 1, 96.0, 110.0)], policy="conservative")
    assert res[0]["exit_idx"] == 1
    assert res[0]["exit_price"] == 96
    assert res[0]["pnl"] is not None


def test_invalid_policy_raises():
    c = _candle(100, 112, 94, 100)
    with pytest.raises(ValueError):
        resolve_exit(c, 1, sl=96, tp=110, policy="nope")
