"""
edgebet/backtest/walk_forward_backtest.py — v0.5.39

Walk-forward backtest reproducible (WF-001).

Flujo por temporada:
  1. build_features()
  2. StackedModel.fit()  →  xi + ZoneRhoEM + LGB + blend + T + edge + kelly
  3. predict_proba() + scan()
  4. Métricas: Δopen, Δclose, CLV, yield, K-ROI, zone breakdown

Fuente de datos: data/processed/matches_{liga}.parquet (schema del data
contract: season/date/home_team/goals_home/mkt_pinn_*/mkt_close_*). NO usa
/tmp ni all_leagues.parquet. La cuota de ENTRADA de cada apuesta es la de
APERTURA Pinnacle (mkt_pinn_*, via model.scan); el CLV se mide contra el
cierre (mkt_close_*). Orden temporal estricto (expanding window por
temporada, TimeSeriesSplit en el LGB).

Uso:
  uv run python edgebet/backtest/walk_forward_backtest.py --league laliga --fast
  uv run python edgebet/backtest/walk_forward_backtest.py --league laliga --trials 500
  uv run python tasks.py walk-forward --leagues laliga --fast
"""
from __future__ import annotations
import argparse
import json
import math
import sys
import time
import warnings
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

from inversion.models.pinnacle_beater import (
    build_features, StackedModel, LABEL_MAP,
    _brier, _devig, _devig_close, assign_zones)
from inversion.calibration.calibrate import expected_calibration_error
from inversion.backtest.uncertainty import variance_score
from inversion.utils.paths import REPORTS_DIR as _REPORTS

START_BK = 1000.0

# BACKTEST-001: imports para el motor riguroso
import logging
from dataclasses import dataclass
from datetime import datetime, timezone

# Mapeo schema data contract (make_dataset.py) → schema legacy del pipeline.
# El parquet procesado usa minúsculas (season/date/home_team/goals_home) y
# build_features/StackedModel/DixonColes esperan Season/Date/HomeTeam/FTHG.
SCHEMA_MAP = {
    "season": "Season", "date": "Date", "home_team": "HomeTeam",
    "away_team": "AwayTeam", "goals_home": "FTHG", "goals_away": "FTAG",
}

# Cuotas de CIERRE Pinnacle — solo para CLV. La cuota de ENTRADA es apertura
# (mkt_pinn_*, usada por model.scan).
CLOSE_COLS = {"H": "mkt_close_h", "D": "mkt_close_d", "A": "mkt_close_a"}


# ---------------------------------------------------------------------------
# Draw-transfer asimétrico (CALIB-002)
# ---------------------------------------------------------------------------

def draw_transfer(probs: np.ndarray, alpha: float) -> np.ndarray:
    """Redistribuye probabilidad de empate al favorito (asimétrico, CALIB-002).

    Fórmula exacta (un solo parámetro ``alpha`` ∈ [0,1] por liga):

      1. Normalizar cada fila de ``probs`` a suma 1.
      2. ``ph, pd, pa = probs[:,0], probs[:,1], probs[:,2]``
      3. ``base = min(ph, pa)``          — draw “estructural” de un partido
         equilibrado: el empate no puede ser mucho más probable que el
         resultado del perdedor.
      4. ``exceso = max(pd − base, 0)``  — masa de empate inflada (nunca
         se crea draw ex nihilo).
      5. ``delta = alpha · exceso``       — fracción del exceso movida.
         ``pd_new = pd − delta``
      6. Reparto ASIMÉTRICO del draw movido entre favorito y no-favorito::

           fav_share = (1 + alpha) / 2   # favorito (mayor prob)
           und_share = (1 − alpha) / 2   # no-favorito (menor prob)

         Si ``ph >= pa`` (home-fav)::

           ``ph_new = ph + delta · fav_share``
           ``pa_new = pa + delta · und_share``

         Si ``pa >  ph`` (away-fav)::

           ``pa_new = pa + delta · fav_share``
           ``ph_new = ph + delta · und_share``

      7. Renormalizar cada fila a 1.

    **Casos límite verificables**:

      * ``alpha = 0``  → ``delta = 0``  → no-op (probs devueltas ≡ originales).
      * ``alpha = 1``  → ``fav_share = 1, und_share = 0`` → todo el exceso de
        empate va al favorito (nada al no-favorito).
      * ``alpha = 0.5``→ ``fav_share = 0.75, und_share = 0.25`` → fav recibe
        3× más que unfav (asimetría confirmada).

    **Propiedades**:

      * Filas siguen sumando 1 (distribución de probabilidad válida).
      * ``ph_new >= ph``, ``pa_new >= pa``, ``pd_new <= pd`` (el empate solo
        pierde masa, nunca gana).
      * Simetría home/away: intercambiar las columnas produce la salida
        simétrica (con el ``base = min(ph,pa)`` simétrico).

    Fuentes: Wheatcroft & Sienkiewicz 2021 (calibration blending supera a
    Platt); qnicondavid/world-cup-predictor (held-out 0.5506→0.5441 Brier).

    Parameters
    ----------
    probs : array-like (n, 3) — probabilidades (ph, pd, pa) por partido.
    alpha : float ∈ [0, 1] — intensidad del transfer (0 = sin efecto).

    Returns
    -------
    np.ndarray (n, 3) — probabilidades corregidas.
    """
    probs = np.asarray(probs, dtype=float)
    if probs.ndim != 2 or probs.shape[1] != 3:
        raise ValueError("probs debe ser (n,3) con columnas (home, draw, away)")
    if not (0.0 <= alpha <= 1.0):
        raise ValueError("alpha debe estar en [0, 1]")
    out = probs.copy()
    s = out.sum(axis=1, keepdims=True)
    s[s == 0] = 1.0
    out = out / s
    ph, pd, pa = out[:, 0], out[:, 1], out[:, 2]
    # 3. draw estructural: el empate no puede superar la prob. del perdedor
    base = np.minimum(ph, pa)
    # 4. exceso de draw inflado
    exceso = np.maximum(pd - base, 0.0)
    # 5. cantidad movida
    delta = alpha * exceso
    pd_new = pd - delta
    # 6. reparto asimétrico: favorito recibe más
    home_fav = ph >= pa
    fav_share = (1.0 + alpha) / 2.0
    und_share = (1.0 - alpha) / 2.0
    ph_new = ph + delta * np.where(home_fav, fav_share, und_share)
    pa_new = pa + delta * np.where(home_fav, und_share, fav_share)
    # 7. renormalizar
    out2 = np.column_stack([ph_new, pd_new, pa_new])
    out2 /= out2.sum(axis=1, keepdims=True)
    return out2


def _pin_valid_rows(te_all: pd.DataFrame) -> pd.DataFrame:
    """Filtra filas con cuota Pinnacle de apertura válida (no NaN, > 0)."""
    pin_cols = ["mkt_pinn_h", "mkt_pinn_d", "mkt_pinn_a"]
    if all(c in te_all.columns for c in pin_cols):
        pin_ok = (te_all[pin_cols].notna() & (te_all[pin_cols] > 0)).all(axis=1)
        return te_all[pin_ok].copy()
    return te_all.copy()


def _apply_temporal_embargo(
    train: pd.DataFrame,
    test: pd.DataFrame,
    embargo_days: int,
) -> tuple[pd.DataFrame, int]:
    """Purga del train las filas cercanas al inicio del periodo de test."""
    if embargo_days < 0:
        raise ValueError("embargo_days debe ser >= 0")
    if embargo_days == 0 or train.empty or test.empty:
        return train.copy(), 0
    train_dates = pd.to_datetime(train["Date"])
    test_start = pd.to_datetime(test["Date"]).min()
    cutoff = test_start - pd.Timedelta(days=embargo_days)
    keep = train_dates < cutoff
    purged = int((~keep).sum())
    return train.loc[keep].copy(), purged


def _load_data(leagues: list[str] | None = None, data_dir: str = "data/processed") -> pd.DataFrame:
    """Carga los parquet por liga de data/processed y los concatena.

    - Sin dependencia de /tmp ni de all_leagues.parquet.
    - Mapea el schema actual (minúsculas) al schema legacy que espera el
      pipeline (Season/Date/HomeTeam/FTHG/FTAG + mkt_pinn_*/mkt_close_*).
    - Ordena por Date: orden temporal estricto para el expanding window.
    """
    processed = Path(data_dir)
    files = sorted(processed.glob("matches_*.parquet"))
    files = [f for f in files if not f.name.endswith("_features.parquet")]
    if not files:
        raise FileNotFoundError(
            f"No hay matches_*.parquet en {processed}. Ejecuta make data.")
    frames = []
    for f in files:
        df = pd.read_parquet(f)
        if "competition" in df.columns and leagues and df["competition"].iloc[0] not in leagues:
            continue
        frames.append(df)
    if not frames:
        raise ValueError(f"No se encontraron partidos para las ligas: {leagues}")
    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={k: v for k, v in SCHEMA_MAP.items() if k in df.columns})
    missing = [c for c in SCHEMA_MAP.values() if c not in df.columns]
    if missing:
        raise ValueError(f"Columnas requeridas ausentes en el parquet: {missing}")
    if "FTR" not in df.columns:
        raise ValueError("Falta columna FTR en el parquet procesado.")
    df["Date"] = pd.to_datetime(df["Date"])
    return df.sort_values("Date").reset_index(drop=True)


def _discover_leagues(data_dir: str = "data/processed") -> list[str]:
    """Lista las ligas disponibles en data/processed/matches_*.parquet.

    Usa la columna ``competition`` del parquet si existe; si no, el nombre
    del fichero (matches_laliga.parquet → ``laliga``). Ignora los parquet de
    features (matches_*_features.parquet) igual que ``_load_data``.
    """
    processed = Path(data_dir)
    leagues: list[str] = []
    for f in sorted(processed.glob("matches_*.parquet")):
        if f.name.endswith("_features.parquet"):
            continue
        try:
            meta = pd.read_parquet(f, columns=["competition"])
            lg = str(meta["competition"].iloc[0]) if len(meta) else ""
        except Exception:
            lg = ""
        if not lg:
            lg = f.stem.removeprefix("matches_")
        if lg not in leagues:
            leagues.append(lg)
    return leagues


def _classwise_ece(probs: np.ndarray, y: np.ndarray, n_bins: int = 20) -> float:
    """Classwise-ECE para clasificación 1x2 de 3 clases (Walsh & Joshi 2024).

    ISSUE-009: usa expected_calibration_error(n_bins=20) que incluye 1.0
    en el último bin. Promedia el ECE estándar por clase — el mismo estadístico
    que calibration.calibrate.classwise_expected_calibration_error pero
    generalizado a probabilidades multiclase (n, 3). Menor = mejor calibración.
    """
    n_classes = probs.shape[1]
    eces = []
    for k in range(n_classes):
        pk = probs[:, k]
        yk = (y == k).astype(float)
        eces.append(expected_calibration_error(yk, pk, n_bins=n_bins))
    return float(np.mean(eces)) if eces else 0.0


def diebold_mariano_test(e1: np.ndarray, e2: np.ndarray, h: int = 1) -> tuple[float, float]:
    """Diebold-Mariano robustecido con corrección Newey-West (LIT-013).

    ISSUE-011: robustecido — se corrigen los siguientes problemas:
      1. Número de lags Newey-West: usar min(h-1, n-1) con truncamiento
         automático si la serie es demasiado corta.
      2. Varianza negativa: forzar var >= 0 antes de calcular DM.
      3. Varianza cero: devolver (nan, nan) si no hay variación en d.
      4. Mínimo de n: aumentar de 10 a 30 para que la corrección Newey-West
         tenga sentido estadístico.

    Compara dos series de error por observación (p.ej. Brier por partido) bajo
    pérdida cuadrática: ``d = e1**2 - e2**2``. Estadístico
    ``DM = mean(d) / sqrt(var/n)``; DM < 0 → e1 (modelo) tiene menor pérdida
    que e2 (mercado); DM > 0 → e1 peor. La varianza de largo plazo usa la
    corrección Newey-West para h > 1. p-valor bilateral con cola normal:
    ``p = erfc(|DM| / sqrt(2))``.

    Parameters
    ----------
    e1, e2 : arrays 1d de error por observación.
    h : horizonte de predicción para la corrección Newey-West (default 1).

    Returns
    -------
    (dm_stat, p_value) : floats. (nan, nan) si n < 30 o varianza no finita.
    """
    e1 = np.asarray(e1, dtype=float)
    e2 = np.asarray(e2, dtype=float)
    n = len(e1)
    if n < 30:
        return float("nan"), float("nan")
    d = e1 ** 2 - e2 ** 2
    d_mean = float(d.mean())
    if np.isnan(d_mean):
        return float("nan"), float("nan")
    d_centered = d - d_mean
    # Varianza contemporánea
    var = float(np.mean(d_centered ** 2))
    # Corrección Newey-West para autocorrelación
    # Número de lags: min(h-1, n-1), pero al menos 1 si h > 1
    max_lags = min(h - 1, n - 1) if h > 1 else 0
    for k in range(1, max_lags + 1):
        gamma_k = float(np.mean(d_centered[:-k] * d_centered[k:]))
        # Balanced Newey-West weights
        weight = 1.0 - k / (max_lags + 1) if max_lags > 0 else 1.0
        var += 2.0 * weight * gamma_k
    # Forzar varianza no negativa
    var = max(var, 0.0)
    if var <= 0:
        # Sin variación en las diferencias — no hay información para DM
        return float("nan"), float("nan")
    dm_stat = float(d_mean / np.sqrt(var / n))
    p_value = float(math.erfc(abs(dm_stat) / math.sqrt(2)))
    return dm_stat, p_value


def _build_season_result(test_season, league, te, probs, m, bets, zone_results, elapsed,
                         draw_alpha, variance_gate, variance_threshold,
                         n_rejected_variance, embargo_days, n_purged_embargo, model):
    """Construye el dict de salida del backtest de temporada."""
    (
        bm, bm_t, bpo, bpc, d_o, d_c, d_o_t, d_c_t,
        dm_open, dm_p_open, dm_open_t, dm_p_open_t,
        dm_close, dm_p_close, dm_close_t, dm_p_close_t,
        acc, ece, bss_open, bss_close, acc_t, ece_t, bss_open_t, bss_close_t,
        close_ok, y_onehot,
    ) = m
    bets_df, nb, clvs, yields, bk, bk_hist, clv, yld, kroi, bet_returns = bets
    from inversion.betting.clv import bootstrap_ci as _bootstrap_ci

    brier_errors = ((probs - y_onehot) ** 2).sum(axis=1)
    boot_brier = _bootstrap_ci(brier_errors, metric="mean", n_boot=10_000,
                               confidence=0.95, seed=42)

    return dict(
        season=test_season, league=league,
        brier_model=round(bm,5), brier_pin_open=round(bpo,5), brier_pin_close=round(bpc,5),
        bss_open=round(bss_open, 4) if np.isfinite(bss_open) else None,
        bss_close=round(bss_close, 4) if np.isfinite(bss_close) else None,
        accuracy=round(acc, 4), ece=round(ece, 4),
        delta_open=round(d_o,5), delta_close=round(d_c,5),
        wins_open=bool(d_o<0), wins_close=bool(d_c<0),
        dm_open=round(dm_open, 4), dm_p_open=round(dm_p_open, 4),
        dm_close=round(dm_close, 4), dm_p_close=round(dm_p_close, 4),
        # ISSUE-013: IC bootstrap para Brier
        brier_bootstrap_ci={
            "point_estimate": round(boot_brier["point_estimate"], 5),
            "ci_95_lo":       round(boot_brier["ci_lo"], 5),
            "ci_95_hi":       round(boot_brier["ci_hi"], 5),
            "ci_width":       round(boot_brier["ci_width"], 5),
            "n_boot":         boot_brier["n_boot"],
        },
        n_bets=nb, bet_rate=round(nb/len(te),3),
        n_test=int(len(te)),
        mean_clv=round(clv,4), yield_pct=round(yld*100,2),
        kelly_roi_pct=round(kroi*100,2), bk_final=round(bk,2),
        opt_xi=round(model.dc_xi_,5), opt_T=round(model.T_,3),
        opt_edge=round(model.min_edge_,4), opt_kf=round(model.kelly_frac_,3),
        blend_w=model.blend_w_.round(3).tolist(),
        rho_by_zone=model.zro_.rho_by_zone_,
        zone_results=zone_results,
        drift=round((bk-START_BK)/START_BK,4),
        bet_returns=bet_returns,
        elapsed=round(elapsed,1),
        # CALIB-002: métricas del draw-transfer (baseline vs transfer)
        draw_alpha=round(draw_alpha, 4),
        # CALIB-004: gate por varianza entre miembros (opt-in, default off)
        variance_gate=bool(variance_gate),
        variance_threshold=(
            round(float(variance_threshold), 6)
            if variance_threshold is not None else None),
        n_rejected_variance=int(n_rejected_variance),
        embargo_days=int(embargo_days),
        n_purged_embargo=int(n_purged_embargo),
        brier_model_transfer=round(bm_t,5),
        bss_open_transfer=round(bss_open_t, 4) if np.isfinite(bss_open_t) else None,
        bss_close_transfer=round(bss_close_t, 4) if np.isfinite(bss_close_t) else None,
        accuracy_transfer=round(acc_t, 4), ece_transfer=round(ece_t, 4),
        delta_open_transfer=round(d_o_t,5), delta_close_transfer=round(d_c_t,5),
        wins_open_transfer=bool(d_o_t<0), wins_close_transfer=bool(d_c_t<0),
        dm_open_transfer=round(dm_open_t, 4), dm_p_open_transfer=round(dm_p_open_t, 4),
        dm_close_transfer=round(dm_close_t, 4), dm_p_close_transfer=round(dm_p_close_t, 4),
    )


def _prepare_season_universe(df, train_seasons, test_season, embargo_days: int):
    """Construye features y separa train/test con embargo temporal."""
    full=build_features(pd.concat(
        [df[df.Season.isin(train_seasons)], df[df.Season==test_season]],
        ignore_index=True))
    tr=full[full.Season.isin(train_seasons)].copy()
    # Universo de métricas: partidos con cuota Pinnacle de APERTURA válida —
    # el mismo universo que model.scan() (descarta cuotas NaN/0). Evita que
    # filas sin mkt_pinn_* propaguen NaN a Brier/CLV.
    te_all=full[full.Season==test_season].copy()
    tr, n_purged_embargo = _apply_temporal_embargo(tr, te_all, embargo_days)
    if n_purged_embargo:
        print(f"  [embargo] {n_purged_embargo} filas purgadas "
              f"({embargo_days} días antes de {test_season})")
    if tr.empty:
        raise ValueError(
            f"{test_season}: el embargo de {embargo_days} días purgó todo el train"
        )
    te=_pin_valid_rows(te_all)
    y=te["FTR"].map(LABEL_MAP).values

    # Guard (LIT-013): temporada en curso con 0 partidos de cuota valida
    # (p.ej. 2627 recien empezada) -> te vacio; sin esto predict_proba
    # crashea con "Input data must be 2 dimensional and non empty".
    if len(te) == 0 or len(y) == 0:
        print(f"  TEST {test_season}: sin partidos validos (n={len(te_all)}) -> skip")
        return tr, None, te_all, y, n_purged_embargo

    return tr, te, te_all, y, n_purged_embargo


def _fit_predict_season(model, tr, te, y, variance_gate: bool,
                        variance_threshold, draw_alpha: float, test_season: str):
    """Ajusta el modelo, aplica el gate de varianza y predice el test."""
    n_rejected_variance = 0
    if variance_gate and variance_threshold is not None:
        # CALIB-004 (opt-in): gate por varianza entre miembros del ensemble.
        # lp/dp son probs EX-ANTE (GBM y Poisson) — nunca cuota de cierre, sin
        # leakage temporal. Rechaza partidos con variance_score >= umbral
        # ANTES de métricas/scan/CLV (u(X) = disparidad entre miembros,
        # Johansson 2024: mejor estimador de dificultad para reject option).
        lp, dp, probs = model.predict_members(te)
        vscore = variance_score(lp, dp)
        keep = vscore < variance_threshold
        n_rejected_variance = int((~keep).sum())
        te = te[keep].reset_index(drop=True)
        y = y[keep]
        probs = probs[keep]
        if n_rejected_variance:
            print(f"  [CALIB-004] variance gate: {n_rejected_variance}/{len(vscore)} "
                  f"partidos rechazados (variance_score>={variance_threshold:.4f})")
        if len(te) == 0 or len(y) == 0:
            print(f"  TEST {test_season}: variance gate rechaza todo el test -> skip")
            return None, None, None, None, n_rejected_variance
    else:
        if variance_gate:
            print("  [CALIB-004] variance_gate=True sin variance_threshold -> no-op")
        probs = model.predict_proba(te)
    probs_t = draw_transfer(probs, draw_alpha)
    return te, y, probs, probs_t, n_rejected_variance


def _season_metrics(te, y, probs, probs_t):
    """Calcula Brier, skill scores, Diebold-Mariano y calibración."""
    bm=_brier(probs,y)
    bm_t=_brier(probs_t,y)
    bpo=_brier(_devig(te),y)   if "mkt_pinn_h"  in te.columns else np.nan
    close_cols=["mkt_close_h","mkt_close_d","mkt_close_a"]
    if "mkt_close_h" in te.columns:
        close_ok=(te[close_cols].notna() & (te[close_cols]>0)).all(axis=1)
        bpc=_brier(_devig_close(te[close_ok]), y[close_ok]) if close_ok.any() else np.nan
    else:
        bpc=np.nan
    d_o = bm - bpo
    d_c = bm - bpc
    d_o_t = bm_t - bpo
    d_c_t = bm_t - bpc

    # DM-001 (LIT-013) — Diebold-Mariano del Brier por partido frente al
    # mercado Pinnacle (apertura y cierre). DM < 0 y p < 0.05 → el modelo
    # supera significativamente al mercado en esa temporada.
    y_onehot = np.eye(3)[y]
    e_model = ((probs - y_onehot) ** 2).sum(axis=1)
    e_model_t = ((probs_t - y_onehot) ** 2).sum(axis=1)
    if "mkt_pinn_h" in te.columns:
        e_mk_open = ((_devig(te) - y_onehot) ** 2).sum(axis=1)
        dm_open, dm_p_open = diebold_mariano_test(e_model, e_mk_open)
        dm_open_t, dm_p_open_t = diebold_mariano_test(e_model_t, e_mk_open)
    else:
        dm_open, dm_p_open = float("nan"), float("nan")
        dm_open_t, dm_p_open_t = float("nan"), float("nan")
    if "mkt_close_h" in te.columns and close_ok.any():
        e_mk_close = ((_devig_close(te[close_ok]) - y_onehot[close_ok]) ** 2).sum(axis=1)
        dm_close, dm_p_close = diebold_mariano_test(e_model[close_ok], e_mk_close)
        dm_close_t, dm_p_close_t = diebold_mariano_test(e_model_t[close_ok], e_mk_close)
    else:
        dm_close, dm_p_close = float("nan"), float("nan")
        dm_close_t, dm_p_close_t = float("nan"), float("nan")

    # METRIC-005 — métricas de calibración (Walsh & Joshi, arXiv 2303.06021):
    #   - accuracy: tasa de acierto del argmax del modelo.
    #   - classwise-ECE: promedio del ECE por clase (calibración).
    #   - Brier Skill Score: 1 − Brier_modelo / Brier_referencia. >0 → el modelo
    #     supera al mercado (Pinnacle apertura/cierre); <0 → peor que el mercado.
    acc = float(np.mean(probs.argmax(1) == y))
    ece = _classwise_ece(probs, y)
    bss_open = 1.0 - bm / bpo if np.isfinite(bpo) and bpo > 0 else float("nan")
    bss_close = 1.0 - bm / bpc if np.isfinite(bpc) and bpc > 0 else float("nan")
    # CALIB-002: métricas del draw-transfer (baseline vs transfer en la misma corrida)
    acc_t = float(np.mean(probs_t.argmax(1) == y))
    ece_t = _classwise_ece(probs_t, y)
    bss_open_t = 1.0 - bm_t / bpo if np.isfinite(bpo) and bpo > 0 else float("nan")
    bss_close_t = 1.0 - bm_t / bpc if np.isfinite(bpc) and bpc > 0 else float("nan")

    return (bm, bm_t, bpo, bpc, d_o, d_c, d_o_t, d_c_t, dm_open, dm_p_open,
            dm_open_t, dm_p_open_t, dm_close, dm_p_close, dm_close_t, dm_p_close_t,
            acc, ece, bss_open, bss_close, acc_t, ece_t, bss_open_t, bss_close_t,
            close_ok, y_onehot)


def _simulate_season_bets(model, te):
    """Simula las apuestas del scan y devuelve CLV, yield y bankroll."""
    # Bets con parámetros todos optimizados. scan() usa mkt_pinn_* (APERTURA).
    bets_df = model.scan(te)
    nb = len(bets_df)
    clvs = []
    yields = []
    bk = START_BK
    bk_hist = [bk]
    for _, b in bets_df.iterrows():
        mask = (te.HomeTeam == b.home) & (te.AwayTeam == b.away)
        if not mask.any():
            continue
        row = te[mask].iloc[0]
        cp = CLOSE_COLS.get(b.bet)
        if cp and cp in row and not pd.isna(row[cp]) and row[cp] > 0:
            clvs.append(float(b.model_p - 1 / row[cp]))
        won = int(row.FTR == b.bet)
        yields.append(won * float(b.odds) - 1)
        stake = bk * min(float(b.kelly), 0.05)
        bk += stake * (float(b.odds) - 1) if won else -stake
        bk_hist.append(bk)

    clv=float(np.mean(clvs)) if clvs else 0.
    yld=float(np.mean(yields)) if yields else 0.
    kroi=(bk-START_BK)/START_BK
    bet_returns=[float(r) for r in yields]  # RISK-003: retorno por unidad, re-simulable

    return bets_df, nb, clvs, yields, bk, bk_hist, clv, yld, kroi, bet_returns


def _season_zone_results(te, y, probs, probs_t, model):
    """Brier por zona de cuota, con modelo, transfer y mercado."""
    # Brier por zona
    zone_results = {}
    if "mkt_pinn_h" in te.columns:
        zones_te = assign_zones(te)
        dv_o = _devig(te)
        dv_c = _devig_close(te)
        for z in ["[1.0-1.5)","[1.5-2.0)","[2.0-2.5)","[2.5-3.5)","[3.5+)"]:
            mask = zones_te == z
            if mask.sum() < 5:
                continue
            yz = y[mask]
            pz = probs[mask]
            pzt = probs_t[mask]
            bz = _brier(pz, yz)
            bzt = _brier(pzt, yz)
            bo = _brier(dv_o[mask], yz)
            bc = _brier(dv_c[mask], yz)
            rho_z=model.zro_.rho_by_zone_.get(z, model.dc_.rho_)
            zone_results[z]=dict(n=int(mask.sum()),
                brier=round(bz,5),brier_open=round(bo,5),brier_close=round(bc,5),
                brier_transfer=round(bzt,5),
                delta_open=round(bz-bo,5),delta_close=round(bz-bc,5),
                rho_opt=round(rho_z,4),
                beats_open=bz<bo, beats_close=bz<bc,
                beats_open_transfer=bzt<bo, beats_close_transfer=bzt<bc)

    return zone_results


def _print_season_report(test_season, train_seasons, tr, te, elapsed, m, model,
                         bets, zone_results, draw_alpha) -> None:
    """Imprime el resumen de la temporada (formato histórico)."""
    (
        bm, bm_t, bpo, bpc, d_o, d_c, d_o_t, d_c_t,
        dm_open, dm_p_open, dm_open_t, dm_p_open_t,
        dm_close, dm_p_close, dm_close_t, dm_p_close_t,
        acc, ece, bss_open, bss_close, acc_t, ece_t, bss_open_t, bss_close_t,
        _close_ok, _y_onehot,
    ) = m
    bets_df, nb, clvs, yields, bk, bk_hist, clv, yld, kroi, bet_returns = bets
    print(f"\n{'═'*65}")
    print(f"  TEST {test_season}  train={min(train_seasons)}–{max(train_seasons)}"
          f"  n={len(tr)}+{len(te)}  {elapsed:.0f}s")
    print(f"  Brier model={bm:.5f}  open={bpo:.5f}({'✅' if d_o<0 else '❌'})"
          f"  close={bpc:.5f}({'✅' if d_c<0 else '❌'})")
    print(f"  Δopen={d_o:+.5f}  Δclose={d_c:+.5f}")
    print(f"  Accuracy={acc:.3%}  ECE(classwise)={ece:.4f}"
          f"  BSS_open={bss_open:+.4f}  BSS_close={bss_close:+.4f}")
    if draw_alpha > 0:
        print(f"  [draw_transfer α={draw_alpha:.3f} (CALIB-002)] "
              f"Brier={bm_t:.5f}  BSS_open={bss_open_t:+.4f}  "
              f"BSS_close={bss_close_t:+.4f}  Δopen={d_o_t:+.5f}  "
              f"Δclose={d_c_t:+.5f}  Acc={acc_t:.3%}")
    print(f"  Params: xi={model.dc_xi_:.5f}  T={model.T_:.3f}"
          f"  edge={model.min_edge_:.4f}  kelly={model.kelly_frac_:.3f}"
          f"  w=[{model.blend_w_[0]:.2f},{model.blend_w_[1]:.2f},{model.blend_w_[2]:.2f}]")
    print(f"  ZoneRhos: { {z:round(r,3) for z,r in model.zro_.rho_by_zone_.items()} }")
    print(f"  Bets={nb}({nb/len(te)*100:.0f}%)  CLV={clv:+.4f}"
          f"  Yield={yld*100:+.2f}%  K-ROI={kroi*100:+.1f}%  bk={bk:.0f}")
    if np.isfinite(dm_open):
        print(f"  DM vs mercado: open={dm_open:+.3f} (p={dm_p_open:.3f})  "
              f"close={dm_close:+.3f} (p={dm_p_close:.3f})")
    else:
        print("  DM vs mercado: open=n/a  close=n/a")
    if zone_results:
        print(f"\n  {'Zona':<14}{'n':>4}{'Brier':>9}{'Δopen':>9}{'Δclose':>9}"
              f"{'rho_opt':>9}{'✅open':>7}{'✅cls':>6}")
        print("  "+"─"*60)
        for z,zr in zone_results.items():
            print(f"  {z:<14}{zr['n']:>4}{zr['brier']:>9.5f}"
                  f"{zr['delta_open']:>+9.5f}{zr['delta_close']:>+9.5f}"
                  f"{zr['rho_opt']:>+9.4f}"
                  f"{'✅' if zr['beats_open'] else '❌':>7}"
                  f"{'✅' if zr['beats_close'] else '❌':>6}")


def run_season(
    df: pd.DataFrame,
    train_seasons: list[str],
    test_season: str,
    n_em_iters: int = 3,
    lgb_n_trials: int = 40,
    optimize_lgb: bool = True,
    league: str = "default",
    draw_alpha: float = 0.0,
    variance_gate: bool = False,
    variance_threshold: float | None = None,
    embargo_days: int = 0,
) -> dict | None:
    """Backtest de una temporada test con walk-forward expanding window.

    Desde CALIB-002, si ``draw_alpha > 0`` aplica el draw-transfer asimétrico
    (``draw_transfer``) tras ``predict_proba`` y reporta las métricas del
    baseline (sin transfer) y del transfer en la MISMA corrida: Brier/BSS/DM/
    zona con sufijo ``_transfer``.

    CALIB-004 (opt-in, default OFF): si ``variance_gate=True`` y
    ``variance_threshold`` es un float, los partidos del test con
    ``variance_score(lp, dp) >= variance_threshold`` se RECHAZAN antes de
    métricas, scan y CLV (todo el run_season opera sobre el universo gateado).
    ``lp``/``dp`` son las probs ex-ante de los miembros GBM y Poisson
    (``StackedModel.predict_members``): sin leakage temporal. Con
    ``variance_threshold=None`` el gate es no-op (default preservado).
    """
    t0=time.time()
    tr, te, te_all, y, n_purged_embargo = _prepare_season_universe(
        df, train_seasons, test_season, embargo_days
    )
    if te is None:
        return None

    model=StackedModel(n_folds=4, n_em_iters=n_em_iters, league=league,
                       lgb_n_trials=lgb_n_trials,
                       draw_alpha=0.0)  # CALIB-002: hook desactivado; el
                       # transfer se aplica manualmente abajo (evita doble uso)
    model.fit(tr, optimize_lgb=optimize_lgb)
    te, y, probs, probs_t, n_rejected_variance = _fit_predict_season(
        model, tr, te, y, variance_gate, variance_threshold, draw_alpha, test_season
    )
    if te is None:
        return None

    m = _season_metrics(te, y, probs, probs_t)
    bets = _simulate_season_bets(model, te)

    zone_results = _season_zone_results(te, y, probs, probs_t, model)

    elapsed=time.time()-t0
    _print_season_report(
        test_season, train_seasons, tr, te, elapsed, m, model, bets, zone_results,
        draw_alpha,
    )

    return _build_season_result(
        test_season, league, te, probs, m, bets, zone_results, elapsed, draw_alpha,
        variance_gate, variance_threshold, n_rejected_variance, embargo_days,
        n_purged_embargo, model,
    )

def alpha_decay_slope(rdf: pd.DataFrame) -> float:
    """Pendiente del yield por temporada del walk-forward (alpha decay, LIT-013).

    Ajusta una recta por mínimos cuadrados al ``yield_pct`` de cada temporada
    del walk-forward. Pendiente < 0 → el edge decae temporada a temporada.

    Parameters
    ----------
    rdf : DataFrame agregado del walk-forward (con columna ``yield_pct``).

    Returns
    -------
    float : slope en pp/season; np.nan si hay < 2 temporadas con yield finito.
    """
    if rdf is None or rdf.empty or "yield_pct" not in rdf.columns:
        return float("nan")
    yield_arr = rdf["yield_pct"].astype(float).to_numpy()
    ok = np.isfinite(yield_arr)
    if ok.sum() < 2:
        return float("nan")
    idx = np.arange(len(yield_arr))[ok]
    return float(np.polyfit(idx, yield_arr[ok], 1)[0])


def run_walk_forward(
    df: pd.DataFrame,
    min_train_seasons: int = 3,
    n_em_iters: int = 3,
    lgb_n_trials: int = 500,
    optimize_lgb: bool = True,
    league: str = "default",
) -> tuple[pd.DataFrame, list[dict]]:
    seasons=sorted(df["Season"].unique())
    all_results=[]
    for i,ts in enumerate(seasons[min_train_seasons:],start=min_train_seasons):
        res=run_season(df, seasons[:i], ts, n_em_iters=n_em_iters,
                       lgb_n_trials=lgb_n_trials, optimize_lgb=optimize_lgb,
                       league=league)
        if res is not None:
            all_results.append(res)
    rdf=pd.DataFrame([{k:v for k,v in r.items()
                       if k not in ("zone_results","rho_by_zone","blend_w")}
                      for r in all_results])
    # Alpha decay (LIT-013): pendiente del yield por temporada. < 0 → edge decae.
    alpha_slope = alpha_decay_slope(rdf)
    print(f"\n{'═'*65}")
    print("  RESUMEN WALK-FORWARD v0.5.39")
    cols=["season","league","brier_model","brier_pin_open","bss_open","bss_close",
          "accuracy","ece","delta_open","wins_open",
          "mean_clv","yield_pct","kelly_roi_pct","opt_xi","opt_edge","opt_kf"]
    print(rdf[[c for c in cols if c in rdf.columns]].to_string(index=False))
    print(f"{'═'*65}")
    if not rdf.empty:
        print(f"Wins open:   {rdf.wins_open.sum()}/{len(rdf)}")
        print(f"Wins close:  {rdf.wins_close.sum()}/{len(rdf)}")
        print(f"Δopen medio: {rdf.delta_open.mean():+.5f}")
        print(f"CLV medio:   {rdf.mean_clv.mean():+.4f}")
        print(f"Yield medio: {rdf.yield_pct.mean():+.2f}%")
        if np.isfinite(alpha_slope):
            print(f"Alpha decay: slope yield por temporada = {alpha_slope:+.3f} pp/season")
        else:
            print("Alpha decay: slope yield por temporada = n/a")
        if "dm_open" in rdf.columns and "dm_p_open" in rdf.columns:
            dm_finite = rdf.loc[rdf["dm_open"].notna(), ["dm_open", "dm_p_open"]]
            if not dm_finite.empty:
                dm_mean = float(dm_finite["dm_open"].mean())
                n_sig = int(((dm_finite["dm_p_open"] < 0.05) & (dm_finite["dm_open"] > 0)).sum())
                pct_sig = 100.0 * n_sig / len(dm_finite)
                print(f"DM open medio: {dm_mean:+.4f}  % temporadas DM significativo"
                      f" (p<0.05, dm>0): {pct_sig:.1f}%")
        if "bss_open" in rdf.columns and rdf.bss_open.notna().any():
            print(f"BSS open medio: {rdf.bss_open.mean():+.4f}  "
                  f"BSS close medio: {rdf.bss_close.mean():+.4f}")
            print(f"Accuracy media: {rdf.accuracy.mean():.2%}  "
                  f"ECE(classwise) medio: {rdf.ece.mean():.4f}")
    return rdf, all_results


def run_walk_forward_pipeline(
    leagues: list[str] | None = None,
    n_trials: int = 500,
    fast: bool = False,
    min_train_seasons: int = 3,
    n_em_iters: int = 3,
    output: str = "reports/walk_forward_v2_results.csv",
    data_dir: str = "data/processed",
) -> tuple[pd.DataFrame, Path]:
    """Carga datos, ejecuta el walk-forward por liga y guarda el CSV. Sin /tmp.

    Desde METRIC-005 el walk-forward se ejecuta POR LIGA (modelo por liga,
    igual que el pipeline de producción) y el CSV incluye las columnas
    ``league``, ``bss_open``, ``bss_close``, ``accuracy`` y ``ece`` para
    seleccionar candidatos por calibración en lugar de accuracy
    (Walsh & Joshi, arXiv 2303.06021).
    """
    if leagues is None:
        leagues = _discover_leagues(data_dir=data_dir)
    frames: list[pd.DataFrame] = []
    for lg in leagues:
        df = _load_data([lg], data_dir=data_dir)
        print(f"[data] {lg}: {len(df)} filas | {len(df['Season'].unique())} temporadas")
        rdf, _ = run_walk_forward(
            df, min_train_seasons=min_train_seasons, n_em_iters=n_em_iters,
            lgb_n_trials=n_trials, optimize_lgb=not fast,
            league=lg,
        )
        if not rdf.empty:
            rdf["league"] = lg
            frames.append(rdf)
    rdf = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    rdf.to_csv(out, index=False)
    print(f"\nGuardado: {out} ({len(rdf)} filas)")
    return rdf, out


# ---------------------------------------------------------------------------
# CALIB-002: optimización de alpha del draw-transfer por liga
# ---------------------------------------------------------------------------

def tune_draw_alpha(league: str = "laliga", n_trials: int = 50,
                    n_em_iters: int = 3, lgb_n_trials: int = 40,
                    optimize_lgb: bool = False,
                    n_tune_holdouts: int = 3, n_eval_seasons: int = 2,
                    min_train_fold: int = 3,
                    data_dir: str = "data/processed",
                    save_results: bool = True, show_progress: bool = True,
                    seed: int = 42) -> dict:
    """Optimiza el alpha de draw-transfer por liga (CALIB-002) con Optuna.

    **Sin leakage temporal**: la serie de temporadas de la liga se divide en

      * temporadas de TUNING — ``n_tune_holdouts`` folds de walk-forward sobre
        el bloque ANTERIOR a la evaluación. Cada fold entrena con las
        ``min_train_fold`` temporadas inmediatamente anteriores al holdout
        (rolling window estricta: nunca ve el holdout ni las temporadas de
        evaluación).
      * temporadas de EVALUACIÓN — las ``n_eval_seasons`` últimas, que NUNCA
        entran en el tuning (se usan después en ``run_draw_transfer_comparison``).

    **Objetivo por trial**: Brier medio OOS sobre los holdouts de tuning.
    Solo varía ``alpha`` ∈ [0,1]; el modelo (DC/EM + LGB + blend + T) se
    entrena UNA vez por holdout y se reutiliza en los 50 trials — “todo lo
    demás” queda fijo. Usa el sampler canónico del proyecto
    (``tune_canonical.make_sampler``, seed=42) igual que ``tune_ensemble``.

    **Salida**: ``reports/optuna_draw_alpha_{league}.json`` con ``alpha``,
    ``brier`` (OOS con transfer), ``brier_baseline`` (alpha=0), ``dbrier`` e
    ``improves`` (``brier < brier_baseline``).
    """
    df = _load_data([league], data_dir=data_dir)
    seasons = sorted(df["Season"].unique())
    eval_seasons = [str(s) for s in seasons[-n_eval_seasons:]] if n_eval_seasons > 0 else []
    tune_block = seasons[:-n_eval_seasons] if n_eval_seasons > 0 else seasons
    # folds rolling window: entrena con las min_train_fold temporadas ANTERIORES
    folds: list[tuple[list[str], str]] = []
    for i in range(min_train_fold, len(tune_block)):
        train = [str(s) for s in tune_block[i - min_train_fold:i]]
        folds.append((train, str(tune_block[i])))
    folds = folds[-n_tune_holdouts:] if n_tune_holdouts > 0 else folds
    if not folds:
        raise ValueError(
            f"{league}: no hay suficientes temporadas para tuning "
            f"(block={len(tune_block)}, n_tune_holdouts={n_tune_holdouts})")

    import optuna
    optuna.logging.set_verbosity(
        optuna.logging.INFO if show_progress else optuna.logging.WARNING)

    # Precomputa (probs, y) de cada holdout — el modelo se entrena una vez
    # por holdout; los trials solo varían alpha sobre estas probs.
    cache: list[dict] = []
    for train_seasons, hold_season in folds:
        full = build_features(pd.concat(
            [df[df.Season.isin(train_seasons)], df[df.Season == hold_season]],
            ignore_index=True))
        tr = full[full.Season.isin(train_seasons)]
        te_all = full[full.Season == hold_season]
        te = _pin_valid_rows(te_all)
        y = te["FTR"].map(LABEL_MAP).values
        if len(te) == 0 or len(y) == 0:
            continue
        model = StackedModel(n_folds=4, n_em_iters=n_em_iters, league=league,
                             lgb_n_trials=lgb_n_trials,
                             draw_alpha=0.0)  # CALIB-002: probs crudas aquí;
                             # el tuning solo varía alpha sobre ellas
        model.fit(tr, optimize_lgb=optimize_lgb)
        probs = model.predict_proba(te)
        cache.append({"season": hold_season, "probs": probs, "y": y})
    if not cache:
        raise ValueError(f"{league}: sin holdouts de tuning con cuotas válidas")

    baseline_brier = float(np.mean([_brier(c["probs"], c["y"]) for c in cache]))
    n_matches = int(sum(len(c["y"]) for c in cache))
    print(f"[CALIB-002] {league}: tuning alpha sobre {len(cache)} holdouts "
          f"({n_matches} partidos, {len(eval_seasons)} temporadas reservadas "
          f"de evaluación) — baseline brier={baseline_brier:.5f}")

    def _objective(trial) -> float:
        alpha = trial.suggest_float("alpha", 0.0, 1.0)
        briers = [_brier(draw_transfer(c["probs"], alpha), c["y"]) for c in cache]
        return float(np.mean(briers))

    from inversion.models.tune_canonical import make_sampler  # sampler canónico (seed=42)
    study = optuna.create_study(
        direction="minimize",
        sampler=make_sampler(seed=seed, n_trials=n_trials),
        study_name=f"draw_alpha_{league}",
    )
    study.optimize(_objective, n_trials=n_trials, show_progress_bar=show_progress)
    best = study.best_trial
    best_brier = float(best.value)
    results = {
        "league": league,
        "alpha": round(float(best.params["alpha"]), 6),
        "brier": round(best_brier, 6),
        "brier_baseline": round(float(baseline_brier), 6),
        "dbrier": round(best_brier - float(baseline_brier), 6),
        "improves": bool(best_brier < float(baseline_brier)),
        "n_trials": len(study.trials),
        "n_matches": n_matches,
        "n_tune_holdouts": len(cache),
        "tune_seasons": [c["season"] for c in cache],
        "eval_seasons": eval_seasons,
        "optimize_lgb": bool(optimize_lgb),
        "seed": seed,
    }
    print(f"[CALIB-002] {league}: mejor alpha={results['alpha']:.4f} "
          f"brier={best_brier:.5f} (baseline {baseline_brier:.5f}, "
          f"Δ={results['dbrier']:+.5f}, {'mejora' if results['improves'] else 'NO mejora'})")

    if save_results:
        out = _REPORTS / f"optuna_draw_alpha_{league}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w") as fh:
            json.dump(results, fh, indent=2, default=str)
        print(f"[CALIB-002] Guardado: {out}")
    return results


def _annotate_draw_alpha_json(path: Path, **eval_metrics) -> None:
    """CALIB-002: anota el veredicto FINAL (walk-forward) en el JSON de tuning.

    El JSON escrito por ``tune_draw_alpha`` guarda ``improves`` = veredicto de
    los holdouts de TUNING. La comparación completa (``run_draw_transfer_comparison``)
    decide con temporadas de EVALUACIÓN futuras: ese veredicto se anota como
    ``eval_improves`` para que ``load_draw_alpha`` (hook de producción) aplique
    el transfer SOLO en las ligas que mejoran de verdad en evaluación.
    """
    try:
        with open(path) as fh:
            data = json.load(fh)
    except Exception:
        return
    data.update(eval_metrics)
    try:
        with open(path, "w") as fh:
            json.dump(data, fh, indent=2, default=str)
    except Exception:
        logger.debug('silenced: edgebet/backtest/walk_forward_backtest.py:855')
        pass


def load_draw_alpha(league: str = "default") -> float:
    """Lee el alpha de draw-transfer optimizado para una liga (CALIB-002).

    Lee ``reports/optuna_draw_alpha_{league}.json``. Devuelve 0.0 si el
    fichero no existe, si NO hay evidencia de mejora o si el alpha no es
    válido (0..1). La evidencia es el veredicto de EVALUACIÓN walk-forward
    (``eval_improves``) cuando existe; si no, el del tuning (``improves``).
    Devuelve el alpha solo cuando hay evidencia de mejora — usado por el hook
    de ``StackedModel.predict_proba``.
    """
    path = _REPORTS / f"optuna_draw_alpha_{league}.json"
    if not path.exists():
        return 0.0
    try:
        with open(path) as fh:
            data = json.load(fh)
    except Exception:
        return 0.0
    improves = data.get("eval_improves", data.get("improves", False))
    if not improves:
        return 0.0
    alpha = float(data.get("alpha", 0.0))
    return alpha if 0.0 <= alpha <= 1.0 else 0.0


def run_draw_transfer_comparison(leagues: list[str] | None = None,
                                 n_trials: int = 50, n_em_iters: int = 3,
                                 lgb_n_trials: int = 40,
                                 optimize_lgb: bool = False,
                                 n_tune_holdouts: int = 3,
                                 n_eval_seasons: int = 2,
                                 min_train_fold: int = 3,
                                 min_train_seasons: int = 1,
                                 data_dir: str = "data/processed",
                                 force_tune: bool = False,
                                 output: str = "reports/walk_forward_draw_transfer_results.csv") -> pd.DataFrame:
    """Compara Brier/BSS baseline vs draw-transfer por liga (CALIB-002).

    Por liga: (1) obtiene el alpha optimizado — tunea con ``tune_draw_alpha``
    si no existe JSON o si ``force_tune`` (solo con temporadas ANTERIORES a
    las de evaluación, sin leakage); (2) para cada temporada de evaluación
    entrena con TODO lo anterior y corre ``run_season(draw_alpha=alpha)``,
    leyendo baseline y transfer de la MISMA corrida; (3) agrega a la tabla.

    La evidencia final proviene de los parquets reales de ``data/processed``
    (8 ligas). Modelo realista-corto: ``optimize_lgb=False`` (hiperparámetros
    LGB fijos del pipeline, DC/EM + blend + temperature reales).

    Returns
    -------
    DataFrame con una fila por liga: alpha, Brier baseline/transfer, ΔBrier,
    BSS open/close (baseline y transfer), mejoras por temporada y decisión.
    """
    if leagues is None:
        leagues = _discover_leagues(data_dir=data_dir)
    rows: list[dict] = []
    for lg in leagues:
        df = _load_data([lg], data_dir=data_dir)
        seasons = sorted(df["Season"].unique())
        eval_seasons = [str(s) for s in seasons[-n_eval_seasons:]] if n_eval_seasons > 0 else []
        if not eval_seasons:
            print(f"[CALIB-002] {lg}: sin temporadas de evaluación -> skip")
            continue
        json_path = _REPORTS / f"optuna_draw_alpha_{lg}.json"
        if force_tune or not json_path.exists():
            tune_results = tune_draw_alpha(
                lg, n_trials=n_trials, n_em_iters=n_em_iters,
                lgb_n_trials=lgb_n_trials, optimize_lgb=optimize_lgb,
                n_tune_holdouts=n_tune_holdouts, n_eval_seasons=n_eval_seasons,
                min_train_fold=min_train_fold,
                data_dir=data_dir, show_progress=False)
            alpha = float(tune_results["alpha"])
        else:
            with open(json_path) as fh:
                tune_results = json.load(fh)
            alpha = float(tune_results["alpha"])
            print(f"[CALIB-002] {lg}: alpha cargado de {json_path} → {alpha:.4f}")

        season_rows = []
        for test_season in eval_seasons:
            # windows cortos realistas: solo las últimas min_train_seasons
            # temporadas entrenan (más rápido, sin tocar datos sintéticos).
            prior = [str(s) for s in seasons if s < test_season]
            train_seasons = prior[-min_train_seasons:] if min_train_seasons > 0 else prior
            res = run_season(df, train_seasons, test_season, n_em_iters=n_em_iters,
                             lgb_n_trials=lgb_n_trials, optimize_lgb=optimize_lgb,
                             league=lg, draw_alpha=alpha)
            if res is None:
                continue
            season_rows.append(res)
            print(f"[CALIB-002] {lg} {test_season}: baseline={res['brier_model']:.5f} "
                  f"transfer={res['brier_model_transfer']:.5f} "
                  f"Δ={res['brier_model_transfer'] - res['brier_model']:+.5f}")
        if not season_rows:
            print(f"[CALIB-002] {lg}: sin temporadas de evaluación válidas -> skip")
            continue
        n_improved = int(sum(r["brier_model_transfer"] < r["brier_model"] for r in season_rows))
        base_brier = float(np.mean([r["brier_model"] for r in season_rows]))
        trans_brier = float(np.mean([r["brier_model_transfer"] for r in season_rows]))
        improved = trans_brier < base_brier
        bss_open = float(np.nanmean([r["bss_open"] for r in season_rows if r["bss_open"] is not None]))
        bss_open_t = float(np.nanmean([r["bss_open_transfer"] for r in season_rows if r["bss_open_transfer"] is not None]))
        bss_close = float(np.nanmean([r["bss_close"] for r in season_rows if r["bss_close"] is not None]))
        bss_close_t = float(np.nanmean([r["bss_close_transfer"] for r in season_rows if r["bss_close_transfer"] is not None]))
        rows.append({
            "league": lg,
            "alpha": round(alpha, 4),
            "n_test_matches": int(sum(r["n_test"] for r in season_rows)),
            "eval_seasons": ",".join(r["season"] for r in season_rows),
            "brier_baseline": round(base_brier, 5),
            "brier_transfer": round(trans_brier, 5),
            "dbrier": round(trans_brier - base_brier, 5),
            "matches_improved": f"{n_improved}/{len(season_rows)}",
            "bss_open": round(bss_open, 4),
            "bss_open_transfer": round(bss_open_t, 4),
            "bss_close": round(bss_close, 4),
            "bss_close_transfer": round(bss_close_t, 4),
            "improves": bool(improved),
        })
        _annotate_draw_alpha_json(
            json_path,
            eval_improves=bool(improved),
            eval_brier_baseline=round(base_brier, 5),
            eval_brier_transfer=round(trans_brier, 5),
            eval_dbrier=round(trans_brier - base_brier, 5),
            eval_seasons=",".join(r["season"] for r in season_rows),
        )
        print(f"[CALIB-002] {lg}: Brier {base_brier:.5f}→{trans_brier:.5f} "
              f"(Δ={trans_brier - base_brier:+.5f}) — "
              f"{'MEJORA' if improved else 'no mejora'} ({n_improved}/{len(season_rows)} temporadas)")

    rdf = pd.DataFrame(rows)
    if not rdf.empty:
        n_ok = int(rdf["improves"].sum())
        print("\n" + "═" * 70)
        print(rdf.to_string(index=False))
        print("═" * 70)
        print(f"[CALIB-002] Ligas que mejoran: {n_ok}/{len(rdf)}  "
              f"→ {'INTEGRAR en pipeline (>=5/8)' if n_ok >= 5 else 'NO integrar (<5/8)'}")
        out = Path(output)
        out.parent.mkdir(parents=True, exist_ok=True)
        rdf.to_csv(out, index=False)
        print(f"[CALIB-002] Guardado: {out} ({len(rdf)} filas)")
    return rdf


# ---------------------------------------------------------------------------
# BACKTEST-001: Motor de backtesting riguroso (simulación realista)
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BetRecord:
    """Registro inmutable de una apuesta en backtesting riguroso."""
    timestamp: str          # ISO format UTC
    home: str
    away: str
    bet_type: str           # H, D, A
    model_prob: float       # Probabilidad predicha por el modelo
    market_prob: float      # Probabilidad implícita del mercado (1/odds)
    predicted_odds: float   # Cuota predicha (original)
    execution_odds: float   # Cuota ejecutada (con slippage)
    stake: float            # Stake apostado
    edge: float             # Edge estimado (model_prob - market_prob)
    execution_edge: float   # Edge real (tras slippage)
    result: str             # win / loss / void / rejected / suspended
    profit: float           # P&L (0 si rechazada/suspendida)
    bankroll_after: float   # Bankroll después de la apuesta
    reason: str             # motivo si rechazada/suspendida


class RigorousBacktestEngine:
    """Motor de backtesting riguroso.

    Envuelve el backtest existente y añade simulación realista:
    comisiones del bookmaker, slippage en cuotas, límites de stake,
    mercados suspendidos, bankroll cronológico y registro inmutable.

    Parameters
    ----------
    commission : float — comisión del bookmaker sobre el P&L (default 0.5%).
    slippage_pct : float — ±máximo desvío de la cuota entre predicción y apuesta.
    max_stake_pct : float — stake máximo como fracción del bankroll.
    suspension_rate : float — probabilidad de mercado suspendido.
    seed : int — semilla para reproducibilidad.
    """

    def __init__(
        self,
        commission: float = 0.005,
        slippage_pct: float = 0.02,
        max_stake_pct: float = 0.05,
        suspension_rate: float = 0.02,
        seed: int = 42,
    ) -> None:
        self.commission = commission
        self.slippage_pct = slippage_pct
        self.max_stake_pct = max_stake_pct
        self.suspension_rate = suspension_rate
        self._rng = np.random.default_rng(seed)
        self._bankroll = float(START_BK)
        self._bet_history: list[BetRecord] = []

    @property
    def bankroll(self) -> float:
        return self._bankroll

    def _apply_commission(self, profit: float) -> float:
        """Aplica comisión del bookmaker al P&L."""
        return profit * (1 - self.commission)

    def _apply_slippage(self, odds: float) -> float:
        """Aplica slippage: la cuota ejecutada puede ser peor (o mejor).

        El factor de slippage es uniformemente distribuido en
        ``[1 - slippage_pct, 1 + slippage_pct]``.
        """
        factor = 1.0 + self._rng.uniform(-self.slippage_pct, self.slippage_pct)
        return max(1.01, odds * factor)

    def _calculate_stake(self, kelly_fraction: float) -> float:
        """Calcula stake con Kelly y limita al máximo permitido."""
        kelly_stake = self._bankroll * min(kelly_fraction, 0.05)
        max_stake = self._bankroll * self.max_stake_pct
        return min(kelly_stake, max_stake)

    def _is_suspended(self) -> bool:
        """Verifica aleatoriamente si el mercado está suspendido."""
        return self._rng.random() < self.suspension_rate

    def simulate_bet(
        self,
        home: str,
        away: str,
        bet_type: str,
        model_prob: float,
        market_odds: float,
        kelly_fraction: float,
        edge_threshold: float = 0.03,
    ) -> BetRecord:
        """Simula una apuesta con condiciones realistas.

        Parameters
        ----------
        home / away : str — nombres de los equipos.
        bet_type : str — tipo de apuesta (H, D, A).
        model_prob : float — probabilidad predicha por el modelo [0,1].
        market_odds : float — cuota del mercado (apertura).
        kelly_fraction : float — fracción Kelly para cálculo de stake.
        edge_threshold : float — umbral mínimo de edge para apostar.

        Returns
        -------
        BetRecord — registro inmutable de la apuesta.
        """
        now = datetime.now(timezone.utc).isoformat()
        market_prob = 1.0 / market_odds

        # Mercado suspendido
        if self._is_suspended():
            record = BetRecord(
                timestamp=now, home=home, away=away, bet_type=bet_type,
                model_prob=model_prob, market_prob=market_prob,
                predicted_odds=market_odds, execution_odds=market_odds,
                stake=0.0, edge=max(0.0, model_prob - market_prob),
                execution_edge=0.0, result="suspended", profit=0.0,
                bankroll_after=self._bankroll,
                reason="market suspended",
            )
            self._bet_history.append(record)
            return record

        # Slippage en cuota
        exec_odds = self._apply_slippage(market_odds)
        exec_prob = 1.0 / exec_odds

        # Edge real tras slippage
        raw_edge = model_prob - market_prob
        exec_edge = model_prob - exec_prob

        # Rechazo si edge insuficiente tras slippage
        if exec_edge < edge_threshold:
            record = BetRecord(
                timestamp=now, home=home, away=away, bet_type=bet_type,
                model_prob=model_prob, market_prob=market_prob,
                predicted_odds=market_odds, execution_odds=exec_odds,
                stake=0.0, edge=raw_edge, execution_edge=exec_edge,
                result="rejected", profit=0.0,
                bankroll_after=self._bankroll,
                reason=f"edge {exec_edge:.4f} < threshold {edge_threshold}",
            )
            self._bet_history.append(record)
            return record

        # Calcular stake
        stake = self._calculate_stake(kelly_fraction)

        # Determinar resultado (simulado con prob del modelo)
        won = self._rng.random() < model_prob

        # P&L con comisión
        if won:
            raw_profit = stake * (exec_odds - 1)
        else:
            raw_profit = -stake

        profit = self._apply_commission(raw_profit)
        self._bankroll += profit

        record = BetRecord(
            timestamp=now, home=home, away=away, bet_type=bet_type,
            model_prob=model_prob, market_prob=market_prob,
            predicted_odds=market_odds, execution_odds=exec_odds,
            stake=round(stake, 2), edge=raw_edge, execution_edge=exec_edge,
            result="win" if won else "loss", profit=round(profit, 2),
            bankroll_after=round(self._bankroll, 2),
            reason="",
        )
        self._bet_history.append(record)
        return record

    def generate_report(self) -> dict:
        """Genera informe del backtesting con métricas aggregadas.

        Returns
        -------
        dict con métricas: bankroll, ROI, bets, wins, losses, rejected,
        suspended, staked, profit, yield, edge promedio.
        """
        bets = [b for b in self._bet_history if b.result in ("win", "loss")]
        rejected = [b for b in self._bet_history if b.result == "rejected"]
        suspended = [b for b in self._bet_history if b.result == "suspended"]

        total_staked = sum(b.stake for b in bets)
        total_profit = sum(b.profit for b in bets)

        return {
            "final_bankroll": round(self._bankroll, 2),
            "initial_bankroll": START_BK,
            "roi_pct": round(100.0 * (self._bankroll - START_BK) / START_BK, 2),
            "total_bets": len(bets),
            "wins": sum(1 for b in bets if b.result == "win"),
            "losses": sum(1 for b in bets if b.result == "loss"),
            "rejected": len(rejected),
            "suspended": len(suspended),
            "total_staked": round(total_staked, 2),
            "total_profit": round(total_profit, 2),
            "yield_pct": round(100.0 * total_profit / total_staked, 2)
                if total_staked > 0 else 0.0,
            "avg_stake": round(total_staked / len(bets), 2) if bets else 0.0,
            "avg_edge": round(float(np.mean([b.edge for b in bets])), 4)
                if bets else 0.0,
        }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="Walk-forward backtest reproducible (WF-001).")
    ap.add_argument("--league", default=None,
                    help="Liga(s) separadas por coma (default: todas).")
    ap.add_argument("--trials", type=int, default=500,
                    help="Trials Optuna por fit de LGB (default 500).")
    ap.add_argument("--fast", action="store_true",
                    help="Hyperparams LGB fijos (sin Optuna): mucho más rápido.")
    ap.add_argument("--min-train-seasons", type=int, default=3)
    ap.add_argument("--n-em-iters", type=int, default=3)
    ap.add_argument("--output", default="reports/walk_forward_v2_results.csv")
    args = ap.parse_args()
    leagues = [x.strip() for x in args.league.split(",")] if args.league else None
    run_walk_forward_pipeline(
        leagues=leagues, n_trials=args.trials, fast=args.fast,
        min_train_seasons=args.min_train_seasons, n_em_iters=args.n_em_iters,
        output=args.output,
    )
