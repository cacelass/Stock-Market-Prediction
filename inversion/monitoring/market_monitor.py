# DEPRECATED: market_monitor.py reads sports parquet columns (home_team, away_team, goals_home, goals_away).
# These column names come from the edgebet data pipeline. For stock market data,
# the pipeline needs to produce parquet files with stock-specific column names.
# DEPRECATED: market_monitor.py uses sports column names (home_team, away_team).
# Adapt for stock data: replace with asset_name, counterparty_name.
"""MODEL-054 — Monitor de CLV y de-vig para el pipeline AH de Edgebet.

Integra en produccion (no prototipo) las metricas de proceso validadas en
FORUM-001 (C2: de-vig + CLV) y la leccion transversal de la campana:
- Compara metodos de de-vig (multiplicative, additive, power, shin) sobre
  ``mkt_close``/``mkt_pinn`` de ``data/processed`` y fija el recomendado por liga.
- Trackea CLV por liga (apertura -> cierre del favorito a apertura),
  beat-close rate, margen medio (overround) y ECE (calibracion del mercado).
- Detecta lineas anomalas: overround alto (>12%) o movimientos open->close
  grandes (>3σ de la liga).
- Adjunta la probabilidad 1X2 del modelo (OOF calibrada en
  ``reports/oof_preds_*.parquet``, via ``align_oof_matches``) y mide el gap
  EV(modelo) -> CLV en el bloque aditivo ``model_ev_clv_gap``.

Fuentes verificadas en vivo (2026-09-24):
  * zakariae-boui/value-betting-scanner -> OK (+4.00% CLV, 224 paper bets;
    usa metodo POWER de-vig y favorito a apertura como proceso, igual que aqui).
  * alexandrosh8/sharp-ev-picks -> 404 (fuente del ticket NO verificable).
  * neeljshah/clvtrack            -> 404 (fuente del ticket NO verificable).
Se documenta la verificacion; la implementacion no depende de esos repos.

No cambia Makefile ni tasks.py ni los modelos: monitoriza artefactos ya
generados (desde CLV-005 tambien lee ``reports/oof_preds_*.parquet``; no
reentrena nada). Salida periodica a ``reports/market_monitor_YYYYMMDD.json``.

USO:
    uv run python -m inversion.monitoring.market_monitor                # 3 ligas
    uv run python -m inversion.monitoring.market_monitor --sectors laliga
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from typing import Iterable, Any, cast
import numpy as np
import pandas as pd

from inversion.backtest.eval_ah_calibration import align_oof_matches
from inversion.betting.ev_calculator import implied_prob_shin
from inversion.calibration.calibrate import expected_calibration_error
from inversion.utils.paths import DATA_PROCESSED, REPORTS_DIR

DEVIG_METHODS = ("multiplicative", "additive", "power", "shin")
DEFAULT_SECTORS = ("technology", "healthcare", "finance")
ALERT_MAX_OVERROUND = 0.12      # margen > 12% -> linea anomala
ALERT_MOVE_ZSCORE = 3.0         # movimiento open->close > 3σ de la liga
ALERT_TOP_N = 20                # maximo de alertas reportadas por liga
_RECOMMEND_EPS = 2e-4           # mejora minima de ECE para cambiar de shin

_OPEN_COLS = ("mkt_open_h", "mkt_open_d", "mkt_open_a")
_CLOSE_COLS = ("mkt_close_h", "mkt_close_d", "mkt_close_a")


# ── De-vig ──────────────────────────────────────────────────────────────────

def _as_matrix(odds: np.ndarray) -> np.ndarray:
    """Normaliza a matriz (n, 3) de cuotas decimales."""
    odds = np.asarray(odds, dtype=float)
    if odds.ndim == 1:
        odds = odds.reshape(1, -1)
    if odds.shape[1] != 3:
        raise ValueError(f"se esperan 3 cuotas por fila; got shape {odds.shape}")
    return odds


def _devig_multiplicative(odds: np.ndarray) -> np.ndarray:
    """Método multiplicativo (proporcional): p_i = (1/o_i) / Σ(1/o)."""
    inv = 1.0 / odds
    return cast(np.ndarray, inv / inv.sum(axis=1, keepdims=True))


def _devig_additive(odds: np.ndarray) -> np.ndarray:
    """Método aditivo: reparte el margen a partes iguales entre los 3 resultados."""
    inv = 1.0 / odds
    m = inv.sum(axis=1, keepdims=True) - 1.0
    p = inv - m / odds.shape[1]
    p = np.clip(p, 1e-9, None)
    return cast(np.ndarray, p / p.sum(axis=1, keepdims=True))


def _devig_power(odds: np.ndarray) -> np.ndarray:
    """Método power (zakariae-boui): k tal que Σ(1/o)^k = 1 (bisección)."""
    out = np.empty((odds.shape[0], odds.shape[1]))
    for i in range(odds.shape[0]):
        q = 1.0 / odds[i]
        lo, hi = 0.05, 5.0
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if np.sum(q ** mid) > 1.0:
                lo = mid       # necesita más k (suma decreciente en k)
            else:
                hi = mid
        k = 0.5 * (lo + hi)
        p = q ** k
        out[i] = p / p.sum()
    return out


def devig_variants(odds: np.ndarray) -> dict[str, np.ndarray]:
    """Todos los métodos de de-vig soportados, normalizados por fila."""
    odds = _as_matrix(odds)
    return {
        "multiplicative": _devig_multiplicative(odds),
        "additive": _devig_additive(odds),
        "power": _devig_power(odds),
        "shin": np.vstack([implied_prob_shin(row) for row in odds]),
    }


# ── Métricas ────────────────────────────────────────────────────────────────

def _classwise_ece(probs: np.ndarray, y: np.ndarray, n_bins: int = 20) -> float:
    """Classwise-ECE 1x2 (Walsh & Joshi 2024), espejo de la definición canónica."""
    eces = [
        expected_calibration_error((y == k).astype(float), probs[:, k], n_bins=n_bins)
        for k in range(probs.shape[1])
    ]
    return float(np.mean(eces)) if eces else 0.0


def _log_loss(probs: np.ndarray, y: np.ndarray) -> float:
    # clip inferior solo (evita log(0) = -inf); 1.0 queda intacto -> log(1)=0
    p = np.clip(probs, 1e-9, 1.0)
    return float(-np.mean(np.log(p[np.arange(len(y)), y])))


# Mapeo de columnas edgebet → stock market:
# home_team → asset_name, away_team → counterparty_name
# goals_home → return_actual, goals_away → return_expected
# result → signal (H/D/A → 1/0/-1)
# mkt_open_h/d/a → price_open_long/flat/short
# mkt_close_h/d/a → price_close_long/flat/short
# mkt_pinn_h/d/a → price_reference_long/flat/short

def _load_sector_df(sector: str) -> pd.DataFrame:
    """Carga data/processed/metrics_{sector}_features.parquet con columnas mínimas.

    Para datos de mercado accionarial, las columnas esperadas son:
    - date, asset_name, return_actual, return_expected
    - price_open_long, price_open_flat, price_open_short
    - price_close_long, price_close_flat, price_close_short
    - price_reference_long, price_reference_flat, price_reference_short
    """
    path = DATA_PROCESSED / f"metrics_{sector}_features.parquet"
    if not path.exists():
        raise FileNotFoundError(f"no existe data/processed para sector '{sector}': {path}")
    df = pd.read_parquet(path)
    # Soporte para columnas edgebet (legacy) y stock market (nuevas)
        # Edgebet: home_team, away_team, result, goals_home, goals_away
        # Stock: asset_name, counterparty, signal, return_actual, return_expected
    sports_cols = ("home_team", "away_team", "result", "goals_home", "goals_away")
    stock_cols = ("asset_name", "counterparty", "signal", "return_actual", "return_expected")

    keep = [
        c for c in (
            "date",
            *sports_cols,  # edgebet legacy
            *stock_cols,   # stock market
            "mkt_open_h", "mkt_open_d", "mkt_open_a",
            "mkt_close_h", "mkt_close_d", "mkt_close_a",
            "mkt_pinn_h", "mkt_pinn_d", "mkt_pinn_a",
        ) if c in df.columns
    ]
    df = df[keep].copy()
    # Mapear resultado: edgebet (H/D/A) o stock (signal 1/0/-1)
    if "result" in df.columns:
        df["y"] = df["result"].map({"H": 0, "D": 1, "A": 2}).astype(int)
    elif "signal" in df.columns:
        df["y"] = df["signal"].map({1: 0, 0: 1, -1: 2}).astype(int)
    elif "return_actual" in df.columns and "return_expected" in df.columns:
        df["y"] = np.select(
            [df.return_actual > df.return_expected, df.return_actual == df.return_expected], [0, 1], 2
        ).astype(int)
    else:
        df["y"] = 1  # default: draw
    odds_cols = ("mkt_open_h", "mkt_open_d", "mkt_open_a",
                 "mkt_close_h", "mkt_close_d", "mkt_close_a")
    missing = [c for c in odds_cols if c not in df.columns]
    if missing:
        raise ValueError(f"{sector}: faltan columnas de cuotas: {missing}")
    df = df.dropna(subset=list(odds_cols)).reset_index(drop=True)
    return df


# Columnas que ``_attach_model_probs`` anade al df del monitor y su origen en
# el parquet OOF (probabilidades 1X2 calibradas cross-fitted, ver
# ``train_clean`` -> ``export_oof_predictions``).
_MODEL_PROB_COLS = ("p_model_h", "p_model_d", "p_model_a")
_OOF_PROB_SRC = ("prob_home_cal", "prob_draw_cal", "prob_away_cal")


def _attach_model_probs(df: pd.DataFrame, sector: str) -> tuple[pd.DataFrame, int]:
    """Adjunta al df del monitor la probabilidad 1X2 del modelo (OOF).

    Lee ``reports/oof_preds_{sector}.parquet`` (predicciones OUT-OF-FOLD
    calibradas ``prob_*_cal``), lo empareja con ``df`` mediante
    ``align_oof_matches`` (mismo criterio por fecha y orden ``mkt_close_h``) y
    devuelve ``(df, n_model)`` con las columnas ``p_model_h``/``p_model_d``/
    ``p_model_a`` y ``n_model`` = filas con las tres probabilidades finitas.

    El mapeo de vuelta usa la clave ``(fecha normalizada, mkt_close_h)`` y
    reordena por bloques de fecha igual que ``align_oof_matches``. Limitacion
    heredada de esa funcion: si dos partidos de la misma fecha empatan en
    ``mkt_close_h``, el emparejamiento posicional puede cruzarlos (el agreement
    de resultado OOF vs partido medido es ~99.78 %); no se corrige aqui.

    Degradacion triple SIN excepcion (``n_model=0`` y ``p_model_*`` NaN):
    (a) no existe el parquet OOF de la liga, (b) al parquet le faltan las
    columnas ``prob_*_cal``, (c) la alineacion no devuelve ninguna fila.
    """
    out = df.reset_index(drop=True).copy()
    for col in _MODEL_PROB_COLS:
        out[col] = np.nan

    path = REPORTS_DIR / f"oof_preds_{sector}.parquet"
    if not path.exists():
        return out, 0
    try:
        oof = pd.read_parquet(path)
    except Exception:  # noqa: BLE001 - un OOF corrupto no debe tumbar el monitor
        return out, 0
    if not set(("date", *_OOF_PROB_SRC)).issubset(oof.columns):
        return out, 0

    aligned = align_oof_matches(oof, df)
    if len(aligned) == 0:
        return out, 0

    probs = aligned[list(_OOF_PROB_SRC)].to_numpy(dtype=float)
    aligned_dates = pd.to_datetime(aligned["date_o"]).dt.normalize()
    df_dates = pd.to_datetime(out["date"]).dt.normalize()

    pos = 0
    for day in sorted(set(aligned_dates)):
        block = out.index[df_dates == day]
        if len(block) == 0:
            continue
        # Mismo orden dentro de la fecha que align_oof_matches (sort_values de
        # mkt_close_h sobre las mismas filas y en el mismo orden original).
        block_sorted = out.loc[block, "mkt_close_h"].sort_values().index
        block_probs = probs[pos:pos + len(block_sorted)]
        pos += len(block_sorted)
        for j, col in enumerate(_MODEL_PROB_COLS):
            out.loc[block_sorted, col] = block_probs[:, j]

    n_model = int(
        np.isfinite(out[list(_MODEL_PROB_COLS)].to_numpy(dtype=float)).all(axis=1).sum()
    )
    return out, n_model


def _odds_vectors(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    open_odds = df[["mkt_open_h", "mkt_open_d", "mkt_open_a"]].values
    close_odds = df[["mkt_close_h", "mkt_close_d", "mkt_close_a"]].values
    inv = 1.0 / close_odds
    margin = inv.sum(axis=1) - 1.0
    return open_odds, close_odds, margin


def _metrics_from_df(df: pd.DataFrame, devig_method: str = "shin") -> dict[str, Any]:
    """CLV medio (favorito a apertura), beat-close, margen y ECE de una liga."""
    if len(df) == 0:
        # sin filas no hay métricas: valores neutros (evita el fallo de devig)
        return {
            "n": 0,
            "devig_method": devig_method,
            "clv_mean_pct": 0.0,
            "clv_median_pct": 0.0,
            "beat_close_pct": 0.0,
            "margin_mean_pct": 0.0,
            "ece": 0.0,
            "log_loss": 0.0,
        }
    y = df["y"].values
    open_odds, close_odds, margin = _odds_vectors(df)
    close_probs = devig_variants(close_odds)[devig_method]
    open_probs = devig_variants(open_odds)[devig_method]
    picks = open_probs.argmax(axis=1)
    idx = np.arange(len(df))
    clv = np.where(
        (open_odds[idx, picks] <= 1.0) | (close_odds[idx, picks] <= 1.0),
        0.0,
        open_odds[idx, picks] / close_odds[idx, picks] - 1.0,
    )
    return {
        "n": int(len(df)),
        "devig_method": devig_method,
        "clv_mean_pct": round(float(np.mean(clv)) * 100, 3),
        "clv_median_pct": round(float(np.median(clv)) * 100, 3),
        "beat_close_pct": round(float(np.mean(clv > 0)) * 100, 3),
        "margin_mean_pct": round(float(np.mean(margin)) * 100, 3),
        "ece": round(_classwise_ece(close_probs, y), 4),
        "log_loss": round(_log_loss(close_probs, y), 4),
    }


# Orden 0/1/2 = columnas mkt_*_h/_d/_a = y de result (H/D/A).
_SELECTION_LABELS = ("home", "draw", "away")


def selection_metrics(df: pd.DataFrame, devig_method: str = "shin") -> dict[str, Any]:
    """Desglose por selección del favorito a apertura y gap EV -> CLV.

    Definiciones (misma referencia y unidades para los términos del gap):

      p_fair_close = devig(mkt_close, devig_method)[pick]   (prob. justa de cierre)
      ev_open      = p_fair_close * mkt_open[pick]  - 1      (fracción de stake)
      ev_close     = p_fair_close * mkt_close[pick] - 1      (fracción de stake)
      ev_clv_gap   = mean(ev_open) - mean(ev_close)          (fracción de stake -> pp)

    ``pick`` = argmax de la probabilidad deviggeada de apertura (favorito a
    apertura); ``ev_open`` es el EV a apertura de esa selección y
    ``ev_open - ev_close`` es su CLV en las mismas unidades y referencia
    (versión aritmética del CLV fair-close primario de ``edgebet/betting/clv.py``).
    La segunda lectura ``ev_open_mean - clv_mean`` es la resta literal de EV
    menos CLV tal como los reporta el monitor (mezcla de unidades: fracción de
    stake menos fracción de cuota).

    NO reproduce el hallazgo de foro: allí el EV es de modelo sobre apuestas
    elegidas por el modelo, y el parquet del monitor no contiene probabilidad de
    modelo. Aquí el EV se deriva del propio mercado (``p_fair_close``), así que
    es una métrica de monitorización/consistencia del mercado, no una validación
    de rentabilidad del modelo.

    Entrada vacía -> estructura con ceros (n=0, 0.0), sin excepción.
    """
    if len(df) == 0:
        return {
            "by_selection": {
                label: {"n": 0, "clv_mean_pct": 0.0, "beat_close_pct": 0.0, "ev_open_pct": 0.0}
                for label in _SELECTION_LABELS
            },
            "ev_clv_gap": {
                "global_pct": 0.0,
                "global_vs_clv_pct": 0.0,
                "by_selection_pct": {label: 0.0 for label in _SELECTION_LABELS},
                "by_selection_vs_clv_pct": {label: 0.0 for label in _SELECTION_LABELS},
            },
        }

    open_odds, close_odds, _ = _odds_vectors(df)
    open_probs = devig_variants(open_odds)[devig_method]
    close_probs = devig_variants(close_odds)[devig_method]
    picks = open_probs.argmax(axis=1)
    idx = np.arange(len(df))
    open_pick = open_odds[idx, picks]
    close_pick = close_odds[idx, picks]
    p_fair_close = close_probs[idx, picks]
    ev_open = p_fair_close * open_pick - 1.0
    ev_close = p_fair_close * close_pick - 1.0
    clv = np.where(
        (open_pick <= 1.0) | (close_pick <= 1.0),
        0.0,
        open_pick / close_pick - 1.0,
    )
    ev_open_mean = float(np.mean(ev_open))
    ev_close_mean = float(np.mean(ev_close))
    clv_mean = float(np.mean(clv))

    by_selection: dict[str, dict[str, Any]] = {}
    gap_by_selection: dict[str, float] = {}
    gap_vs_clv_by_selection: dict[str, float] = {}
    for k, label in enumerate(_SELECTION_LABELS):
        mask = picks == k
        n = int(np.sum(mask))
        if n == 0:
            # selección sin favoritos a apertura: ceros exactos, nunca NaN/None
            by_selection[label] = {
                "n": 0, "clv_mean_pct": 0.0, "beat_close_pct": 0.0, "ev_open_pct": 0.0,
            }
            gap_by_selection[label] = 0.0
            gap_vs_clv_by_selection[label] = 0.0
            continue
        clv_k = clv[mask]
        ev_open_k = float(np.mean(ev_open[mask]))
        ev_close_k = float(np.mean(ev_close[mask]))
        by_selection[label] = {
            "n": n,
            "clv_mean_pct": round(float(np.mean(clv_k)) * 100, 3),
            "beat_close_pct": round(float(np.mean(clv_k > 0)) * 100, 3),
            "ev_open_pct": round(ev_open_k * 100, 3),
        }
        gap_by_selection[label] = round((ev_open_k - ev_close_k) * 100, 3)
        gap_vs_clv_by_selection[label] = round((ev_open_k - float(np.mean(clv_k))) * 100, 3)

    return {
        "by_selection": by_selection,
        "ev_clv_gap": {
            "global_pct": round((ev_open_mean - ev_close_mean) * 100, 3),
            "global_vs_clv_pct": round((ev_open_mean - clv_mean) * 100, 3),
            "by_selection_pct": gap_by_selection,
            "by_selection_vs_clv_pct": gap_vs_clv_by_selection,
        },
    }


def model_ev_clv_gap(df: pd.DataFrame) -> dict[str, Any]:
    """Gap EV(modelo) -> CLV usando la probabilidad OOF del modelo.

    A diferencia de ``selection_metrics`` (cuyo EV usa la probabilidad justa
    del propio mercado, ``p_fair_close``), aqui el pick y la probabilidad
    salen del modelo:

      pick      = argmax(p_model_h, p_model_d, p_model_a)   (0/1/2 = H/D/A)
      ev_open   = p_model[pick] * mkt_open[pick]  - 1        (fraccion de stake)
      ev_close  = p_model[pick] * mkt_close[pick] - 1        (fraccion de stake)
      clv       = mkt_open[pick] / mkt_close[pick] - 1        (guard <=1.0 -> 0)
      gap       = mean(ev_open) - mean(ev_close)              (en pp)
      ev_real   = (y == pick) * mkt_open[pick] - 1            (retorno realizado:
                  gana -> odd-1, pierde -> -1)

    Se calcula SOLO sobre las filas con ``p_model_*`` finitas (adjuntadas por
    ``_attach_model_probs``); ``n_model`` es ese subconjunto y puede ser menor
    que ``n`` (la OOF no cubre todas las filas con cuotas).

    NO reproduce el hallazgo de foro (``reports/research_bss_improvement.md``):
    aquel filtra apuestas de valor por umbral de EV sobre 47 ligas, mientras que
    aqui es un ``argmax`` sobre todo el universo de la liga. Ademas en estos
    datos el cierre se mueve a favor del pick (``ev_close > ev_open``), asi que
    el gap sale negativo con el signo opuesto al del foro. Es una metrica de
    monitorizacion del modelo, no una validacion de rentabilidad.

    Sin filas de modelo -> ``n_model=0`` y todos los ``*_pct`` a ``0.0`` (nunca
    NaN/None), sin excepcion.
    """
    empty = {
        "n_model": 0,
        "pick_def": "argmax(p_model)",
        "ev_open_pct": 0.0,
        "ev_close_pct": 0.0,
        "clv_pct": 0.0,
        "gap_pct": 0.0,
        "ev_real_pct": 0.0,
    }
    required = (*_MODEL_PROB_COLS, "y", *_OPEN_COLS, *_CLOSE_COLS)
    if any(col not in df.columns for col in required) or len(df) == 0:
        return empty

    p_model = df[list(_MODEL_PROB_COLS)].to_numpy(dtype=float)
    finite = np.isfinite(p_model).all(axis=1)
    if not finite.any():
        return empty
    p_model = p_model[finite]
    sub = df.iloc[np.flatnonzero(finite)]

    idx = np.arange(len(p_model))
    picks = p_model.argmax(axis=1)
    open_odds = sub[list(_OPEN_COLS)].to_numpy(dtype=float)
    close_odds = sub[list(_CLOSE_COLS)].to_numpy(dtype=float)
    y = sub["y"].to_numpy()

    p_pick = p_model[idx, picks]
    open_pick = open_odds[idx, picks]
    close_pick = close_odds[idx, picks]
    ev_open = p_pick * open_pick - 1.0
    ev_close = p_pick * close_pick - 1.0
    clv = np.where(
        (open_pick <= 1.0) | (close_pick <= 1.0),
        0.0,
        open_pick / close_pick - 1.0,
    )
    ev_real = (y == picks).astype(float) * open_pick - 1.0

    ev_open_mean = float(np.mean(ev_open))
    ev_close_mean = float(np.mean(ev_close))
    return {
        "n_model": int(len(p_model)),
        "pick_def": "argmax(p_model)",
        "ev_open_pct": round(ev_open_mean * 100, 3),
        "ev_close_pct": round(ev_close_mean * 100, 3),
        "clv_pct": round(float(np.mean(clv)) * 100, 3),
        "gap_pct": round((ev_open_mean - ev_close_mean) * 100, 3),
        "ev_real_pct": round(float(np.mean(ev_real)) * 100, 3),
    }


def devig_comparison(df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Compara métodos de de-vig sobre las probs de cierre vs resultado."""
    y = df["y"].values
    close_odds = df[["mkt_close_h", "mkt_close_d", "mkt_close_a"]].values
    comp: dict[str, dict[str, Any]] = {}
    for method in DEVIG_METHODS:
        probs = devig_variants(close_odds)[method]
        comp[method] = {
            "log_loss": round(_log_loss(probs, y), 4),
            "ece": round(_classwise_ece(probs, y), 4),
        }
    return comp


def _pick_recommended(comparison: dict[str, dict[str, Any]], default: str = "shin") -> str:
    """Recomienda el método con mejor ECE; conserva shin salvo mejora robusta.

    shin es el default de produccion (backward-compatible con fair_prob_odds de
    edgebet.betting.ev_calculator). Solo se cambia si otro método gana por más
    de ``_RECOMMEND_EPS`` en ECE (ruido de muestreo), con log-loss como
    desempate.
    """
    best = sorted(comparison, key=lambda m: (comparison[m]["ece"], comparison[m]["log_loss"]))[0]
    if best == default:
        return default
    if comparison[best]["ece"] < comparison[default]["ece"] - _RECOMMEND_EPS:
        return best
    return default


# ── Alertas de líneas anómalas ──────────────────────────────────────────────

def anomalous_line_alerts(
    df: pd.DataFrame,
    max_overround: float = ALERT_MAX_OVERROUND,
    zscore: float = ALERT_MOVE_ZSCORE,
    top_n: int = ALERT_TOP_N,
) -> list[dict[str, Any]]:
    """Líneas anómalas: margen de cierre alto o movimiento open->close grande."""
    open_prob = devig_variants(df[["mkt_open_h", "mkt_open_d", "mkt_open_a"]].values)["multiplicative"]
    close_prob = devig_variants(df[["mkt_close_h", "mkt_close_d", "mkt_close_a"]].values)["multiplicative"]
    move = np.abs(open_prob - close_prob).max(axis=1)
    mu, sd = float(move.mean()), float(move.std())
    inv = 1.0 / df[["mkt_close_h", "mkt_close_d", "mkt_close_a"]].values
    margin = inv.sum(axis=1) - 1.0

    alerts: list[dict[str, Any]] = []
    for i in range(len(df)):
        day = str(df["date"].iloc[i])[:10]
        # Soporte para edgebet (home_team/away_team) y stock (asset_name)
        team_col = 'asset_name' if 'asset_name' in df.columns else 'home_team'
        counter_col = 'counterparty' if 'counterparty' in df.columns else 'away_team'
        teams = f"{df[team_col].iloc[i]} vs {df[counter_col].iloc[i]}"
        if margin[i] > max_overround:
            alerts.append({
                "type": "high_margin", "date": day, "teams": teams,
                "value_pct": round(float(margin[i]) * 100, 2),
                "threshold_pct": round(max_overround * 100, 2),
            })
        if sd > 0 and (move[i] - mu) / sd > zscore:
            alerts.append({
                "type": "large_move", "date": day, "teams": teams,
                "value": round(float(move[i]), 3), "zscore": round(float((move[i] - mu) / sd), 1),
                "threshold_z": zscore,
            })
    alerts.sort(key=lambda a: (a.get("value_pct", 0.0) / 100.0 if "value_pct" in a else abs(a.get("value", 0.0))), reverse=True)
    return alerts[:top_n]


# ── Por liga y reporte ──────────────────────────────────────────────────────

def sector_metrics(sector: str, devig_method: str = "shin") -> dict[str, Any]:
    """Métricas completas de una liga: devig comparado, CLV, alertas."""
    df = _load_sector_df(sector)
    df, _ = _attach_model_probs(df, sector)
    comparison = devig_comparison(df)
    recommended = _pick_recommended(comparison)
    alerts = anomalous_line_alerts(df, top_n=ALERT_TOP_N)
    metrics = _metrics_from_df(df, recommended)
    metrics.update(selection_metrics(df, recommended))
    metrics["model_ev_clv_gap"] = model_ev_clv_gap(df)
    pinn_metrics: dict[str, Any] = {}
    pinn_cols = [c for c in ("mkt_pinn_h", "mkt_pinn_d", "mkt_pinn_a") if c in df.columns]
    if len(pinn_cols) == 3:
        pinn_df = df.dropna(subset=pinn_cols)
        if len(pinn_df):
            pinn_metrics = _metrics_from_df(pinn_df, recommended)
    return {
        "sector": sector,
        "n": int(len(df)),
        "metrics": metrics,
        "devig_comparison": comparison,
        "recommended_devig": recommended,
        "pinn_subset": pinn_metrics,
        "alerts": alerts,
        "alerts_n": len(alerts),
    }


def _print_summary(payload: dict[str, Any]) -> None:
    for sector, data in payload["sectors"].items():
        m = data["metrics"]
        print(
            f"[{sector}] n={m['n']} | CLV={m['clv_mean_pct']}% "
            f"median={m['clv_median_pct']}% beat={m['beat_close_pct']}% | "
            f"margin={m['margin_mean_pct']}% | ECE={m['ece']} ll={m['log_loss']} | "
            f"devig={data['recommended_devig']} | alertas={data['alerts_n']}"
        )
        by_sel = m.get("by_selection", {})
        gap = m.get("ev_clv_gap", {})
        if by_sel:
            sel_txt = " ".join(
                f"{lbl}:n={v['n']},clv={v['clv_mean_pct']}%,ev={v['ev_open_pct']}%"
                for lbl, v in by_sel.items()
            )
            print(f"    seleccion[ {sel_txt} ] gap_global={gap.get('global_pct')}%")
        model_gap = m.get("model_ev_clv_gap", {})
        if model_gap:
            print(
                f"    modelo[n={model_gap.get('n_model')}] "
                f"ev_open={model_gap.get('ev_open_pct')}% "
                f"ev_close={model_gap.get('ev_close_pct')}% "
                f"clv={model_gap.get('clv_pct')}% gap={model_gap.get('gap_pct')}%"
            )
        for a in data["alerts"][:5]:
            val = a.get("value_pct", a.get("value"))
            print(f"    ! {a['type']} {a['date']} {a['teams']} value={val}")


def build_report(sectors: Iterable[str] = DEFAULT_SECTORS) -> dict[str, Any]:
    """Genera reports/market_monitor_YYYYMMDD.json y resumen en consola."""
    payload = {
        "report": "market_monitor",
        "generated": date.today().isoformat(),
        "sectors": {sector: sector_metrics(sector) for sector in sectors},
    }
    out_path = REPORTS_DIR / f"market_monitor_{date.today().isoformat()}.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    _print_summary(payload)
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Monitor CLV/de-vig por liga -> reports/")
    parser.add_argument(
        "--sectors", default=",".join(DEFAULT_SECTORS),
        help="ligas separadas por coma (default: premier,laliga,seriea)",
    )
    args = parser.parse_args(argv)
    sectors = [lg.strip() for lg in args.sectors.split(",") if lg.strip()]
    build_report(sectors)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
