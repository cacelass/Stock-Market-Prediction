"""trend_ratios.py — Ratios de tendencia invariantes de escala.

Sustituyen a los niveles crudos de precio/media (no comparables entre tickers)
por distancias relativas a la tendencia: precio vs media móvil, media corta vs
larga y drawdown/upside frente al máximo/mínimo rodante. Todas las ventanas son
trailing: la barra ``t`` solo usa datos hasta ``t`` (incluida).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Ratio con denominador cero -> NaN y sin inf (warmup incluido)."""
    den = denominator.astype(float).replace(0.0, np.nan)
    return (numerator / den).replace([np.inf, -np.inf], np.nan)


def add_trend_ratio_features(
    df: pd.DataFrame,
    price_col: str = "close",
) -> pd.DataFrame:
    """Añade ratios de tendencia invariantes de escala (sin look-ahead).

    Para cada barra ``t`` (todas las ventanas son trailing, incluyen la barra
    actual y nada posterior):

    - ``ret_ma{w}`` para w en (20, 50, 200): ``precio / ma_w - 1``. Se reutiliza
      la columna ``ma_{w}`` si ya existe en ``df``; si no, se calcula como media
      móvil simple de ``w`` barras. Distancia relativa a la tendencia
      (0 = precio en la media, >0 = por encima).
    - ``ma50_ma200``: ``ma_50 / ma_200 - 1``. Fuerza continua del cruce
      dorado/muerte (0 = cruce, >0 = media corta por encima de la larga).
    - ``price_rolling_max_{w}`` para w en (20, 60, 252):
      ``precio / máximo_rodante(w) - 1``. Drawdown relativo desde el máximo
      (<= 0, 0 = en máximos).
    - ``price_rolling_min_{w}`` para w en (20, 60, 252):
      ``precio / mínimo_rodante(w) - 1``. Distancia relativa sobre el mínimo
      (>= 0, 0 = en mínimos).
    - ``bb_position_ratio``: ``(precio - bb_lower) / (bb_upper - bb_lower)``.
      Usa ``bb_upper``/``bb_lower`` si ya existen; si no, las bandas de
      Bollinger (20, 2σ) calculadas sobre el precio. Anchura cero (serie
      constante) -> NaN.

    Los denominadores cero degradan a NaN (nunca inf), así que warmup y tramos
    planos quedan finitos-seguros para los modelos.

    Args:
        df: DataFrame con la columna de precio (y, opcionalmente, ``ma_*`` y
            ``bb_upper``/``bb_lower`` ya calculadas).
        price_col: Nombre de la columna de precio.

    Returns:
        Copia del DataFrame con las features añadidas. Si falta ``price_col``
        devuelve la copia sin cambios.
    """
    out = df.copy()
    if price_col not in out.columns:
        return out
    p = pd.to_numeric(out[price_col], errors="coerce")

    ma: dict[int, pd.Series] = {}
    for w in (20, 50, 200):
        col = f"ma_{w}"
        if col in out.columns:
            ma[w] = pd.to_numeric(out[col], errors="coerce")
        else:
            ma[w] = p.rolling(w).mean()
        out[f"ret_ma{w}"] = _safe_ratio(p, ma[w]) - 1.0

    out["ma50_ma200"] = _safe_ratio(ma[50], ma[200]) - 1.0

    for w in (20, 60, 252):
        out[f"price_rolling_max_{w}"] = _safe_ratio(p, p.rolling(w).max()) - 1.0
        out[f"price_rolling_min_{w}"] = _safe_ratio(p, p.rolling(w).min()) - 1.0

    if "bb_upper" in out.columns and "bb_lower" in out.columns:
        upper = pd.to_numeric(out["bb_upper"], errors="coerce")
        lower = pd.to_numeric(out["bb_lower"], errors="coerce")
    else:
        mid = p.rolling(20).mean()
        std = p.rolling(20).std()
        upper = mid + 2.0 * std
        lower = mid - 2.0 * std
    out["bb_position_ratio"] = _safe_ratio(p - lower, upper - lower)

    return out
