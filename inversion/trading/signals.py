"""Señales de trading: de probabilidad de subida a decisión.

Target del modelo (``inversion.data.make_dataset.build_ml_ready``)::

    target = 1  si  close(t+5) / close(t) - 1 > 2%
    target = 0  en caso contrario

La clase 0 NO significa "baja": agrupa caídas, movimientos planos y subidas de
hasta +2%. Es "no sube más de un 2% en 5 días".

Convención del repo: p = P(clase 1) = P(>2% en 5d), la que devuelve
``predict_model.predict_future`` como ``prob_sube``. Entonces ``1 - p`` es
P(no >2%), NO P(bajada).

Bandas de la señal con el umbral por defecto (``ENTER_THRESHOLD = 0.6``):
    p >= 0.6        → BUY  (alta P(>2%))
    0.4 < p < 0.6   → HOLD
    p <= 0.4        → SELL (baja P(>2%): salir del largo, no abrir corto)

Trabajo futuro: separar P(>2%) / P(0% a 2%) / P(<0%) exige un modelo de 3
clases. Con el target binario actual no se puede afirmar P(bajada) a partir de
``1 - p``; SELL solo indica que la probabilidad del movimiento alcista
objetivo es baja.
"""

from enum import Enum


class Signal(str, Enum):
    """Decisión de trading para un día.

    SELL conserva el string histórico por compatibilidad con paper/backtest,
    donde solo cierra una posición larga. No predice una caída.
    """

    BUY = "BUY"
    HOLD = "HOLD"
    SELL = "SELL"


# Umbral de entrada: se compra solo con P(>2% en 5d) >= 0.6. La banda de salida
# es simétrica, p <= 1 - umbral (= 0.4), que también es "P(>2%) baja".
ENTER_THRESHOLD = 0.6
# Alias histórico que importan paper/backtest/viabilidad/market_regime.
DEFAULT_THRESHOLD = ENTER_THRESHOLD


def probability_band(p: float, threshold: float = DEFAULT_THRESHOLD) -> str:
    """Banda de P(>2% en 5d) para p: 'enter', 'hold' o 'exit'.

    'exit' significa P(>2%) baja (p <= 1 - threshold), no "se espera caída":
    la clase 0 también incluye subidas de hasta +2%.

    Args:
        p : P(>2% en 5d) en [0, 1].
        threshold : umbral en (0.5, 1].

    Returns:
        'enter' si p >= threshold, 'exit' si p <= 1 - threshold, 'hold' si no.

    Raises:
        ValueError: si threshold no está en (0.5, 1].
    """
    if not 0.5 < threshold <= 1.0:
        raise ValueError(f"threshold debe estar en (0.5, 1], no {threshold}")
    if p >= threshold:
        return "enter"
    if p <= 1.0 - threshold:
        return "exit"
    return "hold"


_BAND_TO_SIGNAL = {
    "enter": Signal.BUY,
    "hold": Signal.HOLD,
    "exit": Signal.SELL,
}


def signal_from_probability(p: float, threshold: float = DEFAULT_THRESHOLD) -> Signal:
    """Convierte p = P(>2% en 5d) en señal.

    SELL es la banda de salida (EXIT): p baja de subir >2%, no una predicción
    de bajada. Ver ``probability_band``.

    Args:
        p : P(>2% en 5d) en [0, 1].
        threshold : umbral en (0.5, 1]. Comprar si p >= threshold, salir si
            p <= 1 - threshold, mantener si no hay señal.

    Returns:
        Signal.BUY / Signal.HOLD / Signal.SELL

    Raises:
        ValueError: si threshold no está en (0.5, 1], porque entonces las
            zonas de compra y venta se solapan y la señal es ambigua.
    """
    return _BAND_TO_SIGNAL[probability_band(p, threshold)]


def signal_from_probability_sentiment(
    p: float,
    sentiment: float,
    threshold: float = DEFAULT_THRESHOLD,
    sentiment_threshold: float = 0.0,
) -> Signal:
    """Señal híbrida: probabilidad del modelo + score de sentimiento (TRADE-006).

    Exige que el modelo y el sentimiento estén ALINEADOS: se opera solo cuando
    ambos apuntan en la misma dirección. El sentimiento del día t se conoce el
    propio día t (se calcula con la información disponible ese día), así que
    usarlo en la señal del día t no introduce fuga.

    Reglas (simétricas en p):
        - BUY  si p >= threshold Y sentiment >  sentiment_threshold
        - SELL si p <= 1 - threshold Y sentiment < -sentiment_threshold
        - HOLD en el resto (probabilidad y sentimiento en desacuerdo, o sin
          señal de ninguno de los dos lados).

    La pata de probabilidad del SELL es la banda de salida de
    ``probability_band``: P(>2% en 5d) baja, no P(bajada) alta. La dirección
    bajista la aporta el sentimiento negativo; sin él, la señal sería HOLD.

    Args:
        p : P(>2% en 5d) en [0, 1] (la que devuelve predict_model).
        sentiment : score de sentimiento del día t, alineado con p.
        threshold : umbral de probabilidad en (0.5, 1], igual que en
            signal_from_probability.
        sentiment_threshold : umbral de sentimiento >= 0. Comprar exige
            sentiment > sentiment_threshold; vender exige sentiment <
            -sentiment_threshold. Con 0.0 (default): BUY si sentiment > 0 y
            SELL si sentiment < 0.

    Returns:
        Signal.BUY / Signal.HOLD / Signal.SELL

    Raises:
        ValueError: si threshold no está en (0.5, 1] o sentiment_threshold < 0.
    """
    if not 0.5 < threshold <= 1.0:
        raise ValueError(f"threshold debe estar en (0.5, 1], no {threshold}")
    if sentiment_threshold < 0.0:
        raise ValueError(f"sentiment_threshold debe ser >= 0, no {sentiment_threshold}")
    if p >= threshold and sentiment > sentiment_threshold:
        return Signal.BUY
    if p <= 1.0 - threshold and sentiment < -sentiment_threshold:
        return Signal.SELL
    return Signal.HOLD
