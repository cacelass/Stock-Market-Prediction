"""test_topk_default_allocation.py — top-k como reparto por defecto (con fallback).

Cubre la promoción del reparto top-k por probabilidad en
``portfolio.allocate_capital`` (decisión del usuario, con la salvedad del
control aleatorio p=0.070) y su cableado opcional en ``PaperPortfolio``.
"""

import pandas as pd
import pytest

from inversion.trading.paper import PaperPortfolio
from inversion.trading.portfolio import allocate_capital

TICKERS = ["AAPL", "MSFT", "NVDA"]


def _probas(rows: list[list[float]], tickers: list[str] = TICKERS) -> pd.DataFrame:
    return pd.DataFrame(
        rows,
        columns=tickers,
        index=pd.date_range("2024-01-01", periods=len(rows), freq="B"),
    )


# 6 filas: 0-4 prefieren AAPL/MSFT; la fila 5 (rebalanceo semanal) prefiere NVDA/AAPL.
_ROWS = [
    [0.90, 0.50, 0.10],
    [0.10, 0.90, 0.20],
    [0.10, 0.90, 0.20],
    [0.10, 0.90, 0.20],
    [0.10, 0.90, 0.20],
    [0.80, 0.10, 0.90],
]


def test_latest_date_topk_weights_sum_to_one_with_exactly_k_names():
    alloc = allocate_capital(1_000.0, tickers=TICKERS, probas=_probas(_ROWS))
    # última fecha (fila 5, rebalanceo): NVDA y AAPL, 50/50
    assert set(alloc) == {"NVDA", "AAPL"}
    assert sum(alloc.values()) == pytest.approx(1_000.0)
    assert alloc["NVDA"] == pytest.approx(500.0)
    assert alloc["AAPL"] == pytest.approx(500.0)


def test_weekly_holding_unchanged_between_rebalance_dates():
    frame = _probas(_ROWS)
    # filas 1 y 4 caen entre rebalanceos: se mantiene la selección de la fila 0
    at_row_1 = allocate_capital(1_000.0, tickers=TICKERS, probas=frame.iloc[:2])
    at_row_4 = allocate_capital(1_000.0, tickers=TICKERS, probas=frame.iloc[:5])
    assert set(at_row_1) == set(at_row_4) == {"AAPL", "MSFT"}
    assert at_row_1 == pytest.approx(at_row_4)
    # al llegar al rebalanceo (fila 5) sí se re-rankea
    at_row_5 = allocate_capital(1_000.0, tickers=TICKERS, probas=frame)
    assert set(at_row_5) == {"NVDA", "AAPL"}


def test_fallback_to_equal_weights_without_probas():
    alloc = allocate_capital(10_000.0, tickers=["AAPL", "MSFT"])
    assert alloc == {"AAPL": 5_000.0, "MSFT": 5_000.0}


@pytest.mark.parametrize("k", [2, 3])
def test_fallback_when_k_exceeds_available_tickers(k):
    probas = _probas([[0.9], [0.5]], tickers=["AAPL"])
    alloc = allocate_capital(10_000.0, tickers=["AAPL", "MSFT"], probas=probas, topk_k=k)
    assert alloc == {"AAPL": 5_000.0, "MSFT": 5_000.0}


def test_use_topk_false_keeps_equal_weights():
    alloc = allocate_capital(9_000.0, tickers=TICKERS, probas=_probas(_ROWS), use_topk=False)
    assert set(alloc) == set(TICKERS)
    assert alloc["AAPL"] == pytest.approx(3_000.0)


def test_explicit_weights_win_over_probas():
    alloc = allocate_capital(10_000.0, weights={"AAPL": 0.75, "MSFT": 0.25}, probas=_probas(_ROWS))
    assert alloc == {"AAPL": 7_500.0, "MSFT": 2_500.0}


def test_report_backtest_portfolio_row_stays_equal_weight():
    from inversion.trading.report_backtest import _portfolio_row

    df = pd.DataFrame(
        {
            "ticker": ["AAPL", "MSFT"],
            "total_return": [0.10, 0.20],
            "cagr": [0.09, 0.19],
            "sharpe": [1.0, 2.0],
            "max_drawdown": [-0.10, -0.20],
            "win_rate": [0.5, 0.6],
            "buy_hold_return": [0.11, 0.21],
            "final_equity": [11_000.0, 12_000.0],
            "n_trades": [1, 2],
        }
    )
    row = _portfolio_row(df, 10_000.0)
    # sin probas el reparto sigue siendo 50/50: 0.5 * 1.10 + 0.5 * 1.20 - 1
    assert row["total_return"] == pytest.approx(0.15)
    assert row["ticker"] == "CARTERA"


def test_paper_portfolio_uses_probas_for_initial_budget():
    probas = _probas([[0.20, 0.90, 0.10]])
    data = {ticker: (pd.Series([100.0, 100.0]), pd.Series([0.9, 0.9])) for ticker in TICKERS}
    state = PaperPortfolio(initial_capital=10_000.0, probas=probas).run(data)
    # top-2 = MSFT, AAPL: 5000 cada uno → 50 acciones a 100; NVDA sin presupuesto
    assert set(state.holdings) == {"MSFT", "AAPL"}
    assert state.holdings["MSFT"] == pytest.approx(50.0)
    assert state.cash == pytest.approx(0.0)
    assert state.equity == pytest.approx(10_000.0)
