"""Tests for inversion.trading.topk_strategy (opt-in top-k allocator)."""

import numpy as np
import pandas as pd
import pytest

from inversion.trading.topk_strategy import TopKAllocator

TICKERS = ["A", "B", "C", "D", "E", "F", "G"]


def _frame(rows) -> pd.DataFrame:
    rows = np.asarray(rows, dtype=float)
    n_dates, n_cols = rows.shape
    dates = pd.date_range("2020-01-01", periods=n_dates, freq="B")
    return pd.DataFrame(rows, index=dates, columns=TICKERS[:n_cols])


def _cycle_proba(n_dates: int = 12, n_cols: int = 7) -> pd.DataFrame:
    """Deterministic probabilities whose ranking rotates every row."""
    return _frame([[(t + j) % n_cols for j in range(n_cols)] for t in range(n_dates)])


# ---------------------------------------------------------------------------
# weights()
# ---------------------------------------------------------------------------

def test_weights_sum_to_one_and_exactly_k_names():
    proba = _cycle_proba()
    W = TopKAllocator(k=2, rebalance="weekly").weights(proba)
    assert W.shape == proba.shape
    assert list(W.columns) == TICKERS
    np.testing.assert_allclose(W.sum(axis=1).to_numpy(), np.ones(len(W)))
    assert (W > 0).sum(axis=1).eq(2).all()
    values = W.to_numpy()
    assert np.all((values == 0.0) | np.isclose(values, 0.5))


def test_ranking_selection_hand_computed():
    proba = _frame([
        [0.10, 0.90, 0.80, 0.20, 0.30, 0.40, 0.50],
        [0.70, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60],
    ])
    W = TopKAllocator(k=2, rebalance="daily").weights(proba)
    np.testing.assert_allclose(W.iloc[0].to_numpy(), [0.0, 0.5, 0.5, 0.0, 0.0, 0.0, 0.0])
    np.testing.assert_allclose(W.iloc[1].to_numpy(), [0.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5])


def test_ties_keep_column_order():
    proba = _frame([[0.5, 0.5, 0.5]])
    W = TopKAllocator(k=2, rebalance="daily").weights(proba)
    np.testing.assert_allclose(W.iloc[0].to_numpy(), [0.5, 0.5, 0.0])


def test_weekly_rebalance_every_five_rows():
    proba = _cycle_proba(n_dates=12)
    W = TopKAllocator(k=2, rebalance="weekly").weights(proba)
    # las filas 0-4 comparten la selección del día 0; 5-9 la del día 5; 10-11 la del 10
    for t in (1, 2, 3, 4):
        np.testing.assert_array_equal(W.iloc[t].to_numpy(), W.iloc[0].to_numpy())
    for t in (6, 7, 8, 9):
        np.testing.assert_array_equal(W.iloc[t].to_numpy(), W.iloc[5].to_numpy())
    np.testing.assert_array_equal(W.iloc[11].to_numpy(), W.iloc[10].to_numpy())
    # hand-check: fila 0 = j/7 -> top-2 = G, F; fila 5 -> top-2 = B, A
    assert set(W.columns[W.iloc[0] > 0]) == {"F", "G"}
    assert set(W.columns[W.iloc[5] > 0]) == {"A", "B"}
    # con rebalanceo diario la selección sí cambia cada fila
    W_daily = TopKAllocator(k=2, rebalance="daily").weights(proba)
    assert set(W_daily.columns[W_daily.iloc[1] > 0]) != set(W_daily.columns[W_daily.iloc[0] > 0])


def test_no_lookahead_future_proba_does_not_change_past_weights():
    proba = _cycle_proba(n_dates=12)
    W = TopKAllocator(k=2, rebalance="weekly").weights(proba)
    tampered = proba.copy()
    tampered.iloc[6:] = tampered.iloc[6:].to_numpy()[:, ::-1] * 10.0
    W2 = TopKAllocator(k=2, rebalance="weekly").weights(tampered)
    pd.testing.assert_frame_equal(W.iloc[:6], W2.iloc[:6])


def test_min_hold_keeps_held_name_until_expired():
    proba = _frame([[0.9, 0.1], [0.1, 0.9], [0.1, 0.9], [0.1, 0.9]])
    plain = TopKAllocator(k=1, rebalance="daily").weights(proba)
    assert plain["A"].tolist() == [1.0, 0.0, 0.0, 0.0]
    held = TopKAllocator(k=1, rebalance="daily", min_hold_days=2).weights(proba)
    # A entra en t=0: en t=1 lleva 1 día (< 2) y no se puede soltar; en t=2 sí
    assert held["A"].tolist() == [1.0, 1.0, 0.0, 0.0]
    assert held["B"].tolist() == [0.0, 0.0, 1.0, 1.0]


def test_min_hold_always_holds_k_names():
    proba = _cycle_proba(n_dates=15)
    W = TopKAllocator(k=2, rebalance="daily", min_hold_days=5).weights(proba)
    assert (W > 0).sum(axis=1).eq(2).all()
    np.testing.assert_allclose(W.sum(axis=1).to_numpy(), np.ones(len(W)))


def test_cash_if_below_goes_to_cash_when_all_below_threshold():
    proba = _frame([[0.2, 0.1, 0.3], [0.9, 0.1, 0.2], [0.1, 0.1, 0.1]])
    W = TopKAllocator(k=2, rebalance="daily", cash_if_below=0.5).weights(proba)
    np.testing.assert_allclose(W.iloc[0].to_numpy(), [0.0, 0.0, 0.0])
    np.testing.assert_allclose(W.iloc[1].to_numpy(), [0.5, 0.0, 0.5])  # top-2 = A, C
    np.testing.assert_allclose(W.iloc[2].to_numpy(), [0.0, 0.0, 0.0])
    W_none = TopKAllocator(k=2, rebalance="daily").weights(proba)
    np.testing.assert_allclose(W_none.sum(axis=1).to_numpy(), np.ones(3))


# ---------------------------------------------------------------------------
# backtest()
# ---------------------------------------------------------------------------

def test_cost_accounting_hand_computed():
    # k=1 diario: A, B, B -> |dw| = 1 (entrar en A) + 2 (A->B) = 3 lados
    proba = _frame([[0.9, 0.1], [0.1, 0.9], [0.1, 0.9]])
    prices = pd.DataFrame(100.0, index=proba.index, columns=proba.columns)
    out = TopKAllocator(k=1, rebalance="daily").backtest(prices, proba)
    assert out["turnover"] == pytest.approx(3.0)
    assert out["cost"] == pytest.approx(3 * 0.0015)
    assert out["trades"] == 3
    expected_equity = (1 - 0.0015) * (1 - 0.003)
    assert out["net_return"] == pytest.approx(expected_equity - 1)
    assert len(out["equity_curve"]) == 2  # la última fecha no tiene retorno t -> t+1


def test_backtest_constant_prices_is_zero_minus_entry_cost():
    proba = _frame([[0.9, 0.1, 0.1], [0.9, 0.1, 0.1], [0.9, 0.1, 0.1]])
    prices = pd.DataFrame(100.0, index=proba.index, columns=proba.columns)
    out = TopKAllocator(k=2, rebalance="weekly").backtest(prices, proba)
    assert out["gross_return"] == pytest.approx(0.0)
    assert out["net_return"] == pytest.approx(-0.0015)  # sólo el coste de entrada (1.0 lado)
    assert out["max_drawdown"] == pytest.approx(-0.0015)
    np.testing.assert_allclose(out["equity_curve"].to_numpy(), [1 - 0.0015, 1 - 0.0015])


def test_backtest_applies_weights_to_next_period_return():
    proba = _frame([[0.9, 0.1], [0.1, 0.9], [0.1, 0.9]])
    prices = _frame([[100.0, 100.0], [200.0, 100.0], [200.0, 100.0]])
    out = TopKAllocator(k=1, rebalance="daily").backtest(prices, proba)
    # w_0 = A y A sube 100 % de 0 a 1; w_1 = B y B no se mueve de 1 a 2
    # periodo 0: bruto 1.0, coste de entrada 0.0015 (1 lado) -> equity 1.9985
    assert out["equity_curve"].iloc[0] == pytest.approx(1 + 1.0 - 0.0015)
    assert out["gross_return"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Entradas límite y validación
# ---------------------------------------------------------------------------

def test_empty_and_short_inputs_are_graceful():
    empty = pd.DataFrame(columns=TICKERS, dtype=float)
    W = TopKAllocator(k=2).weights(empty)
    assert W.empty and list(W.columns) == TICKERS
    out = TopKAllocator(k=2).backtest(empty, empty)
    assert out["equity_curve"].empty
    assert out["net_return"] == 0.0 and out["max_drawdown"] == 0.0

    single = _frame([[0.4, 0.6, 0.2]])
    W1 = TopKAllocator(k=2).weights(single)
    assert len(W1) == 1
    np.testing.assert_allclose(W1.iloc[0].to_numpy(), [0.5, 0.5, 0.0])  # top-2 = B, A
    out1 = TopKAllocator(k=2).backtest(single, single)
    assert out1["equity_curve"].empty and out1["net_return"] == 0.0

    one_ticker = _frame([[0.7], [0.3]])
    Wk = TopKAllocator(k=2, rebalance="daily").weights(one_ticker)
    np.testing.assert_allclose(Wk.to_numpy().ravel(), [1.0, 1.0])  # k se recorta a n


@pytest.mark.parametrize("kwargs", [
    {"k": 0},
    {"rebalance": "monthly"},
    {"min_hold_days": -1},
    {"weight_scheme": "probw"},
    {"cost_per_side": -0.001},
])
def test_invalid_parameters_raise(kwargs):
    with pytest.raises(ValueError):
        TopKAllocator(**kwargs)


def test_nan_probability_is_rejected():
    proba = _frame([[0.5, np.nan]])
    with pytest.raises(ValueError):
        TopKAllocator(k=1).weights(proba)


def test_prices_must_cover_proba_frame():
    proba = _frame([[0.5, 0.5], [0.4, 0.6]])
    with pytest.raises(ValueError):
        TopKAllocator(k=1).backtest(proba.iloc[:1], proba)
