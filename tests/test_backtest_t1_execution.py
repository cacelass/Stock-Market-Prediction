"""T+1: la señal decidida al cierre t se ejecuta en la sesión siguiente (P0-1).

Las features y la probabilidad del día t usan close/high/low/volume de t
(add_derived_features), así que operar al MISMO cierre t es lookahead: en vivo
ese cierre aún no se conoce cuando se decide. El backtest ejecuta por defecto
en t+1 (apertura si hay `opens`, si no el cierre siguiente); el modo legacy
"same_close" se conserva solo para reproducir informes antiguos.
"""

import pandas as pd
import pytest

from inversion.trading.backtest import run_backtest

CAPITAL = 10_000.0
PRICES = pd.Series([100.0, 110.0, 121.0])
OPENS = pd.Series([100.0, 105.0, 110.0])
BUY_ALL = pd.Series([1.0, 1.0, 1.0])


def _implied_entry(result, prices: pd.Series, day: int, capital: float = CAPITAL) -> float:
    """Precio de entrada implícito en la equity del día de ejecución.

    Sin costes y estando plano antes: equity[día] = capital * close[día] / entrada.
    """
    return float(prices.iloc[day]) * capital / float(result.equity.iloc[day])


def test_default_entry_is_next_session_open():
    # BUY al cierre del día 0 → se entra en el día 1 a la apertura 105, no al
    # cierre 110 ni al cierre 100 que produjo la señal.
    result = run_backtest(PRICES, BUY_ALL, opens=OPENS)
    assert _implied_entry(result, PRICES, 1) == pytest.approx(105.0)
    assert result.equity.iloc[1] == pytest.approx(CAPITAL * 110.0 / 105.0)
    assert result.final_equity == pytest.approx(CAPITAL * 121.0 / 105.0)
    assert result.n_trades == 1


def test_default_without_opens_uses_next_close():
    # Con datos solo de cierre, la ejecución T+1 usa el cierre siguiente:
    # entra en 110 (no en 100) → 10% en vez del 21% del modo lookahead.
    result = run_backtest(PRICES, BUY_ALL)
    assert _implied_entry(result, PRICES, 1) == pytest.approx(110.0)
    assert result.total_return == pytest.approx(0.10)


def test_no_lookahead_tampering_decision_close_does_not_change_entry():
    # El cierre del día 0 es el que produjo la señal: cambiarlo no puede
    # cambiar el precio de ejecución (día 1, apertura 105) ni la equity final.
    base = run_backtest(PRICES, BUY_ALL, opens=OPENS)
    tampered_prices = PRICES.copy()
    tampered_prices.iloc[0] = 1_000_000.0
    tampered = run_backtest(tampered_prices, BUY_ALL, opens=OPENS)
    assert _implied_entry(tampered, PRICES, 1) == pytest.approx(105.0)
    assert tampered.final_equity == pytest.approx(base.final_equity)

    # Y el cierre del día de ejecución no decide la entrada (solo valora):
    tampered_exec = PRICES.copy()
    tampered_exec.iloc[1] = 999.0
    result_exec = run_backtest(tampered_exec, BUY_ALL, opens=OPENS)
    assert _implied_entry(result_exec, tampered_exec, 1) == pytest.approx(105.0)


def test_sell_executes_next_session_not_same_close():
    # El SELL del cierre 120 se ejecuta en el día 2 a la apertura 50: la caída
    # ocurre antes de poder salir. En same_close se salía en 120 (+20%).
    prices = pd.Series([100.0, 120.0, 60.0])
    opens = pd.Series([100.0, 110.0, 50.0])
    probs = pd.Series([0.9, 0.1, 0.1])

    result = run_backtest(prices, probs, opens=opens)
    # Entrada día 1 en 110; salida día 2 en 50 → 50/110 - 1 (la equity del día
    # 1 marca 120, pero la venta ocurre a la apertura siguiente).
    assert result.total_return == pytest.approx(50.0 / 110.0 - 1.0)

    legacy = run_backtest(prices, probs, execution="same_close")
    assert legacy.total_return == pytest.approx(0.20)


def test_signal_on_last_session_does_not_execute():
    # No hay sesión siguiente: la BUY del último día no se ejecuta.
    prices = pd.Series([100.0, 110.0])
    probs = pd.Series([0.5, 1.0])
    result = run_backtest(prices, probs)
    assert result.n_trades == 0
    assert result.final_equity == pytest.approx(CAPITAL)


def test_costs_apply_on_next_open_price():
    result = run_backtest(PRICES, BUY_ALL, opens=OPENS, cost_per_trade=0.01)
    assert result.equity.iloc[1] == pytest.approx(CAPITAL * 110.0 / (105.0 * 1.01))


def test_opens_align_by_index_not_position():
    idx = pd.date_range("2024-01-01", periods=3)
    prices = pd.Series([100.0, 110.0, 121.0], index=idx)
    probs = pd.Series([1.0, 1.0, 1.0], index=idx)
    # Mismas etiquetas en otro orden: por etiqueta el día 1 vale 105; por
    # posición (iloc[1]) valdría 100.
    opens = pd.Series([999.0, 100.0, 105.0], index=[idx[2], idx[0], idx[1]])
    result = run_backtest(prices, probs, opens=opens)
    assert _implied_entry(result, prices, 1) == pytest.approx(105.0)


def test_legacy_same_close_documents_lookahead():
    # Modo legacy: se entra al mismo cierre que produjo la señal. Se conserva
    # solo para reproducir informes previos; es lookahead por definición.
    result = run_backtest(PRICES, BUY_ALL, execution="same_close")
    assert _implied_entry(result, PRICES, 0) == pytest.approx(100.0)
    assert result.total_return == pytest.approx(0.21)


def test_invalid_execution_mode_raises():
    with pytest.raises(ValueError, match="execution"):
        run_backtest(PRICES, BUY_ALL, execution="close")
