"""test_backtest_engine.py — PnL por precio del BacktestEngine legacy, a mano.

Semántica bajo test (ver docstring del módulo):
- ``capital`` es el cash; ``equity`` = cash + acciones * último precio.
- ``weight`` es la fracción del equity (revalorizado al precio de ejecución)
  a comprar/vender; se clampea a [0, 1].
- Comisión = commission * nocional; ejecución con slippage:
  buy -> price*(1+slippage), sell -> price*(1-slippage).
- ``pnl``/``realized_pnl`` de una venta = acciones*(exec-entry) menos la
  comisión de venta y la parte proporcional de la comisión de compra.
"""

import pytest

from inversion.backtest.backtest_engine import BacktestEngine


def test_no_signals_capital_unchanged():
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.001, slippage=0.0005)
    perf = engine.get_performance()
    assert perf["n_trades"] == 0
    assert perf["total_return"] == 0.0
    assert perf["sharpe_ratio"] == 0.0
    assert perf["max_drawdown"] == 0.0
    assert perf["final_capital"] == pytest.approx(10_000.0)
    assert perf["cash"] == pytest.approx(10_000.0)
    assert perf["realized_pnl"] == 0.0
    assert engine.equity == pytest.approx(10_000.0)


def test_hold_only_capital_unchanged():
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.001, slippage=0.0)
    trade = engine.execute_signal(
        {"action": "hold", "weight": 0.0, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    assert trade["size"] == 0
    assert trade["commission"] == 0
    assert engine.capital == pytest.approx(10_000.0)
    perf = engine.get_performance()
    assert perf["final_capital"] == pytest.approx(10_000.0)
    assert perf["total_return"] == 0.0


def test_buy_then_sell_profit_includes_both_commissions():
    # Sin slippage. Buy 50%: nocional 5000 -> 50 acciones @100, comisión 5.
    # Cash 4995; equity (mark 100) = 9995.
    # Sell todo @120: proceeds 6000, comisión 6, cash 4995+5994 = 10989.
    # PnL realizado = 50*(120-100) - 6 (venta) - 5 (compra) = 989.
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.001, slippage=0.0)
    buy = engine.execute_signal(
        {"action": "buy", "weight": 0.5, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    assert buy["shares"] == pytest.approx(50.0)
    assert buy["size"] == pytest.approx(5_000.0)
    assert buy["commission"] == pytest.approx(5.0)
    assert engine.capital == pytest.approx(4_995.0)
    assert engine.equity == pytest.approx(9_995.0)

    sell = engine.execute_signal(
        {"action": "sell", "weight": 1.0, "asset": "AAA"}, price=120.0, date="2026-01-02"
    )
    assert sell["shares"] == pytest.approx(50.0)
    assert sell["size"] == pytest.approx(6_000.0)
    assert sell["commission"] == pytest.approx(6.0)
    assert sell["pnl"] == pytest.approx(989.0)
    assert engine.capital == pytest.approx(10_989.0)
    assert engine.positions == []

    perf = engine.get_performance()
    assert perf["final_capital"] == pytest.approx(10_989.0)
    assert perf["total_return"] == pytest.approx(0.0989)
    assert perf["realized_pnl"] == pytest.approx(989.0)


def test_price_drop_is_marked_to_market():
    # Buy 100% @100 sin costes: 100 acciones, cash 0, equity 10000.
    # Hold @80: equity = 100*80 = 8000 -> -20%. Equity curve
    # [10000, 10000, 8000] -> retornos [0, -0.2], Sharpe/paso = -1.0, DD 0.2.
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.0, slippage=0.0)
    engine.execute_signal(
        {"action": "buy", "weight": 1.0, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    assert engine.equity == pytest.approx(10_000.0)
    engine.execute_signal(
        {"action": "hold", "weight": 0.0, "asset": "AAA"}, price=80.0, date="2026-01-02"
    )
    assert engine.capital == pytest.approx(0.0)
    assert engine.equity == pytest.approx(8_000.0)

    perf = engine.get_performance()
    assert perf["final_capital"] == pytest.approx(8_000.0)
    assert perf["total_return"] == pytest.approx(-0.20)
    assert perf["sharpe_ratio"] == pytest.approx(-1.0)
    assert perf["max_drawdown"] == pytest.approx(0.20)
    assert perf["realized_pnl"] == 0.0


def test_slippage_and_commission_hand_computed():
    # commission=1%, slippage=1%. Buy 50% @100 -> exec 101.
    # Nocional 5000 -> 5000/101 = 49.50495... acciones; comisión 50; cash 4950.
    # Sell @110 -> exec 108.9. Proceeds = 108.9*5000/101 = 5391.0891...
    # Comisión venta = 53.910891...; cash = 4950 + proceeds - comisión.
    # PnL = (108.9-101)*5000/101 - 53.910891... - 50 = 287.178217...
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.01, slippage=0.01)
    buy = engine.execute_signal(
        {"action": "buy", "weight": 0.5, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    assert buy["price"] == pytest.approx(101.0)
    assert buy["shares"] == pytest.approx(5000.0 / 101.0)
    assert engine.capital == pytest.approx(4_950.0)
    assert engine.equity == pytest.approx(9_950.0)

    sell = engine.execute_signal(
        {"action": "sell", "weight": 1.0, "asset": "AAA"}, price=110.0, date="2026-01-02"
    )
    assert sell["price"] == pytest.approx(108.9)
    assert sell["size"] == pytest.approx(544_500.0 / 101.0)
    assert sell["commission"] == pytest.approx(5_445.0 / 101.0)
    assert sell["pnl"] == pytest.approx(39500.0 / 101.0 - 5_445.0 / 101.0 - 50.0)

    perf = engine.get_performance()
    assert perf["final_capital"] == pytest.approx(engine.capital)
    assert perf["final_capital"] == pytest.approx(10_000.0 + sell["pnl"])
    assert perf["realized_pnl"] == pytest.approx(sell["pnl"])
    assert engine.positions == []


def test_partial_sell_keeps_remaining_position():
    # Buy 100% @100 -> 100 acciones. Sell 50% del equity @120 (marcado a 120,
    # equity 12000) -> vende 50, quedan 50 @100. Cash 6000, equity 12000.
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.0, slippage=0.0)
    engine.execute_signal(
        {"action": "buy", "weight": 1.0, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    sell = engine.execute_signal(
        {"action": "sell", "weight": 0.5, "asset": "AAA"}, price=120.0, date="2026-01-02"
    )
    assert sell["shares"] == pytest.approx(50.0)
    assert sell["pnl"] == pytest.approx(1_000.0)
    assert engine.capital == pytest.approx(6_000.0)
    assert engine.equity == pytest.approx(12_000.0)
    assert len(engine.positions) == 1
    assert engine.positions[0]["shares"] == pytest.approx(50.0)
    assert engine.positions[0]["entry_price"] == pytest.approx(100.0)


def test_sell_without_position_is_noop():
    # Regresión del bug original: vender sin posición no debe crear cash.
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.001, slippage=0.0)
    sell = engine.execute_signal(
        {"action": "sell", "weight": 1.0, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    assert sell["size"] == 0
    assert sell["shares"] == 0.0
    assert sell["commission"] == 0
    assert sell["pnl"] == 0.0
    assert engine.capital == pytest.approx(10_000.0)
    assert engine.equity == pytest.approx(10_000.0)
    assert engine.get_performance()["realized_pnl"] == 0.0


def test_second_buy_merges_at_weighted_entry():
    # Buy 50% @100 -> 50 acciones (cash 5000). Buy de nuevo @200 con
    # weight=0.5: equity revalorizado = 5000 + 50*200 = 15000, pero el cash
    # manda: nocional 5000 -> 25 acciones. Total 75 @ (50*100+25*200)/75.
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.0, slippage=0.0)
    engine.execute_signal(
        {"action": "buy", "weight": 0.5, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    engine.execute_signal(
        {"action": "buy", "weight": 0.5, "asset": "AAA"}, price=200.0, date="2026-01-02"
    )
    assert len(engine.positions) == 1
    pos = engine.positions[0]
    assert pos["shares"] == pytest.approx(75.0)
    assert pos["entry_price"] == pytest.approx(133.33333333333333)
    assert engine.capital == pytest.approx(0.0)
    assert engine.equity == pytest.approx(15_000.0)


def test_weight_clamped_and_buy_capped_by_cash():
    # weight=2 se clampea a 1 y la compra no deja el cash negativo.
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.0, slippage=0.0)
    buy = engine.execute_signal(
        {"action": "buy", "weight": 2.0, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    assert buy["shares"] == pytest.approx(100.0)
    assert engine.capital == pytest.approx(0.0)
    assert engine.equity == pytest.approx(10_000.0)


def test_reset_restores_initial_state():
    engine = BacktestEngine(initial_capital=10_000.0, commission=0.0, slippage=0.0)
    engine.execute_signal(
        {"action": "buy", "weight": 1.0, "asset": "AAA"}, price=100.0, date="2026-01-01"
    )
    engine.reset()
    assert engine.capital == pytest.approx(10_000.0)
    assert engine.positions == []
    assert engine.trades == []
    assert engine.equity == pytest.approx(10_000.0)
    assert engine.get_performance()["total_return"] == 0.0
