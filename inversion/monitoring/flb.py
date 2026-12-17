"""
Monitor de ineficiencia de mercado — Favorite-Longshot Bias (FLB).

Detecta si casas de apuestas (especialmente casas blandas) muestran
ineficiencia en la calibración de cuotas: favoritos que rinden mejor
de lo implícito, underdogs peor.

MÉTODO (Hegarty & Whelan 2024 + Winkelmann et al. 2024):
  1. Probabilidad normalizada: p_i = (1/o_i) / Σ(1/o_j).
  2. ROI de apuesta plana al favorito implícito.
  3. Regresión logit gamma (pendiente de outcome ~ logit(p_fav)).
  4. Monte Carlo: simular mercados eficientes con p normalizada para
     generar distribución nula del estadístico. p-valor empírico.
  5. Reporte por temporada y por ventana deslizante.

DECISIÓN DE FUENTE DE ODDS:
  - Por defecto ``mkt_bk_b365`` (Bet365 apertura): libro blando clásico,
    cobertura 100% de todas las temporadas. La §14 de investigacion_
    profesionales.md demuestra que el FLB reside en casas blandas.
  - Otras opciones: ``mkt_avg`` (avg FDCO, solo desde 19/20),
    ``mkt_pinn`` (Pinnacle apertura), ``mkt_open`` (B365 apertura otro alias),
    ``mkt_close`` (Pinnacle cierre).

USO:
    from inversion.monitoring.flb import monitor_flb
    report = monitor_flb(df, odds_source="mkt_bk_b365")
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Umbrales por defecto ──────────────────────────────────────────────────────
DEFAULT_WINDOW_SIZE = 150   # partidos por ventana deslizante
DEFAULT_N_SIM       = 1000  # iteraciones Monte Carlo
DEFAULT_SEED        = 42    # semilla reproducible
DEFAULT_MIN_N       = 50    # mínimo de muestras por grupo
DEFAULT_N_DECILES   = 10    # número de deciles para la tabla


# ── Funciones base ─────────────────────────────────────────────────────────────

def normalized_probs(
    odds_home: np.ndarray,
    odds_draw: np.ndarray,
    odds_away: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Probabilidad normalizada (Hegarty & Whelan 2024).

    ``p_i = (1/o_i) / Σ_j(1/o_j)`` — elimina el overround de forma
    que las probabilidades sumen exactamente 1.

    Parameters
    ----------
    odds_home, odds_draw, odds_away : array de cuotas decimales.

    Returns
    -------
    (ph, pd, pa) : tupla de arrays normalizados.
    """
    inv_h = np.where(odds_home > 1.0, 1.0 / odds_home, 0.0)
    inv_d = np.where(odds_draw > 1.0, 1.0 / odds_draw, 0.0)
    inv_a = np.where(odds_away > 1.0, 1.0 / odds_away, 0.0)
    total = inv_h + inv_d + inv_a
    total = np.maximum(total, 1e-12)
    return inv_h / total, inv_d / total, inv_a / total


def _outcome_index(outcome: np.ndarray) -> np.ndarray:
    """Normaliza el resultado a índice entero 0=H, 1=D, 2=A."""
    if pd.api.types.is_string_dtype(outcome) or isinstance(outcome[0], str):
        mapping = {"H": 0, "D": 1, "A": 2}
        return np.array([mapping.get(str(o).upper(), -1) for o in outcome], dtype=int)
    return np.asarray(outcome, dtype=int)


# ── Estadísticos FLB ──────────────────────────────────────────────────────────

def roi_favorite(
    odds_home: np.ndarray,
    odds_draw: np.ndarray,
    odds_away: np.ndarray,
    outcome: np.ndarray,
    probs_home: np.ndarray | None = None,
    probs_draw: np.ndarray | None = None,
    probs_away: np.ndarray | None = None,
) -> float:
    """
    ROI de apuesta plana (1u) al favorito IMPLÍCITO por normalización.

    Parameters
    ----------
    odds_home, odds_draw, odds_away : cuotas decimales.
    outcome : resultado real (0=H, 1=D, 2=A).
    probs_home, probs_draw, probs_away : probabilidades normalizadas (si None se calculan).

    Returns
    -------
    ROI medio (float).
    """
    if probs_home is None:
        probs_home, probs_draw, probs_away = normalized_probs(odds_home, odds_draw, odds_away)

    assert probs_draw is not None and probs_away is not None
    probs = np.column_stack([probs_home, probs_draw, probs_away])
    odds = np.column_stack([odds_home, odds_draw, odds_away])

    fav_idx = np.argmax(probs, axis=1)
    won = fav_idx == outcome
    profits = np.where(won, odds[np.arange(len(fav_idx)), fav_idx] - 1.0, -1.0)
    return float(np.mean(profits))


def roi_longshot(
    odds_home: np.ndarray,
    odds_draw: np.ndarray,
    odds_away: np.ndarray,
    outcome: np.ndarray,
    probs_home: np.ndarray | None = None,
    probs_draw: np.ndarray | None = None,
    probs_away: np.ndarray | None = None,
) -> float:
    """
    ROI de apuesta plana (1u) al LONGSHOT IMPLÍCITO por normalización.

    El Favorite-Longshot Bias tiene DOS lados (Risks 2021, 10.3390/risks9010022):
    los favoritos rinden mejor de lo implícito Y los longshots rinden peor.
    Longshot implícito = argmin de la probabilidad normalizada (equivale al
    argmax de cuotas); apostamos 1u plana y medimos el ROI medio.

    Parameters
    ----------
    odds_home, odds_draw, odds_away : cuotas decimales.
    outcome : resultado real (0=H, 1=D, 2=A).
    probs_home, probs_draw, probs_away : probabilidades normalizadas (si None se calculan).

    Returns
    -------
    ROI medio (float).
    """
    if probs_home is None:
        probs_home, probs_draw, probs_away = normalized_probs(odds_home, odds_draw, odds_away)

    assert probs_draw is not None and probs_away is not None
    probs = np.column_stack([probs_home, probs_draw, probs_away])
    odds = np.column_stack([odds_home, odds_draw, odds_away])

    ls_idx = np.argmin(probs, axis=1)
    won = ls_idx == outcome
    profits = np.where(won, odds[np.arange(len(ls_idx)), ls_idx] - 1.0, -1.0)
    return float(np.mean(profits))


def gamma_logit(
    odds_home: np.ndarray,
    odds_draw: np.ndarray,
    odds_away: np.ndarray,
    outcome: np.ndarray,
) -> float:
    """
    Pendiente de regresión logit: P(fav wins) ~ logit(p_fav).

    Bajo eficiencia, la pendiente gamma = 1.
    FLB (favoritos rinden mejor) → gamma > 1.

    Parameters
    ----------
    odds_home, odds_draw, odds_away : cuotas decimales.
    outcome : resultado real (0=H, 1=D, 2=A).

    Returns
    -------
    gamma (float). NaN si no hay suficientes datos.
    """
    ph, pd_, pa = normalized_probs(odds_home, odds_draw, odds_away)
    probs = np.column_stack([ph, pd_, pa])
    fav_idx = np.argmax(probs, axis=1)
    won = (fav_idx == outcome).astype(int)
    p_fav = probs[np.arange(len(fav_idx)), fav_idx]

    # Clip para evitar ±inf en logit
    p_fav_clipped = np.clip(p_fav, 1e-6, 1.0 - 1e-6)
    logit_p = np.log(p_fav_clipped / (1.0 - p_fav_clipped))

    valid = np.isfinite(logit_p) & np.isfinite(won)
    if valid.sum() < 20:
        return float("nan")

    from sklearn.linear_model import LogisticRegression

    X = logit_p[valid].reshape(-1, 1)
    y = won[valid]
    try:
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        lr.fit(X, y)
        return float(lr.coef_[0, 0])
    except Exception:
        return float("nan")


def flb_by_decile(
    odds_home: np.ndarray,
    odds_draw: np.ndarray,
    odds_away: np.ndarray,
    outcome: np.ndarray,
    n_deciles: int = DEFAULT_N_DECILES,
) -> list[dict[str, Any]]:
    """
    Tabla de deciles de probabilidad normalizada del favorito.

    Parameters
    ----------
    odds_home, odds_draw, odds_away : cuotas decimales.
    outcome : resultado real (0=H, 1=D, 2=A).
    n_deciles : número de grupos.

    Returns
    -------
    Lista de dicts con keys: decil, n, p_impl_mean, freq_obs, roi_flat, delta.
    """
    ph, pd_, pa = normalized_probs(odds_home, odds_draw, odds_away)
    probs = np.column_stack([ph, pd_, pa])
    fav_idx = np.argmax(probs, axis=1)
    p_fav = probs[np.arange(len(fav_idx)), fav_idx]
    won = (fav_idx == outcome).astype(float)

    odds_arr = np.column_stack([odds_home, odds_draw, odds_away])
    odds_fav = odds_arr[np.arange(len(fav_idx)), fav_idx]
    profits = np.where(won > 0, odds_fav - 1.0, -1.0)

    # Deciles de probabilidad implícita del favorito
    valid_mask = np.isfinite(p_fav) & (p_fav > 0)
    p_valid = p_fav[valid_mask]
    won_valid = won[valid_mask]
    profits_valid = profits[valid_mask]

    if len(p_valid) < n_deciles:
        n_deciles = max(2, len(p_valid) // 5)
    if n_deciles < 2:
        return []

    edges = np.quantile(p_valid, np.linspace(0, 1, n_deciles + 1))
    # Evitar duplicados en edges
    edges = np.unique(edges)
    n_deciles_actual = len(edges) - 1
    if n_deciles_actual < 2:
        return []

    result: list[dict[str, Any]] = []
    for i in range(n_deciles_actual):
        lo, hi = edges[i], edges[i + 1]
        if i == n_deciles_actual - 1:
            mask = (p_valid >= lo) & (p_valid <= hi + 1e-10)
        else:
            mask = (p_valid >= lo) & (p_valid < hi)
        if mask.sum() == 0:
            continue
        p_group = p_valid[mask]
        w_group = won_valid[mask]
        pr_group = profits_valid[mask]
        result.append({
            "decil": i + 1,
            "n": int(mask.sum()),
            "p_impl_mean": round(float(p_group.mean()), 4),
            "freq_obs": round(float(w_group.mean()), 4),
            "roi_flat": round(float(pr_group.mean()), 4),
            "delta": round(float(w_group.mean() - p_group.mean()), 4),
        })
    return result


# ── Simulación Monte Carlo ────────────────────────────────────────────────────

def _simulate_roi_fav(
    probs: np.ndarray,
    odds: np.ndarray,
    outcome: np.ndarray,
    n_sim: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Simula mercados eficientes: genera outcomes con p normalizadas
    y calcula ROI del favorito en cada simulación.

    Parameters
    ----------
    probs : array (n, 3) de probabilidades normalizadas.
    odds : array (n, 3) de cuotas decimales.
    outcome : array (n,) de outcomes reales (no se usa, solo para n).
    n_sim : número de simulaciones.
    rng : generador de números aleatorios con semilla fija.

    Returns
    -------
    Array de ROI simulados (n_sim,).
    """
    n = len(probs)
    fav_idx = np.argmax(probs, axis=1)
    odds_fav = odds[np.arange(n), fav_idx]
    p_fav = probs[np.arange(n), fav_idx]

    # Generar n_sim conjuntos de outcomes desde p normalizadas
    # matrix (n_sim, n) de booleanos: ¿el favorito simulado ganó?
    # Cada fila es una simulación, cada columna un partido.
    sim_won = rng.random((n_sim, n)) < p_fav[np.newaxis, :]

    # ROI por simulación: media de (won * (odds-1) + (1-won)*(-1))
    sim_profits = np.where(sim_won, odds_fav[np.newaxis, :] - 1.0, -1.0)
    out: np.ndarray = sim_profits.mean(axis=1)
    return out


def _simulate_gamma(
    probs: np.ndarray,
    odds: np.ndarray,
    outcome: np.ndarray,
    n_sim: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Simula gamma_logit bajo el nulo de eficiencia (outcomes desde p norm).

    Vectorizado: en vez de n_sim ajustes de LogisticRegression (cuello de
    botella en el monitor), se resuelven las n_sim regresiones logísticas
    univariantes simultáneamente con Newton-Raphson (mismo estadístico que
    ``gamma_logit``: pendiente de logit(p_fav)).

    Retorna array de n_sim gammas simulados.
    """
    n = len(probs)
    fav_idx = np.argmax(probs, axis=1)
    p_fav = probs[np.arange(n), fav_idx]

    p_fav_clipped = np.clip(p_fav, 1e-6, 1.0 - 1e-6)
    logit_p = np.log(p_fav_clipped / (1.0 - p_fav_clipped))
    valid = np.isfinite(logit_p)
    if valid.sum() < 20:
        return np.full(n_sim, np.nan)

    x = logit_p[valid]
    p_valid = p_fav[valid]
    m = len(x)

    # Outcomes simulados: (n_sim, m) booleanos desde p normalizadas
    y_sim = rng.random((n_sim, m)) < p_valid[np.newaxis, :]
    y_sim = y_sim.astype(float)

    # Newton-Raphson vectorizado para regresión logística con intercepto
    # sobre la matriz de diseño Z = [1, x]. beta = (n_sim, 2).
    beta = np.zeros((n_sim, 2))
    for _ in range(15):
        lin = beta[:, 0:1] + beta[:, 1:2] * x[np.newaxis, :]  # (n_sim, m)
        # sigmoid estable sin overflow
        p_ = np.where(lin >= 0.0,
                      1.0 / (1.0 + np.exp(-np.clip(lin, 0.0, 745.0))),
                      np.exp(np.clip(lin, -745.0, 0.0)) / (1.0 + np.exp(np.clip(lin, -745.0, 0.0))))
        p_ = np.clip(p_, 1e-12, 1.0 - 1e-12)
        w = p_ * (1.0 - p_)
        resid = p_ - y_sim
        g0 = resid.sum(axis=1)                                   # (n_sim,)
        g1 = (resid * x[np.newaxis, :]).sum(axis=1)
        H00 = w.sum(axis=1)
        H01 = (w * x[np.newaxis, :]).sum(axis=1)
        H11 = (w * x[np.newaxis, :] * x[np.newaxis, :]).sum(axis=1)
        det = np.maximum(H00 * H11 - H01 * H01, 1e-12)
        d0 = (H11 * g0 - H01 * g1) / det
        d1 = (-H01 * g0 + H00 * g1) / det
        beta[:, 0] -= d0
        beta[:, 1] -= d1
        if np.max(np.abs(d1)) < 1e-6:
            break

    gammas = np.full(n_sim, np.nan)
    # Mismo criterio que el original: al menos 5 positivos y 5 negativos
    pos = y_sim.sum(axis=1)
    neg = m - pos
    ok = (pos >= 5) & (neg >= 5)
    gammas[ok] = beta[ok, 1]
    return gammas


def simulate_efficient_markets(
    probs: np.ndarray,
    odds: np.ndarray,
    outcome: np.ndarray,
    n_sim: int = DEFAULT_N_SIM,
    seed: int = DEFAULT_SEED,
    stat: str = "roi_fav",
) -> tuple[np.ndarray, float]:
    """
    Genera distribución nula del estadístico bajo eficiencia.

    Parameters
    ----------
    probs : array (n, 3) de probabilidades normalizadas.
    odds : array (n, 3) de cuotas decimales.
    outcome : array (n,) de outcomes reales.
    n_sim : número de simulaciones MC.
    seed : semilla reproducible.
    stat : ``"roi_fav"`` o ``"gamma"``.

    Returns
    -------
    (sim_values, observed_stat) : array de valores simulados y el estadístico observado.
    """
    rng = np.random.default_rng(seed)

    if stat == "roi_fav":
        observed = roi_favorite(
            odds[:, 0], odds[:, 1], odds[:, 2], outcome,
            probs[:, 0], probs[:, 1], probs[:, 2],
        )
        sim_values = _simulate_roi_fav(probs, odds, outcome, n_sim, rng)
    elif stat == "gamma":
        observed = gamma_logit(odds[:, 0], odds[:, 1], odds[:, 2], outcome)
        sim_values = _simulate_gamma(probs, odds, outcome, n_sim, rng)
    else:
        raise ValueError(f"stat desconocido: {stat!r}")

    return sim_values, observed


# ── Monitor principal ──────────────────────────────────────────────────────────

def _compute_p_value(
    sim_values: np.ndarray,
    observed: float,
    alt: str = "two-sided",
) -> float:
    """
    p-valor empírico contra la distribución simulada.

    alt="right" → FLB: fav ROI > simulado → p = P(ROI_sim >= ROI_obs)
    alt="left" → underdog profitable → p = P(ROI_sim <= ROI_obs)
    alt="two-sided" → p = 2 * min(P(left), P(right))
    """
    valid_sims = sim_values[np.isfinite(sim_values)]
    if len(valid_sims) < 10 or not np.isfinite(observed):
        return 1.0

    if alt == "right":
        return float(np.mean(valid_sims >= observed))
    elif alt == "left":
        return float(np.mean(valid_sims <= observed))
    else:
        p_right = float(np.mean(valid_sims >= observed))
        p_left = float(np.mean(valid_sims <= observed))
        return float(min(2.0 * min(p_right, p_left), 1.0))


def _group_flb_stats(
    odds_home: np.ndarray,
    odds_draw: np.ndarray,
    odds_away: np.ndarray,
    outcome_idx: np.ndarray,
    n_sim: int = DEFAULT_N_SIM,
    seed: int = DEFAULT_SEED,
    n_deciles: int = DEFAULT_N_DECILES,
) -> dict[str, Any]:
    """
    Calcula estadísticas FLB para un grupo de partidos.

    Returns
    -------
    Dict con keys: n, p_impl_mean_fav, freq_obs_fav, roi_fav,
    gamma_logit, p_value_roi, p_value_gamma, significant_95, significant_99,
    deciles.
    """
    ph, pd_, pa = normalized_probs(odds_home, odds_draw, odds_away)
    probs = np.column_stack([ph, pd_, pa])
    odds = np.column_stack([odds_home, odds_draw, odds_away])

    n = len(outcome_idx)
    fav_idx = np.argmax(probs, axis=1)
    p_fav = probs[np.arange(n), fav_idx]
    won_fav = (fav_idx == outcome_idx).astype(float)

    # Lado longshot del FLB (Risks 2021, 10.3390/risks9010022): los longshots
    # rinden PEOR de lo implícito. Longshot implícito = argmin de p normalizada.
    ls_idx = np.argmin(probs, axis=1)
    p_ls = probs[np.arange(n), ls_idx]
    won_ls = (ls_idx == outcome_idx).astype(float)
    roi_ls = roi_longshot(
        odds_home, odds_draw, odds_away, outcome_idx, ph, pd_, pa,
    )

    # ROI observado
    roi_obs = roi_favorite(
        odds_home, odds_draw, odds_away, outcome_idx, ph, pd_, pa,
    )

    # Gamma logit observado
    gamma_obs = gamma_logit(odds_home, odds_draw, odds_away, outcome_idx)

    # MC p-value para ROI
    sim_roi, roi_obs_check = simulate_efficient_markets(
        probs, odds, outcome_idx, n_sim=n_sim, seed=seed, stat="roi_fav",
    )
    p_roi = _compute_p_value(sim_roi, roi_obs_check, alt="right")

    # MC p-value para gamma (más lento, solo si n razonable)
    p_gamma = 1.0
    if n >= 50:
        sim_gamma, gamma_obs_check = simulate_efficient_markets(
            probs, odds, outcome_idx, n_sim=n_sim, seed=seed, stat="gamma",
        )
        p_gamma = _compute_p_value(sim_gamma, gamma_obs_check, alt="right")
    else:
        gamma_obs_check = gamma_obs

    # Deciles
    deciles = flb_by_decile(odds_home, odds_draw, odds_away, outcome_idx, n_deciles)

    return {
        "n": n,
        "p_impl_mean_fav": round(float(np.mean(p_fav)), 4),
        "freq_obs_fav": round(float(won_fav.mean()), 4),
        "roi_fav": round(float(roi_obs), 4),
        "roi_longshot": round(float(roi_ls), 4),
        "p_impl_mean_longshot": round(float(np.mean(p_ls)), 4),
        "freq_obs_longshot": round(float(won_ls.mean()), 4),
        "gamma_logit": round(float(gamma_obs_check), 4) if np.isfinite(gamma_obs_check) else None,
        "p_value_roi": round(float(p_roi), 4),
        "p_value_gamma": round(float(p_gamma), 4),
        "significant_95": p_roi < 0.05,
        "significant_99": p_roi < 0.01,
        "deciles": deciles,
    }


def _get_odds_columns(
    df: pd.DataFrame, odds_source: str
) -> tuple[str, str, str]:
    """
    Resuelve columnas de cuotas y prepara DataFrame.

    Parameters
    ----------
    df : DataFrame con columnas de cuotas.
    odds_source : clave de la fuente.

    Returns
    -------
    (df_filtered, col_h, col_d, col_a, prob_origin) — DataFrame filtrado y
    nombres de columnas de odds y probabilidad normalizada.
    """
    mapping = {
        "mkt_bk_b365":  ("mkt_bk_b365_h", "mkt_bk_b365_d", "mkt_bk_b365_a"),
        "mkt_bk_bw":    ("mkt_bk_bw_h",   "mkt_bk_bw_d",   "mkt_bk_bw_a"),
        "mkt_bk_wh":    ("mkt_bk_wh_h",   "mkt_bk_wh_d",   "mkt_bk_wh_a"),
        "mkt_bk_iw":    ("mkt_bk_iw_h",   "mkt_bk_iw_d",   "mkt_bk_iw_a"),
        "mkt_bk_vc":    ("mkt_bk_vc_h",   "mkt_bk_vc_d",   "mkt_bk_vc_a"),
        "mkt_avg":      ("mkt_avg_h",     "mkt_avg_d",     "mkt_avg_a"),
        "mkt_pinn":     ("mkt_pinn_h",    "mkt_pinn_d",    "mkt_pinn_a"),
        "mkt_odds":     ("mkt_odds_h",    "mkt_odds_d",    "mkt_odds_a"),
        "mkt_open":     ("mkt_open_h",    "mkt_open_d",    "mkt_open_a"),
        "mkt_close":    ("mkt_close_h",   "mkt_close_d",   "mkt_close_a"),
    }
    if odds_source not in mapping:
        raise ValueError(
            f"odds_source '{odds_source}' no reconocido. "
            f"Opciones: {', '.join(sorted(mapping.keys()))}"
        )
    ch, cd, ca = mapping[odds_source]
    for col in (ch, cd, ca):
        if col not in df.columns:
            raise ValueError(f"Columna '{col}' no encontrada en el DataFrame.")
    return ch, cd, ca


def monitor_flb(
    matches_df: pd.DataFrame,
    sectors: list[str] | None = None,
    odds_source: str = "mkt_bk_b365",
    window_size: int = DEFAULT_WINDOW_SIZE,
    n_sim: int = DEFAULT_N_SIM,
    seed: int = DEFAULT_SEED,
    min_n: int = DEFAULT_MIN_N,
    n_deciles: int = DEFAULT_N_DECILES,
) -> dict[str, Any]:
    """
    Monitor principal de FLB por liga, temporada y ventana deslizante.

    Parameters
    ----------
    matches_df : DataFrame con columnas de cuotas, 'result'/'FTR', 'season', 'date'.
    sectors : lista de sectores a analizar (si None, usa la columna 'sector'
        o analiza todo el DataFrame).
    odds_source : fuente de odds (ver ``_get_odds_columns``).
    window_size : tamaño de la ventana deslizante.
    n_sim : iteraciones Monte Carlo.
    seed : semilla reproducible.
    min_n : mínimo de muestras por grupo.
    n_deciles : número de deciles para la tabla.

    Returns
    -------
    Dict con estructura: {sectors: {sector: {seasons: {...}, windows: [...], summary: {...}}}, summary_global: {...}}.
    """
    ch, cd, ca = _get_odds_columns(matches_df, odds_source)

    # Resolver columnas de resultado
    if "result" in matches_df.columns:
        outcome_col = "result"
    elif "FTR" in matches_df.columns:
        outcome_col = "FTR"
    else:
        raise ValueError("No se encontró columna de resultado ('result' o 'FTR').")

    # Resolver columnas de temporada
    season_col = "season" if "season" in matches_df.columns else None
    date_col = "date" if "date" in matches_df.columns else None

    # Resolver columnas de competición
    comp_col = "sector" if "sector" in matches_df.columns else None

    report: dict[str, Any] = {
        "generated_at": pd.Timestamp.now(tz="UTC").isoformat(),
        "method": "normalized_probs_logit_mc",
        "odds_source": odds_source,
        "n_sim": n_sim,
        "window_size": window_size,
        "min_n": min_n,
        "sectors": {},
        "summary_global": {},
    }

    # Determinar ligas a analizar
    if sectors is None:
        if comp_col is not None:
            sectors = sorted(matches_df[comp_col].unique().tolist())
        else:
            sectors = ["all"]

    for sector in sectors:
        if comp_col is not None and len(sectors) > 1:
            lg_df = matches_df[matches_df[comp_col] == sector].copy()
        elif comp_col is not None:
            lg_df = matches_df.copy()
        else:
            lg_df = matches_df.copy()

        if len(lg_df) == 0:
            continue

        sector_result: dict[str, Any] = {
            "seasons": {},
            "windows": [],
            "summary": {},
        }

        # ── Por temporada ──────────────────────────────────────────────
        if season_col is not None and season_col in lg_df.columns:
            for season_val in sorted(lg_df[season_col].unique()):
                s_df = lg_df[lg_df[season_col] == season_val].copy()
                if len(s_df) < min_n:
                    continue

                odds_h = s_df[ch].to_numpy(dtype=float)
                odds_d = s_df[cd].to_numpy(dtype=float)
                odds_a = s_df[ca].to_numpy(dtype=float)
                outcome = _outcome_index(s_df[outcome_col].to_numpy())
                valid = np.isfinite(odds_h) & np.isfinite(odds_d) & np.isfinite(odds_a) & (outcome >= 0)
                if valid.sum() < min_n:
                    continue

                stats = _group_flb_stats(
                    odds_h[valid], odds_d[valid], odds_a[valid], outcome[valid],
                    n_sim=n_sim, seed=seed, n_deciles=n_deciles,
                )
                sector_result["seasons"][str(season_val)] = stats

        # ── Ventanas deslizantes ───────────────────────────────────────
        # Ordenar por fecha para ventanas
        if date_col is not None and date_col in lg_df.columns:
            lg_df_sorted = lg_df.sort_values(date_col).reset_index(drop=True)
        elif season_col is not None:
            lg_df_sorted = lg_df.sort_values([season_col]).reset_index(drop=True)
        else:
            lg_df_sorted = lg_df.reset_index(drop=True)

        step = max(1, window_size // 2)
        n_total = len(lg_df_sorted)
        if n_total >= window_size:
            for start in range(0, n_total - window_size + 1, step):
                w_df = lg_df_sorted.iloc[start : start + window_size]
                odds_h = w_df[ch].to_numpy(dtype=float)
                odds_d = w_df[cd].to_numpy(dtype=float)
                odds_a = w_df[ca].to_numpy(dtype=float)
                outcome = _outcome_index(w_df[outcome_col].to_numpy())
                valid = np.isfinite(odds_h) & np.isfinite(odds_d) & np.isfinite(odds_a) & (outcome >= 0)
                if valid.sum() < min_n:
                    continue

                stats = _group_flb_stats(
                    odds_h[valid], odds_d[valid], odds_a[valid], outcome[valid],
                    n_sim=n_sim, seed=seed, n_deciles=n_deciles,
                )
                # Añadir metadata de ventana
                window_meta: dict[str, Any] = {
                    "start_idx": int(start),
                    "end_idx": int(start + window_size),
                    "start_date": str(w_df[date_col].iloc[0]) if date_col in w_df.columns else None,
                    "end_date": str(w_df[date_col].iloc[-1]) if date_col in w_df.columns else None,
                }
                window_meta.update({k: v for k, v in stats.items() if k != "deciles"})
                sector_result["windows"].append(window_meta)

        # ── Resumen por liga ───────────────────────────────────────────
        seasons = sector_result["seasons"]
        windows = sector_result["windows"]
        n_seasons = len(seasons)
        sig95_count = sum(1 for s in seasons.values() if s.get("significant_95"))
        sig99_count = sum(1 for s in seasons.values() if s.get("significant_99"))
        avg_gamma = (
            np.mean([s["gamma_logit"] for s in seasons.values()
                     if s.get("gamma_logit") is not None])
            if seasons else float("nan")
        )
        avg_roi = (
            np.mean([s["roi_fav"] for s in seasons.values()])
            if seasons else float("nan")
        )
        ls_rois = [s["roi_longshot"] for s in seasons.values()
                   if s.get("roi_longshot") is not None]
        avg_roi_ls = float(np.mean(ls_rois)) if ls_rois else float("nan")
        avg_p = (
            np.mean([s["p_value_roi"] for s in seasons.values()])
            if seasons else float("nan")
        )

        if n_seasons == 0:
            verdict = "sin datos suficientes"
        elif sig95_count / n_seasons >= 0.3:
            verdict = "ineficiente (FLB)"
        elif sig95_count / n_seasons >= 0.15:
            verdict = "posiblemente ineficiente"
        else:
            verdict = "eficiente"

        sector_result["summary"] = {
            "n_seasons": n_seasons,
            "n_windows": len(windows),
            "pct_seasons_significant_95": round(
                (sig95_count / n_seasons * 100) if n_seasons > 0 else 0.0, 1
            ),
            "pct_seasons_significant_99": round(
                (sig99_count / n_seasons * 100) if n_seasons > 0 else 0.0, 1
            ),
            "avg_gamma": round(float(avg_gamma), 4) if np.isfinite(avg_gamma) else None,
            "avg_roi_fav": round(float(avg_roi), 4) if np.isfinite(avg_roi) else None,
            "avg_roi_longshot": round(float(avg_roi_ls), 4) if np.isfinite(avg_roi_ls) else None,
            "avg_p_value": round(float(avg_p), 4) if np.isfinite(avg_p) else None,
            "verdict": verdict,
        }

        report["sectors"][sector] = sector_result

    # ── Resumen global ─────────────────────────────────────────────────
    sectors_reported = report["sectors"]
    n_total_sectors = len(sectors_reported)
    sectors_flb = [
        lg for lg, data in sectors_reported.items()
        if data["summary"].get("verdict", "").startswith("ineficiente")
    ]
    report["summary_global"] = {
        "n_sectors": n_total_sectors,
        "n_sectors_with_flb": len(sectors_flb),
        "sectors_significant": sectors_flb,
    }

    return report
