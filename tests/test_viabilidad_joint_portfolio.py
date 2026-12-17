"""test_viabilidad_joint_portfolio.py — cartera conjunta con capital compartido.

Auditoría P1-2: la fila CARTERA del informe de viabilidad era la media de las
métricas por ticker, no una cartera real (sin capital compartido, sin
posiciones simultáneas, sin correlaciones). Este fichero fija el simulador
nuevo:

1. En un caso construido, la cuenta compartida difiere de la media de los
   retornos individuales: la pérdida de un ticker reduce el presupuesto del
   siguiente, con equity calculada a mano.
2. Sin operaciones, el capital no cambia.
3. Con un solo ticker, la cuenta conjunta reproduce exactamente su backtest
   individual (la réplica de ejecución T+1 y los costes son los mismos).
4. La ventana conjunta es la intersección de las ventanas test de los tickers.
"""

import numpy as np
import pandas as pd
import pytest

from inversion.trading.backtest import run_backtest
from inversion.trading.viabilidad import _executed_schedule, simulate_joint_portfolio

_START = "2024-01-01"


def _schedule(closes: list[float], trades: list[int]) -> pd.DataFrame:
    """Schedule mínimo (close + trade) indexado por días consecutivos."""
    return pd.DataFrame(
        {"close": closes, "trade": trades},
        index=pd.date_range(_START, periods=len(closes), freq="D"),
    )


def test_capital_compartido_difiere_de_la_media_de_retornos():
    # A compra al inicio y pierde la mitad mientras está dentro; B compra
    # DESPUÉS de esa pérdida, así que solo recibe la mitad del presupuesto que
    # tendría con una cuenta independiente de 100.
    a = _schedule([100.0, 50.0, 50.0, 50.0], [1, 0, -1, 0])
    b = _schedule([50.0, 50.0, 100.0, 100.0], [0, 1, 0, -1])
    joint = simulate_joint_portfolio({"A": a, "B": b}, initial_capital=100.0, cost_per_trade=0.0, slippage=0.0)

    # Cálculo a mano (capital 100, 2 tickers, sin costes):
    # día 0: A compra 50/100 = 0.5 acciones → equity 50 + 0.5*100 = 100.
    # día 1: A vale 0.5*50 = 25 → equity 75; B compra 37.5/50 = 0.75 acciones.
    # día 2: A vende 0.5*50 = 25 (caja 37.5); B vale 0.75*100 = 75 → 112.5.
    # día 3: B vende 75 → equity 112.5.
    assert list(joint.equity) == pytest.approx([100.0, 75.0, 112.5, 112.5])
    assert joint.total_return == pytest.approx(0.125)
    assert joint.n_trades == 2
    assert joint.win_rate == pytest.approx(0.5)  # B gana, A pierde

    # La media de retornos individuales (cuentas separadas de 100) es +25%:
    # A -50% y B +100%. Compartir capital da +12.5% porque la pérdida de A
    # dejó a B con la mitad de presupuesto.
    mean_return = ((50.0 / 100.0 - 1.0) + (100.0 / 50.0 - 1.0)) / 2
    assert mean_return == pytest.approx(0.25)
    assert joint.total_return != pytest.approx(mean_return)


def test_sin_operaciones_el_capital_no_cambia():
    a = _schedule([100.0, 101.0, 99.0], [0, 0, 0])
    b = _schedule([50.0, 49.0, 52.0], [0, 0, 0])
    joint = simulate_joint_portfolio({"A": a, "B": b}, initial_capital=100.0)

    assert joint.total_return == 0.0
    assert list(joint.equity) == pytest.approx([100.0, 100.0, 100.0])
    assert joint.n_trades == 0
    assert joint.win_rate == 0.0
    assert joint.sharpe == 0.0
    assert joint.max_drawdown == 0.0


def test_un_solo_ticker_reproduce_su_propio_backtest():
    rng = np.random.default_rng(7)
    n = 150
    idx = pd.date_range("2023-01-02", periods=n, freq="B")
    prices = pd.Series(100.0 * np.cumprod(1.0 + rng.normal(0.0005, 0.02, n)), index=idx)
    probs = pd.Series(rng.uniform(0.0, 1.0, n), index=idx)
    cost, slippage = 0.001, 0.0005

    expected = run_backtest(prices, probs, 10_000.0, 0.6, cost_per_trade=cost, slippage=slippage)
    joint = simulate_joint_portfolio(
        {"X": _executed_schedule(prices, probs, 0.6)},
        initial_capital=10_000.0,
        cost_per_trade=cost,
        slippage=slippage,
    )

    np.testing.assert_allclose(joint.equity.to_numpy(), expected.equity.to_numpy(), rtol=1e-12)
    assert joint.total_return == pytest.approx(expected.total_return)
    assert joint.cagr == pytest.approx(expected.cagr)
    assert joint.sharpe == pytest.approx(expected.sharpe)
    assert joint.max_drawdown == pytest.approx(expected.max_drawdown)
    assert joint.n_trades == expected.n_trades


def test_ventana_comun_es_la_interseccion():
    a = pd.DataFrame(
        {"close": 100.0, "trade": 0},
        index=pd.date_range("2024-01-01", periods=5, freq="D"),
    )
    b = pd.DataFrame(
        {"close": 50.0, "trade": 0},
        index=pd.date_range("2024-01-03", periods=5, freq="D"),
    )
    joint = simulate_joint_portfolio({"A": a, "B": b}, initial_capital=100.0)

    common = pd.date_range("2024-01-03", periods=3, freq="D")
    assert joint.n_test_days == len(common)
    assert list(joint.equity.index) == list(common)
