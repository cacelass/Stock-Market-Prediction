"""T+1 en paper trading: la señal del cierre t se ejecuta en la sesión t+1.

Mismo criterio que backtest.py (P0-1): la probabilidad del día t usa datos del
cierre t, así que operar al MISMO cierre es lookahead. PaperPortfolio ejecuta
por defecto en t+1 (apertura si se pasa `opens`, si no el cierre siguiente);
`execution="same_close"` queda como modo legacy documentado.
"""

import pandas as pd
import pytest

from inversion.trading.paper import PaperPortfolio, PaperState
from inversion.trading.signals import Signal

CAPITAL = 10_000.0
PRICES = pd.Series([100.0, 110.0, 121.0])
OPENS = pd.Series([100.0, 105.0, 110.0])
BUY_ALL = pd.Series([1.0, 1.0, 1.0])


def _run(
    prices: pd.Series = PRICES,
    probs: pd.Series = BUY_ALL,
    opens: pd.Series | None = None,
    execution: str = "next_open",
) -> PaperState:
    opens_map = None if opens is None else {"AAPL": opens}
    return PaperPortfolio(initial_capital=CAPITAL).run({"AAPL": (prices, probs)}, opens=opens_map, execution=execution)


def test_default_entry_is_next_session_open():
    # BUY al cierre del día 0 → se entra en el día 1 a la apertura 105, no al
    # cierre 110 ni al cierre 100 que produjo la señal.
    state = _run(opens=OPENS)
    [trade] = state.trades
    assert trade.signal is Signal.BUY
    assert trade.date == PRICES.index[1]
    assert trade.price == pytest.approx(105.0)
    assert trade.shares == pytest.approx(CAPITAL / 105.0)
    assert state.holdings["AAPL"] == pytest.approx(CAPITAL / 105.0)
    assert state.cash == pytest.approx(0.0)


def test_default_without_opens_uses_next_close():
    # Con datos solo de cierre, la ejecución T+1 usa el cierre siguiente:
    # entra en 110 (no en 100).
    state = _run()
    [trade] = state.trades
    assert trade.date == PRICES.index[1]
    assert trade.price == pytest.approx(110.0)
    assert trade.shares == pytest.approx(CAPITAL / 110.0)


def test_no_lookahead_tampering_decision_close_does_not_change_entry():
    # El cierre del día 0 es el que produjo la señal: cambiarlo no puede
    # cambiar el precio de ejecución (día 1, apertura 105) ni las acciones.
    base = _run(opens=OPENS)
    tampered_prices = PRICES.copy()
    tampered_prices.iloc[0] = 1_000_000.0
    tampered = _run(prices=tampered_prices, opens=OPENS)
    assert tampered.trades[0].price == pytest.approx(105.0)
    assert tampered.trades[0].shares == pytest.approx(base.trades[0].shares)

    # Y el cierre de la sesión de ejecución no decide la entrada (solo valora).
    tampered_exec = PRICES.copy()
    tampered_exec.iloc[1] = 999.0
    result_exec = _run(prices=tampered_exec, opens=OPENS)
    assert result_exec.trades[0].price == pytest.approx(105.0)


def test_sell_executes_next_session_not_same_close():
    # BUY día 0 → entra día 1 al cierre 110; SELL día 1 → vende día 2 en 121.
    prices = pd.Series([100.0, 110.0, 121.0])
    probs = pd.Series([0.9, 0.1, 0.1])
    state = _run(prices=prices, probs=probs)
    buy, sell = state.trades
    assert buy.price == pytest.approx(110.0)
    assert sell.price == pytest.approx(121.0)
    assert state.cash == pytest.approx(CAPITAL * 121.0 / 110.0)
    assert state.holdings == {}


def test_signal_on_last_session_does_not_execute():
    # No hay sesión siguiente: la BUY del último día no se ejecuta.
    prices = pd.Series([100.0, 110.0])
    probs = pd.Series([0.5, 1.0])
    state = _run(prices=prices, probs=probs)
    assert state.trades == []
    assert state.holdings == {}
    assert state.cash == pytest.approx(CAPITAL)


def test_legacy_same_close_documents_lookahead():
    # Modo legacy: se opera al mismo cierre que produjo la señal. Se conserva
    # solo para reproducir resultados previos; es lookahead por definición.
    state = _run(opens=OPENS, execution="same_close")
    [trade] = state.trades
    assert trade.date == PRICES.index[0]
    assert trade.price == pytest.approx(100.0)
    assert trade.shares == pytest.approx(CAPITAL / 100.0)


def test_invalid_execution_mode_raises():
    with pytest.raises(ValueError, match="execution"):
        _run(execution="close")
