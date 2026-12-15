"""Tests para el ratio de Calmar / drawdown de strategy_benchmark.

Curvas con valores conocidos calculados a mano (sin RNG):

- equity [100, 110, 99, 121]: running max [100, 110, 110, 121],
  drawdowns [0, 0, -0.10, 0] -> max_drawdown = 0.10.
  Con periods_per_year=3 y 3 intervalos, CAGR = 121/100 - 1 = 0.21,
  luego Calmar = 0.21 / 0.10 = 2.1.
- returns [0.10, -0.10]: equity con base 1.0 = [1.0, 1.1, 0.99],
  max_drawdown = 0.10; con periods_per_year=2, CAGR = 0.99 - 1 = -0.01,
  luego Calmar = -0.1.
"""

import math

import pandas as pd
import pytest

from inversion.evaluation.strategy_benchmark import (
    calmar_ratio,
    calmar_ratio_from_returns,
    drawdown_series,
    drawdown_summary,
    max_drawdown,
)

KNOWN_EQUITY = [100.0, 110.0, 99.0, 121.0]


def test_drawdown_series_known_curve():
    idx = pd.date_range("2024-01-01", periods=4, freq="B")
    dd = drawdown_series(pd.Series(KNOWN_EQUITY, index=idx))
    assert list(dd.index) == list(idx)
    assert dd.tolist() == pytest.approx([0.0, 0.0, -0.10, 0.0])


def test_max_drawdown_known_curve():
    assert max_drawdown(pd.Series(KNOWN_EQUITY)) == pytest.approx(0.10)


def test_calmar_ratio_known_curve():
    # CAGR a mano: (121/100) ** (3/3) - 1 = 0.21; Calmar = 0.21 / 0.10 = 2.1
    assert calmar_ratio(pd.Series(KNOWN_EQUITY), periods_per_year=3) == pytest.approx(2.1)


def test_calmar_ratio_from_returns_known_curve():
    # CAGR a mano: 0.99 ** (2/2) - 1 = -0.01; Calmar = -0.01 / 0.10 = -0.1
    rets = pd.Series([0.10, -0.10])
    assert calmar_ratio_from_returns(rets, periods_per_year=2) == pytest.approx(-0.1)


def test_flat_equity_zero_drawdown_guard():
    flat = pd.Series([100.0, 100.0, 100.0])
    assert drawdown_series(flat).tolist() == pytest.approx([0.0, 0.0, 0.0])
    assert max_drawdown(flat) == 0.0
    # Guardia documentada: drawdown 0 -> Calmar nan, nunca inf.
    calmar = calmar_ratio(flat)
    assert math.isnan(calmar)
    assert not math.isinf(calmar)


def test_monotonic_increasing_zero_drawdown_guard():
    rising = pd.Series([100.0, 110.0, 121.0, 133.1])
    assert max_drawdown(rising) == 0.0
    calmar = calmar_ratio(rising, periods_per_year=3)
    assert math.isnan(calmar)
    assert not math.isinf(calmar)


def test_monotonic_decreasing_known_values():
    falling = pd.Series([100.0, 90.0, 81.0])
    # Drawdowns: 90/100-1 = -0.10; 81/100-1 = -0.19 -> max_drawdown = 0.19.
    # CAGR con 2 intervalos y periods_per_year=2: 0.81 - 1 = -0.19 -> Calmar = -1.0.
    assert drawdown_series(falling).tolist() == pytest.approx([0.0, -0.10, -0.19])
    assert max_drawdown(falling) == pytest.approx(0.19)
    assert calmar_ratio(falling, periods_per_year=2) == pytest.approx(-1.0)


def test_drawdown_summary_known_curve():
    summary = drawdown_summary(pd.Series(KNOWN_EQUITY), periods_per_year=3)
    assert summary["max_drawdown"] == pytest.approx(0.10)
    # La equity termina en su máximo (121), así que el drawdown actual es 0.
    assert summary["current_drawdown"] == pytest.approx(0.0)
    assert summary["annualized_return"] == pytest.approx(0.21)
    assert summary["calmar_ratio"] == pytest.approx(2.1)


def test_drawdown_summary_flat_equity_guard():
    summary = drawdown_summary(pd.Series([100.0, 100.0, 100.0]))
    assert summary["max_drawdown"] == 0.0
    assert summary["current_drawdown"] == 0.0
    assert summary["annualized_return"] == 0.0
    assert math.isnan(summary["calmar_ratio"])


def test_empty_input_contract():
    empty = pd.Series([], dtype=float)
    # La serie de drawdown de una entrada vacía es vacía...
    assert len(drawdown_series(empty)) == 0
    # ...pero los escalares que necesitan intervalos lanzan ValueError.
    with pytest.raises(ValueError):
        max_drawdown(empty)
    with pytest.raises(ValueError):
        calmar_ratio(empty)
    with pytest.raises(ValueError):
        calmar_ratio_from_returns(empty)
    with pytest.raises(ValueError):
        drawdown_summary(empty)


def test_single_point_contract():
    single = pd.Series([100.0])
    # Un punto aún no ha caído: drawdown 0, pero el CAGR no está definido.
    assert max_drawdown(single) == 0.0
    with pytest.raises(ValueError):
        calmar_ratio(single)
    with pytest.raises(ValueError):
        drawdown_summary(single)


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        calmar_ratio(pd.Series(KNOWN_EQUITY), periods_per_year=0)
    with pytest.raises(ValueError):
        drawdown_series(pd.Series([100.0, 0.0, 110.0]))
    with pytest.raises(ValueError):
        max_drawdown(pd.Series([100.0, -5.0]))
    # Un retorno del -100 % o peor deja la equity en <= 0.
    with pytest.raises(ValueError):
        calmar_ratio_from_returns(pd.Series([0.10, -1.0]))
