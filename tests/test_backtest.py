"""test_backtest.py — Métricas del backtest verificadas a mano (TRADE-001)."""

import numpy as np
import pandas as pd
import pytest

from inversion.trading.backtest import BacktestResult, backtest_ticker, run_backtest
from inversion.trading.signals import Signal, signal_from_probability_sentiment


def test_always_buy_rising_price_returns_price_gain():
    # Entra en 100 y se mantiene: 1.1 * 1.1 - 1 = 21%.
    # same_close: legacy semantics for metric math (compounding del capital).
    prices = pd.Series([100.0, 110.0, 121.0])
    probs = pd.Series([1.0, 1.0, 1.0])
    result = run_backtest(prices, probs, initial_capital=10_000.0, execution="same_close")
    assert result.total_return == pytest.approx(0.21)
    assert result.final_equity == pytest.approx(12_100.0)
    assert result.n_trades == 1


def test_always_buy_matches_buy_and_hold():
    # same_close: legacy semantics for metric math. Con T+1 la estrategia
    # entra un día tarde y ya no replica buy&hold (eso lo cubre
    # test_backtest_t1_execution.py).
    prices = pd.Series([100.0, 110.0, 121.0])
    probs = pd.Series([1.0, 1.0, 1.0])
    result = run_backtest(prices, probs, execution="same_close")
    assert result.total_return == pytest.approx(result.buy_hold_return)
    pd.testing.assert_series_equal(result.equity, result.buy_hold_equity)


def test_constant_price_zero_metrics():
    prices = pd.Series([100.0, 100.0, 100.0, 100.0])
    probs = pd.Series([1.0, 1.0, 1.0, 1.0])
    result = run_backtest(prices, probs)
    assert result.total_return == 0.0
    assert result.sharpe == 0.0
    assert result.max_drawdown == 0.0


def test_sell_signal_exits_before_drop():
    # T+1: el BUY del día 0 entra en el día 1 (110). La SELL del cierre 120
    # (día 2) se ejecuta en el día 3 a la apertura 120, antes de que el cierre
    # caiga a 60. Estrategia +9.09% (120/110) vs -40% de buy&hold.
    prices = pd.Series([100.0, 110.0, 120.0, 60.0])
    opens = pd.Series([100.0, 110.0, 120.0, 120.0])
    probs = pd.Series([0.9, 0.9, 0.1, 0.5])
    result = run_backtest(prices, probs, opens=opens)
    assert result.total_return == pytest.approx(120.0 / 110.0 - 1.0)
    assert result.buy_hold_return == pytest.approx(-0.40)
    assert result.n_trades == 1


def test_hold_keeps_position_without_reentry():
    # T+1: el BUY del día 0 entra en el día 1 al cierre 110; el HOLD del día 1
    # mantiene la posición y el BUY del día 2 no re-entra (ya estamos en largo)
    # → 121/110 - 1 = 10% con una sola operación.
    prices = pd.Series([100.0, 110.0, 121.0])
    probs = pd.Series([0.9, 0.5, 0.9])
    result = run_backtest(prices, probs, threshold=0.6)
    assert result.n_trades == 1
    assert result.total_return == pytest.approx(0.10)


def test_win_rate_fraction_of_signal_days_that_rose():
    # Días con señal (no HOLD): 1, 2, 3. Subieron: 110>100 ✓, 90>110 ✗, 120>90 ✓ → 2/3
    prices = pd.Series([100.0, 110.0, 90.0, 120.0])
    probs = pd.Series([1.0, 1.0, 1.0, 1.0])
    result = run_backtest(prices, probs)
    assert result.win_rate == pytest.approx(2 / 3)


def test_max_drawdown_propagated():
    # Equity [10000, 9000, 8000] → 8000/10000 - 1 = -20%.
    # same_close: legacy semantics for metric math.
    prices = pd.Series([100.0, 90.0, 80.0])
    probs = pd.Series([1.0, 1.0, 1.0])
    result = run_backtest(prices, probs, execution="same_close")
    assert result.max_drawdown == pytest.approx(-0.20)


def test_cagr_one_year_equals_total_return():
    # 253 precios = 252 días de trading → exponente 252/252 = 1 → CAGR = retorno total = 10%
    # same_close: legacy semantics for metric math.
    prices = pd.Series(np.linspace(100.0, 110.0, 253))
    probs = pd.Series([1.0] * 253)
    result = run_backtest(prices, probs, execution="same_close")
    assert result.total_return == pytest.approx(0.10)
    assert result.cagr == pytest.approx(0.10)


def test_sharpe_hand_computed():
    # Equity [10000, 11000, 10500, 11500] → retornos [0.1, -0.0454545, 0.0952381]
    # mean = 0.0499279, std(ddof=1) = 0.0826379
    # sharpe = 0.0499279 / 0.0826379 * √252 ≈ 9.591
    # same_close: legacy semantics for metric math.
    prices = pd.Series([100.0, 110.0, 105.0, 115.0])
    probs = pd.Series([1.0, 1.0, 1.0, 1.0])
    result = run_backtest(prices, probs, execution="same_close")
    assert result.sharpe == pytest.approx(9.591, abs=1e-2)


def test_costs_reduce_final_return():
    # Varias operaciones: con costes, el retorno final es menor o igual.
    prices = pd.Series([100.0, 110.0, 90.0, 100.0, 120.0])
    probs = pd.Series([0.9, 0.1, 0.9, 0.5, 0.1])
    result_no_costs = run_backtest(prices, probs)
    result_costs = run_backtest(prices, probs, cost_per_trade=0.01, slippage=0.005)
    assert result_costs.n_trades == result_no_costs.n_trades == 2
    assert result_costs.total_return <= result_no_costs.total_return
    assert result_costs.final_equity <= result_no_costs.final_equity


def test_cost_applied_on_buy_and_sell():
    # Compra en 100 (paga 0.1% comisión + 0.1% slippage) y vende en 110
    # (cobra 0.998 del equity): cash = 10000 * 110/100.2 * 0.998.
    # same_close: legacy semantics for metric math (coste en compra y venta).
    prices = pd.Series([100.0, 110.0])
    probs = pd.Series([0.9, 0.1])
    result = run_backtest(prices, probs, cost_per_trade=0.001, slippage=0.001, execution="same_close")
    expected = 10_000.0 * (110.0 / 100.2) * 0.998
    assert result.final_equity == pytest.approx(expected)
    assert result.n_trades == 1


def test_backtest_ticker_end_to_end(patch_paths, sample_df):
    """Con modelo+scaler guardados (patrón de test_predict_model), el backtest corre."""
    from inversion.features.build_features import add_derived_features, fit_and_save_scaler
    from inversion.models.train_model import available_feature_cols, train_rf_model

    df = add_derived_features(sample_df.copy())
    cols = available_feature_cols(df)
    feat = df.dropna(subset=cols)
    X_df = feat[cols]  # DataFrame → scaler conserva feature names
    y = (feat["return"] > 0).astype(int).values
    fit_and_save_scaler(X_df, filename="scaler_AAPL.pkl")
    train_rf_model(X_df.values, y, filename="rf_AAPL.pkl")

    out = patch_paths["INTERIM_DATA_DIR"] / "features_AAPL_ml_ready.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)

    result = backtest_ticker("AAPL")
    assert isinstance(result, BacktestResult)
    assert result.initial_capital == 10_000.0
    assert np.isfinite(result.total_return)
    assert np.isfinite(result.sharpe)


def test_run_backtest_accepts_custom_signal_fn():
    # signal_fn permite inyectar la señal por día (i, p, threshold): aquí la
    # híbrida modelo+sentimiento de TRADE-006 veta la compra del día 1.
    prices = pd.Series([100.0, 110.0, 121.0])
    probs = pd.Series([0.9, 0.5, 0.5])
    sentiment = pd.Series([-0.5, 0.0, 0.0])

    def hybrid(i, p, threshold):
        return signal_from_probability_sentiment(p, sentiment.iloc[i], threshold)

    result = run_backtest(prices, probs, signal_fn=hybrid)
    # Solo-modelo habría comprado (p=0.9); la híbrida se queda en cash → 0%.
    assert result.total_return == pytest.approx(0.0)
    assert result.n_trades == 0

    # T+1: el BUY del día 0 se ejecuta en el día 1 al cierre 110 → 10%.
    result_buy = run_backtest(prices, probs, signal_fn=lambda i, p, t: Signal.BUY)
    assert result_buy.total_return == pytest.approx(0.10)
    assert result_buy.n_trades == 1
