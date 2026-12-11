"""
technical_analysis.py — Soportes/resistencias, pivots y estructura de tendencia.

Features de análisis técnico clásicas, calculadas solo con información pasada
(sin leakage): los niveles se derivan de ventanas desplazadas (shifted) para que
la barra actual no forme parte de su propio soporte/resistencia.

Se integra en el pipeline de acciones vía ``add_derived_features``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Ventanas por defecto (trading ~1m, ~3m, ~1y).
SR_WINDOWS: tuple[int, ...] = (20, 60, 252)

# Nombres de columnas que genera este módulo (útil como "esquema" / selección).
TA_FEATURE_COLUMNS: list[str] = [
    # por ventana (20/60/252): nivel + distancia
    *(f"support_{w}" for w in SR_WINDOWS),
    *(f"resistance_{w}" for w in SR_WINDOWS),
    *(f"dist_to_support_{w}" for w in SR_WINDOWS),
    *(f"dist_to_resistance_{w}" for w in SR_WINDOWS),
    *(f"dist_to_support_pct_{w}" for w in SR_WINDOWS),
    *(f"dist_to_resistance_pct_{w}" for w in SR_WINDOWS),
    *(f"support_breakout_{w}" for w in SR_WINDOWS),
    *(f"resistance_breakout_{w}" for w in SR_WINDOWS),
    *(f"near_support_{w}" for w in SR_WINDOWS),
    *(f"near_resistance_{w}" for w in SR_WINDOWS),
    # pivots clásicos (barra previa)
    "pivot_pp",
    "pivot_r1",
    "pivot_s1",
    "pivot_r2",
    "pivot_s2",
    "dist_to_pivot_pp",
    "dist_to_pivot_r1",
    "dist_to_pivot_s1",
    "pivot_range_position",
    # estructura de tendencia (higher highs/lows) — past-only
    "hh_20",
    "hl_20",
    "ll_20",
    "lh_20",
    "trend_structure_up_20",
    "trend_structure_down_20",
    "trend_structure_score_20",
]


def _safe_ratio(numer: pd.Series, denom: pd.Series) -> pd.Series:
    """División segura: NaN/inf cuando el denominador es 0 o NaN."""
    denom = denom.replace(0, np.nan)
    out = numer / denom
    return out.replace([np.inf, -np.inf], np.nan)


def add_support_resistance_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = SR_WINDOWS,
    close_col: str = "close",
    high_col: str = "high",
    low_col: str = "low",
    proximity_pct: float = 0.01,
) -> pd.DataFrame:
    """Añade soportes/resistencias rolling, distancias y señales breakout/bounce.

    - Soporte/resistencia = min/max de las *N barras anteriores* (shift(1)),
      por lo que la barra actual no contamina su propio nivel (sin leakage).
    - Distancias en precio y en % sobre el cierre.
    - Breakout: el cierre cruza por encima de la resistencia previa / por debajo
      del soporte previo.
    - Near support/resistance ("bounce zone"): cierre dentro de `proximity_pct`
      del nivel.
    """
    out = df.copy()
    if close_col not in out.columns:
        return out

    close = pd.to_numeric(out[close_col], errors="coerce")
    # Usamos high/low si existen (niveles más realistas); si no, fallback a close.
    high = pd.to_numeric(out[high_col], errors="coerce") if high_col in out.columns else close
    low = pd.to_numeric(out[low_col], errors="coerce") if low_col in out.columns else close

    for w in windows:
        minp = max(5, w // 4)
        # Niveles calculados SOLO con el pasado (excluye la barra actual).
        support = low.shift(1).rolling(w, min_periods=minp).min()
        resistance = high.shift(1).rolling(w, min_periods=minp).max()

        out[f"support_{w}"] = support
        out[f"resistance_{w}"] = resistance

        # Distancia al nivel (positiva = precio por encima del soporte / por debajo de la resistencia).
        dist_sup = close - support
        dist_res = resistance - close
        out[f"dist_to_support_{w}"] = dist_sup
        out[f"dist_to_resistance_{w}"] = dist_res
        out[f"dist_to_support_pct_{w}"] = _safe_ratio(dist_sup, close)
        out[f"dist_to_resistance_pct_{w}"] = _safe_ratio(dist_res, close)

        # Breakout: cierra más allá del nivel previo (señal de ruptura).
        out[f"resistance_breakout_{w}"] = (close > resistance).astype(float)
        out[f"support_breakout_{w}"] = (close < support).astype(float)
        # Donde el nivel no existe aún (inicio de serie), no marcamos breakout.
        valid_level = support.notna() & resistance.notna()
        out.loc[~valid_level, f"resistance_breakout_{w}"] = np.nan
        out.loc[~valid_level, f"support_breakout_{w}"] = np.nan

        # Zona de rebote: cerca del nivel (dentro de proximity_pct).
        out[f"near_support_{w}"] = ((_safe_ratio(dist_sup.abs(), close)) <= proximity_pct).astype(float)
        out[f"near_resistance_{w}"] = ((_safe_ratio(dist_res.abs(), close)) <= proximity_pct).astype(float)
        out.loc[~valid_level, f"near_support_{w}"] = np.nan
        out.loc[~valid_level, f"near_resistance_{w}"] = np.nan

    return out


def add_pivot_features(
    df: pd.DataFrame,
    high_col: str = "high",
    low_col: str = "low",
    close_col: str = "close",
) -> pd.DataFrame:
    """Pivots clásicos (floor pivots) calculados con la barra PREVIA.

    P = (H_prev + L_prev + C_prev) / 3, R1 = 2P - L_prev, S1 = 2P - H_prev, etc.
    Al usar solo la barra anterior son estrictamente past-only.
    """
    out = df.copy()
    for col in (high_col, low_col, close_col):
        if col not in out.columns:
            return out

    high_prev = pd.to_numeric(out[high_col], errors="coerce").shift(1)
    low_prev = pd.to_numeric(out[low_col], errors="coerce").shift(1)
    close_prev = pd.to_numeric(out[close_col], errors="coerce").shift(1)
    close = pd.to_numeric(out[close_col], errors="coerce")

    pp = (high_prev + low_prev + close_prev) / 3.0
    r1 = 2 * pp - low_prev
    s1 = 2 * pp - high_prev
    r2 = pp + (high_prev - low_prev)
    s2 = pp - (high_prev - low_prev)

    out["pivot_pp"] = pp
    out["pivot_r1"] = r1
    out["pivot_s1"] = s1
    out["pivot_r2"] = r2
    out["pivot_s2"] = s2

    out["dist_to_pivot_pp"] = _safe_ratio(close - pp, close)
    out["dist_to_pivot_r1"] = _safe_ratio(r1 - close, close)
    out["dist_to_pivot_s1"] = _safe_ratio(close - s1, close)

    # Posición del cierre dentro del rango S1-R1 (0 = en S1, 1 = en R1).
    width = (r1 - s1).replace(0, np.nan)
    out["pivot_range_position"] = ((close - s1) / width).clip(0, 1)

    return out


def add_trend_structure_features(
    df: pd.DataFrame,
    window: int = 20,
    high_col: str = "high",
    low_col: str = "low",
    close_col: str = "close",
) -> pd.DataFrame:
    """Estructura de tendencia (higher highs / higher lows) sin leakage.

    Compara el máximo/mínimo de la ventana reciente con el de la ventana
    inmediatamente anterior (ambas en el pasado, vía shift). Señales:
    - HH/HL: máximos y mínimos crecientes -> estructura alcista.
    - LH/LL: máximos y mínimos decrecientes -> estructura bajista.
    """
    out = df.copy()
    if close_col not in out.columns:
        return out

    high = pd.to_numeric(out[high_col], errors="coerce") if high_col in out.columns else pd.to_numeric(out[close_col], errors="coerce")
    low = pd.to_numeric(out[low_col], errors="coerce") if low_col in out.columns else pd.to_numeric(out[close_col], errors="coerce")

    minp = max(5, window // 2)
    # Ventana reciente (excluye barra actual) y ventana previa a esa.
    recent_high = high.shift(1).rolling(window, min_periods=minp).max()
    recent_low = low.shift(1).rolling(window, min_periods=minp).min()
    prev_high = high.shift(1 + window).rolling(window, min_periods=minp).max()
    prev_low = low.shift(1 + window).rolling(window, min_periods=minp).min()

    hh = (recent_high > prev_high).astype(float)
    hl = (recent_low > prev_low).astype(float)
    lh = (recent_high < prev_high).astype(float)
    ll = (recent_low < prev_low).astype(float)

    valid = recent_high.notna() & prev_high.notna() & recent_low.notna() & prev_low.notna()
    for name, series in (("hh_20", hh), ("hl_20", hl), ("lh_20", lh), ("ll_20", ll)):
        series = series.where(valid, np.nan)
        out[name] = series

    out["trend_structure_up_20"] = ((out["hh_20"] == 1.0) & (out["hl_20"] == 1.0)).astype(float)
    out["trend_structure_down_20"] = ((out["lh_20"] == 1.0) & (out["ll_20"] == 1.0)).astype(float)
    # Donde no hay estructura válida, NaN (no falsear con 0).
    out.loc[~valid, "trend_structure_up_20"] = np.nan
    out.loc[~valid, "trend_structure_down_20"] = np.nan

    # Score compacto (-1 bajista, +1 alcista, 0 mixto) para modelos lineales/árboles.
    score = (out["hh_20"].fillna(0) + out["hl_20"].fillna(0) - out["lh_20"].fillna(0) - out["ll_20"].fillna(0)) / 2.0
    out["trend_structure_score_20"] = score.where(valid, np.nan)

    return out


def add_technical_analysis_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = SR_WINDOWS,
) -> pd.DataFrame:
    """Punto de entrada: añade S/R, pivots y estructura de tendencia."""
    out = add_support_resistance_features(df, windows=windows)
    out = add_pivot_features(out)
    out = add_trend_structure_features(out, window=20)
    return out
