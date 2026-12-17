"""test_signals_semantics.py — qué significa realmente la clase 0 y la banda SELL.

El target es binario: clase 1 = "sube >2% en 5 días", clase 0 = el resto
(incluye subidas de +1%, planos y caídas). Por eso p = P(>2%) y 1 - p =
P(no >2%): la señal SELL es una salida por baja P(>2%), no una predicción de
caída. Estos tests fijan esa interpretación.
"""

import pytest

from inversion.data.make_dataset import TARGET_THRESHOLD
from inversion.trading.signals import (
    DEFAULT_THRESHOLD,
    ENTER_THRESHOLD,
    Signal,
    probability_band,
    signal_from_probability,
    signal_from_probability_sentiment,
)


def test_threshold_constants_name_the_up_move_band():
    # El umbral es P(>2% en 5d), no P(bajada).
    assert ENTER_THRESHOLD == 0.6
    assert DEFAULT_THRESHOLD == ENTER_THRESHOLD


def test_bands_for_hand_cases():
    # p=0.7: alta P(>2%) → entrar.
    assert probability_band(0.7) == "enter"
    assert signal_from_probability(0.7) is Signal.BUY
    # p=0.5: sin señal clara → mantener.
    assert probability_band(0.5) == "hold"
    assert signal_from_probability(0.5) is Signal.HOLD
    # p=0.3: baja P(>2%) → salir. NO es "se espera caída".
    assert probability_band(0.3) == "exit"
    assert signal_from_probability(0.3) is Signal.SELL


def test_exit_band_does_not_claim_decline():
    # p=0.3 deja 0.7 de masa en "no >2%", que incluye subidas pequeñas: la
    # banda se llama "exit" (cerrar largo), nunca "sell"/"short"/"down".
    band = probability_band(0.3)
    assert band == "exit"
    assert band not in {"sell", "short", "decline", "down"}
    # SELL conserva el string histórico por compatibilidad:
    assert Signal.SELL.value == "SELL"


def test_class_zero_includes_positive_returns():
    # +1% en 5 días es clase 0 (no supera el 2%) pero NO es una caída.
    future_return = 0.01
    assert (future_return > TARGET_THRESHOLD) is False  # clase 0
    assert future_return > 0.0  # aun así subió
    # Con p = P(>2%) = 0.3 la banda de salida se dispara aunque el retorno
    # esperado pudiera ser positivo: SELL no afirma el signo del retorno.
    assert signal_from_probability(0.3) is Signal.SELL


def test_hybrid_sell_needs_negative_sentiment_not_just_low_up_probability():
    # p=0.3 (banda exit) con sentimiento positivo no vende: la dirección
    # bajista la aporta el sentimiento, no 1 - p.
    assert signal_from_probability_sentiment(0.3, sentiment=0.5) is Signal.HOLD
    assert signal_from_probability_sentiment(0.3, sentiment=-0.5) is Signal.SELL


def test_boundaries_use_the_constants():
    assert probability_band(ENTER_THRESHOLD) == "enter"
    assert probability_band(1.0 - ENTER_THRESHOLD) == "exit"
    assert probability_band((1.0 - ENTER_THRESHOLD) + 1e-9) == "hold"


def test_probability_band_rejects_invalid_threshold():
    with pytest.raises(ValueError):
        probability_band(0.5, threshold=0.5)
    with pytest.raises(ValueError):
        probability_band(0.5, threshold=1.5)
