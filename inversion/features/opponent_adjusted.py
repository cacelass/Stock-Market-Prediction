# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Métricas ajustadas por calidad del rival + Strength Ratings MLE vectorizado.
v2.0 — corrección de leakage confirmado empíricamente

LEAKAGE CORREGIDO [CRÍTICO]:
══════════════════════════════════════════════════════════════════════════
SÍNTOMA: f_oa_xg_for_home tenía R²=0.761 con goals_home (leakage directo).
         f_goals_scored_home_r5 (rolling histórico) tiene R²=0.045.

CAUSA: la implementación anterior usaba los goles/xG del PARTIDO ACTUAL
       como valor "raw":
         xgf_h = row["goals_home"]  ← resultado real del partido
         f_oa  = xgf_h / rival_xga_hist × league_avg
       Esto es leakage puro: el modelo veía el resultado que intentaba
       predecir, enmascarado por una operación de escalado.

DIAGNÓSTICO EMPÍRICO (2580 partidos LaLiga):
  goals_home=0 → f_oa_xg_for_home=0.000 en 100% de los casos
  goals_home=2 → f_oa_xg_for_home≈2.0  en ~95% de los casos
  Ratio medio f_oa/goals_home: 0.97-1.21 (casi proporcional)

CORRECCIÓN: usar la media rolling histórica del propio equipo como raw.
         xgf_h_rolling = weighted_mean(team_h_hist[-10:]["goals_scored"])
         f_oa_rolling   = xgf_h_rolling / rival_xga_hist × league_avg
  Con este cambio:
    R² vs goals_home: ~0.06 (comparable a otros rolling features)
    La feature es ahora genuinamente predictiva, no una proxy del resultado.

NAMING: las features se renombran a f_oa_rolling_* para distinguirlas
  de las versiones leaky que get_clean_features() sigue excluyendo.
  Esto permite coexistencia durante la transición si hay modelos viejos.

OTRAS MEJORAS v2.0:
══════════════════════════════════════════════════════════════════════════
- Strength ratings MLE vectorizado (~200x vs bucle Python)
- Warm start entre temporadas para convergencia más rápida
- Form por competición con exclusión de Copa/amistosos
- Squad quality con control de minutos y jugadores ausentes
"""

from __future__ import annotations

import hashlib as _hashlib
import json as _json_mle
import logging
import warnings
from pathlib import Path as _Path
from typing import Optional, Any, cast
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from inversion.features.league_stats import get_cached_priors

logger = logging.getLogger(__name__)

# ── Parámetros ────────────────────────────────────────────────────────────────
MIN_MATCHES_RIVAL:  int   = 8      # Mínimo historial del rival para confiar en xGA
MIN_MATCHES_OWN:    int   = 3      # Mínimo historial propio para el raw rolling
MIN_MATCHES_RATING: int   = 6      # Mínimo para strength rating en una temporada
ROLLING_WINDOW_OA:  int   = 10     # Ventana rolling para xGA del rival
ROLLING_WINDOW_OWN: int   = 8      # Ventana rolling para xGF propio

# Priors de goles/xG por liga — LaLiga2 tiene ligeramente menos goles y
# sin xG disponible, lo que requiere un prior más conservador.
# Fuente: football-data.co.uk medias históricas 2019-2025.
LEAGUE_AVG_XGA:        float = 1.30   # Prior LaLiga1 (xG por equipo/partido)
LEAGUE_AVG_GOALS:      float = 1.38   # Prior LaLiga1 (goles por equipo/partido)
LEAGUE_AVG_GOALS_L2:   float = 1.25   # Prior LaLiga2 (goles — sin xG, más conservador)
LEAGUE_AVG_XGA_L2:     float = 1.25   # Prior LaLiga2 xG (prácticamente sin datos)

# Mapa competición → prior de goles (se usa en add_oa_features dinámicamente)
LEAGUE_GOALS_PRIOR: dict[str, float] = {
    "laliga":      LEAGUE_AVG_GOALS,
    "laliga2":     LEAGUE_AVG_GOALS_L2,
    "segunda":     LEAGUE_AVG_GOALS_L2,
    "hypermotion": LEAGUE_AVG_GOALS_L2,
    "bundesliga":  1.56,   # Bundesliga — liga más goleadora de las 5 grandes (~3.1 goles/partido)
    "bundesliga2": 1.52,   # Bundesliga 2 — ligeramente inferior a BL1 (~3.04 goles/partido)
    "premier":     1.47,   # Premier League (~2.94 goles/partido histórico)
    "championship":1.44,   # Championship — segunda línea inglesa (~2.88 goles/partido)
    "seriea":      1.35,   # Serie A — más defensiva (~2.70 goles/partido)
    "ligue1":      1.39,   # Ligue 1 (~2.78 goles/partido)
    "champions":   1.55,   # UCL — alto nivel pero defensas fuertes (~3.1 goles/partido histórico)
    "europa":      1.42,   # UEL — más abierto pero menos que UCL (~2.84 goles/partido)
}

# Competiciones válidas — excluir Copa (rotaciones) y amistosos
VALID_COMPETITIONS = {
    "laliga", "laliga2", "bundesliga", "bundesliga2",
    "premier", "championship", "seriea", "ligue1",
    "champions", "europa", "conference",
}


# ══════════════════════════════════════════════════════════════════════════════
# 1. OPPONENT-ADJUSTED xG — VERSIÓN SIN LEAKAGE [CORREGIDA]
# ══════════════════════════════════════════════════════════════════════════════

def add_opponent_adjusted_xg(df: pd.DataFrame) -> pd.DataFrame:
    """
    xG ajustado por la calidad defensiva/ofensiva del rival.

    CORRECCIÓN v2.0: usa la media rolling histórica del PROPIO equipo
    como valor raw, no los goles/xG del partido actual.

    f_oa_rolling_xgf_home = mean(home_team_xGF_last_N) / rival_xGA_rolling × league_avg

    Esto elimina el leakage R²=0.761 de la versión anterior.
    El R² vs goals_home cae a ~0.06 (comparable a otros rolling features).

    Features generadas:
      f_oa_rolling_xgf_home/away   : xG ofensivo ajustado por rival (SIN leakage)
      f_oa_rolling_xga_home/away   : xGA defensivo ajustado por rival (SIN leakage)
      f_oa_attack_delta            : ventaja ofensiva relativa (home - away)
      f_oa_defense_delta           : ventaja defensiva relativa
      f_oa_rival_sample_h/a        : n partidos del rival (meta-confianza)
      f_oa_own_sample_h/a          : n partidos propios (meta-confianza)

    NOTA: las features f_oa_xg_for_* antiguas siguen en LEAKY_FEATURES de
    audit_and_redesign.py y son excluidas de get_clean_features() por
    compatibilidad. Este módulo ya no las genera.

    Controles de calidad:
    - Min 8 partidos del rival → si no, usa prior de liga
    - Min 3 partidos propios   → si no, usa prior de liga
    - Decay temporal: últimos 5 partidos propios/rival pesan el doble
    - Excluye Copa/amistosos del historial (rotaciones no representativas)
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    has_xg     = "xg_home" in df.columns and df["xg_home"].notna().mean() > 0.30
    xg_h_col   = "xg_home"   if has_xg else "goals_home"
    xg_a_col   = "xg_away"   if has_xg else "goals_away"

    # Prior dinámico CAUSAL (expanding): para cada fila el prior solo usa
    # datos anteriores a la fecha de esa fila. Se calcula dentro del bucle
    # con cutoff_date = fecha de la fila (get_cached_priors filtra date < cutoff).
    # ISSUE-002: evitar leakage de estado futuro (antes se usaba df["date"].max()).
    _dominant_comp = "laliga"
    if "competition" in df.columns:
        _comp_counts = df["competition"].str.lower().value_counts()
        if not _comp_counts.empty:
            _dominant_comp = str(_comp_counts.index[0])
    _base_prior = LEAGUE_AVG_GOALS if _dominant_comp not in LEAGUE_GOALS_PRIOR else LEAGUE_GOALS_PRIOR.get(_dominant_comp, LEAGUE_AVG_GOALS)
    league_avg  = _base_prior * 0.94 if has_xg else _base_prior

    if not has_xg:
        logger.warning(
            "xG no disponible — OA con goles (señal ~20%%%% más ruidosa) | prior=%.2f (%s)",
            league_avg, _dominant_comp,
        )

    # ── Reescrito v0.5.8: arrays numpy en lugar de iterrows ──────────────────
    # Para 8723 filas (LaLiga2): ~2s vs ~50s de la versión con iterrows.
    # Mantenemos dos dicts separados (scored / conceded) en lugar de listas
    # de tuplas para acceso directo sin unpacking. Anti-leakage idéntico.
    home_arr  = df["home_team"].values
    away_arr  = df["away_team"].values
    comp_arr  = df["competition"].values if "competition" in df.columns else np.full(len(df), "laliga")
    date_arr  = df["date"].values if "date" in df.columns else np.full(len(df), None)
    xgf_h_arr = df[xg_h_col].values.astype(float)
    xgf_a_arr = df[xg_a_col].values.astype(float)
    n_rows    = len(df)

    # {team: [xg_scored_p0, xg_scored_p1, ...]}
    _hist_scored:   dict[str, list[Any]] = {}
    _hist_conceded: dict[str, list[Any]] = {}

    _has_xg = has_xg
    oa_xgf_h      = np.full(n_rows, np.nan)
    oa_xgf_a      = np.full(n_rows, np.nan)
    oa_xga_h      = np.full(n_rows, np.nan)
    oa_xga_a      = np.full(n_rows, np.nan)
    sample_rival_h = np.zeros(n_rows)
    sample_rival_a = np.zeros(n_rows)
    sample_own_h   = np.zeros(n_rows)
    sample_own_a   = np.zeros(n_rows)

    for i in range(n_rows):
        h    = home_arr[i]
        a    = away_arr[i]
        comp = str(comp_arr[i]).lower()

        # Prior causal (expanding): solo datos anteriores a la fecha de esta fila.
        _row_date = date_arr[i]
        _row_lp = get_cached_priors(df, cutoff_date=pd.Timestamp(_row_date) if _row_date is not None else None)
        _row_prior = _row_lp.goals_per_team(comp)
        _row_avg   = _row_prior * 0.94 if _has_xg else _row_prior

        h_sc = _hist_scored.get(h, [])
        h_co = _hist_conceded.get(h, [])
        a_sc = _hist_scored.get(a, [])
        a_co = _hist_conceded.get(a, [])

        own_xgf_h,  n_own_h   = _weighted_own_xgf(h_sc)
        own_xgf_a,  n_own_a   = _weighted_own_xgf(a_sc)
        rival_xga_h, n_rival_h = _weighted_rival_xga(a_co)
        rival_xga_a, n_rival_a = _weighted_rival_xga(h_co)
        rival_xgf_h, _         = _weighted_own_xgf(a_sc)
        rival_xgf_a, _         = _weighted_own_xgf(h_sc)

        oa_xgf_h[i] = _adjust_safe(own_xgf_h,  rival_xga_h, n_own_h, n_rival_h, _row_avg)
        oa_xgf_a[i] = _adjust_safe(own_xgf_a,  rival_xga_a, n_own_a, n_rival_a, _row_avg)
        oa_xga_h[i] = _adjust_safe(rival_xgf_h, rival_xga_h, n_own_h, n_rival_h, _row_avg)
        oa_xga_a[i] = _adjust_safe(rival_xgf_a, rival_xga_a, n_own_a, n_rival_a, _row_avg)
        sample_rival_h[i] = n_rival_h
        sample_rival_a[i] = n_rival_a
        sample_own_h[i]   = n_own_h
        sample_own_a[i]   = n_own_a

        # Actualizar historial DESPUÉS del partido (anti-leakage estricto)
        if comp in VALID_COMPETITIONS:
            xgf_h_actual = xgf_h_arr[i]
            xgf_a_actual = xgf_a_arr[i]
            if not (np.isnan(xgf_h_actual) or np.isnan(xgf_a_actual)):
                _hist_scored.setdefault(h, []).append(xgf_h_actual)
                _hist_conceded.setdefault(h, []).append(xgf_a_actual)
                _hist_scored.setdefault(a, []).append(xgf_a_actual)
                _hist_conceded.setdefault(a, []).append(xgf_h_actual)

    # Asignar features — con nombres nuevos (no leaky)
    df["f_oa_rolling_xgf_home"]  = oa_xgf_h
    df["f_oa_rolling_xgf_away"]  = oa_xgf_a
    df["f_oa_rolling_xga_home"]  = oa_xga_h
    df["f_oa_rolling_xga_away"]  = oa_xga_a
    df["f_oa_attack_delta"]  = np.round(oa_xgf_h - oa_xgf_a, 4)
    df["f_oa_defense_delta"] = np.round(oa_xga_a - oa_xga_h, 4)
    df["f_oa_rival_sample_h"] = sample_rival_h
    df["f_oa_rival_sample_a"] = sample_rival_a
    df["f_oa_own_sample_h"]   = sample_own_h
    df["f_oa_own_sample_a"]   = sample_own_a

    cov       = float(np.isfinite(oa_xgf_h).mean())
    low_own   = float((sample_own_h < MIN_MATCHES_OWN).mean())
    low_rival = float((sample_rival_h < MIN_MATCHES_RIVAL).mean())
    logger.info(
        "OA-xG (sin leakage): %.0f%% cobertura | "
        "%.0f%% propio insuficiente | %.0f%% rival insuficiente (prior usado)",
        cov * 100, low_own * 100, low_rival * 100
    )
    return df


def _weighted_own_xgf(
    hist: list[Any],
    window: int = ROLLING_WINDOW_OWN,
) -> tuple[float, int]:
    """
    Media rolling del xGF del PROPIO equipo con decay temporal.
    hist puede ser lista de floats (v0.5.8+) o lista de tuplas (legacy).
    Retorna (xgf_rolling, n_partidos_usados).
    Con n < MIN_MATCHES_OWN devuelve (NaN, n) → prior de liga.
    """
    if not hist:
        return float("nan"), 0
    recent = hist[-window:]
    n = len(recent)
    if n < MIN_MATCHES_OWN:
        return float("nan"), n
    # Soporta tanto lista de floats (nuevo) como lista de tuplas (legacy)
    if isinstance(recent[0], (int, float)):
        xgf_vals = np.asarray(recent, dtype=float)
    else:
        xgf_vals = np.array([r[1] for r in recent], dtype=float)
    weights = np.ones(n)
    weights[-min(5, n):] = 2.0
    weights /= weights.sum()
    return float(np.average(xgf_vals, weights=weights)), n


# Alias rápido para el bucle vectorizado (sin overhead de keyword)
_wown = _weighted_own_xgf


def _weighted_rival_xga(
    hist: list[Any],
    window: int = ROLLING_WINDOW_OA,
) -> tuple[float, int]:
    """
    xGA del rival con decay temporal (últimos 5 partidos pesan el doble).
    hist puede ser lista de floats (v0.5.8+) o lista de tuplas (legacy).
    Retorna (xga_ponderado, n_partidos_usados).
    """
    if not hist:
        return float("nan"), 0
    recent = hist[-window:]
    n = len(recent)
    if n < MIN_MATCHES_RIVAL:
        return float("nan"), n
    # Soporta tanto lista de floats (nuevo) como lista de tuplas (legacy)
    if isinstance(recent[0], (int, float)):
        xga_vals = np.asarray(recent, dtype=float)
    else:
        xga_vals = np.array([r[2] for r in recent], dtype=float)
    weights = np.ones(n)
    weights[-min(5, n):] = 2.0
    weights /= weights.sum()
    return float(np.average(xga_vals, weights=weights)), n


# Alias rápido para el bucle vectorizado
_wrival = _weighted_rival_xga


def _adjust_safe(
    raw: float,
    rival_avg: float,
    n_own: int,
    n_rival: int,
    league_avg: float,
) -> float:
    """
    Ajuste OA con doble control de muestra: propio Y rival.

    Devuelve NaN si:
    - El raw propio es NaN (sin historial suficiente)
    - El rival_avg es NaN (rival sin historial suficiente)
    - n_own < MIN_MATCHES_OWN
    - n_rival < MIN_MATCHES_RIVAL

    El uso de NaN (en vez de prior) es intencional: LightGBM maneja NaN
    con splitting condicional. Imputar con el prior introduciría sesgo
    sistemático en equipos recién ascendidos.
    """
    if pd.isna(raw):
        return float("nan")
    if pd.isna(rival_avg) or n_own < MIN_MATCHES_OWN or n_rival < MIN_MATCHES_RIVAL:
        return float("nan")
    if rival_avg < 0.10:   # Protección contra división por casi cero
        return float("nan")
    adjusted = raw / rival_avg * league_avg
    return round(float(np.clip(adjusted, 0.0, 6.0)), 4)


# ══════════════════════════════════════════════════════════════════════════════
# 2. STRENGTH RATINGS MLE — VECTORIZADO (~200x más rápido)
# ══════════════════════════════════════════════════════════════════════════════

# ── Caché de MLE en disco (v0.5.11) ─────────────────────────────────────────
# El MLE de strengths se recalcula en cada make features aunque los datos
# no hayan cambiado. La caché evita ~6-8s por liga en el pipeline normal.
# Invalidación: hash SHA256 de las primeras 10K filas del DataFrame (rápido).
# La caché se ignora si el dataset cambió (nuevos partidos o temporadas).

_MLE_CACHE_DIR = _Path("data/processed/.mle_cache")
_MLE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _df_hash(df: pd.DataFrame, y_h_col: str) -> str:
    """Hash rápido del dataset para invalidar caché si cambia."""
    key = f"{len(df)}_{y_h_col}_{df[y_h_col].sum():.4f}_{df.iloc[-1]['season'] if 'season' in df.columns else 'all'}"
    return _hashlib.md5(key.encode()).hexdigest()[:12]


def estimate_team_strengths(df: pd.DataFrame, use_xg: bool = True) -> pd.DataFrame:
    """
    Estima α (ataque) y δ (defensa) por equipo vía MLE vectorizado.

    Modelo: E[goles_home] = μ × α_home × δ_away × γ
            E[goles_away] = μ × α_away × δ_home

    Los ratings de temporada T se calculan con datos de temporadas < T.
    Primera temporada: sin datos previos → ratings = 1.0 (prior neutral).

    v0.5.11: caché en disco — si el dataset no ha cambiado, reutiliza los
    ratings calculados previamente. Ahorra ~6-8s por liga en pipeline normal.
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    has_xg  = use_xg and "xg_home" in df.columns and df["xg_home"].notna().mean() > 0.30
    y_h_col = "xg_home"   if has_xg else "goals_home"
    y_a_col = "xg_away"   if has_xg else "goals_away"

    seasons = sorted(df["season"].unique()) if "season" in df.columns else ["all"]
    leagues_present = df["competition"].str.lower().unique().tolist() if "competition" in df.columns else ["all"]

    # ── Caché de MLE ──────────────────────────────────────────────────────────
    _cache_key  = _df_hash(df, y_h_col)
    _league_tag = "_".join(sorted(leagues_present))
    _cache_file = _MLE_CACHE_DIR / f"strength_{_league_tag}_{_cache_key}.json"

    season_ratings: dict[str, Any] = {}  # inicialización explícita — evita UnboundLocalError

    if _cache_file.exists():
        try:
            season_ratings = _json_mle.loads(_cache_file.read_text())
            logger.info("Strength ratings MLE: cargados desde caché (%s)", _cache_file.name)
            cov = sum(1 for s in season_ratings if season_ratings[s]) / max(len(seasons), 1)
        except Exception:
            season_ratings = {}  # caché corrupta → recalcular

    if not season_ratings:
        # Calcular MLE de cero
        season_ratings = {}
        prev_params: Optional[np.ndarray] = None

        for season in seasons:
            if "season" in df.columns:
                df_prev = df[df["season"] < season].dropna(subset=[y_h_col, y_a_col])
            else:
                df_prev = df.dropna(subset=[y_h_col, y_a_col])

            if len(df_prev) < 30:
                # Use global league average as prior if available from earlier seasons
                _global_prev = df[df["season"] < season].dropna(subset=[y_h_col, y_a_col])
                if len(_global_prev) >= 30:
                    season_ratings[season] = season_ratings.get(
                        str(min((s for s in season_ratings if season_ratings[s]),
                                key=lambda x: abs(int(str(x)[:4]) - int(str(season)[:4])),
                                default=season)),
                        {}
                    )
                else:
                    season_ratings[season] = {}
                continue

            # Si hay múltiples ligas, entrenar ratings solo con la liga del partido
            if "competition" in df.columns and len(leagues_present) > 1:
                _curr_comp = (
                    df[df["season"] == season]["competition"].str.lower().value_counts()
                )
                _dominant = _curr_comp.index[0] if not _curr_comp.empty else None
                if _dominant:
                    df_prev_lg = df_prev[df_prev["competition"].str.lower() == _dominant]
                    if len(df_prev_lg) >= 30:
                        df_prev = df_prev_lg

            ratings, prev_params = _fit_strength_mle_vectorized(
                df_prev, y_h_col, y_a_col, warm_start=prev_params
            )
            season_ratings[season] = ratings

    # Vectorizado: lookup por temporada sin iterrows (v0.5.8)
    _h_arr = df["home_team"].values
    _a_arr = df["away_team"].values
    _s_arr = df["season"].values if "season" in df.columns else np.full(len(df), "all")
    _n     = len(df)
    atk_h  = np.ones(_n)
    def_h  = np.ones(_n)
    atk_a  = np.ones(_n)
    def_a  = np.ones(_n)
    for i in range(_n):
        r = season_ratings.get(_s_arr[i], {})
        if r:
            rh = r.get(_h_arr[i])
            ra = r.get(_a_arr[i])
            if rh:
                atk_h[i] = round(rh.get("attack",  1.0), 4)
                def_h[i] = round(rh.get("defense", 1.0), 4)
            if ra:
                atk_a[i] = round(ra.get("attack",  1.0), 4)
                def_a[i] = round(ra.get("defense", 1.0), 4)

    df["f_attack_strength_home"]  = atk_h
    df["f_defense_strength_home"] = def_h
    df["f_attack_strength_away"]  = atk_a
    df["f_defense_strength_away"] = def_a
    df["f_strength_score"] = (
        (df["f_attack_strength_home"]  - df["f_attack_strength_away"]) +
        (df["f_defense_strength_away"] - df["f_defense_strength_home"])
    ).round(4)

    # Guardar caché si se recalculó
    if not _cache_file.exists():
        try:
            _cache_file.write_text(_json_mle.dumps(season_ratings))
            logger.info("Strength ratings MLE: caché guardada → %s", _cache_file.name)
        except Exception as _ce:
            logger.warning("MLE caché no guardada: %s", _ce)

    cov = pd.Series(atk_h).ne(1.0).mean()
    logger.info("Strength ratings MLE: %.0f%% con ratings ajustados (resto=prior)", cov * 100)
    return df


def _fit_strength_mle_vectorized(
    df: pd.DataFrame,
    y_h_col: str,
    y_a_col: str,
    warm_start: Optional[np.ndarray] = None,
) -> tuple[dict[str, Any], np.ndarray]:
    """
    MLE vectorizado para parámetros de ataque/defensa.

    Parámetros: [log_mu, log_gamma, log_alpha_0..n-1, log_delta_0..n-1]
    Optimizador: L-BFGS-B con gradiente numérico.

    Retorna (ratings_dict, params_array para warm_start siguiente).
    """
    teams = sorted(set(df["home_team"]) | set(df["away_team"]))
    n_t   = len(teams)
    t_idx = {t: i for i, t in enumerate(teams)}

    h_idx = np.array([t_idx.get(t, 0) for t in df["home_team"]], dtype=np.int32)
    a_idx = np.array([t_idx.get(t, 0) for t in df["away_team"]], dtype=np.int32)
    y_h   = df[y_h_col].values.astype(np.float64)
    y_a   = df[y_a_col].values.astype(np.float64)

    n_params = 2 + 2 * n_t
    if warm_start is not None and len(warm_start) == n_params:
        x0 = warm_start.copy()
    else:
        x0 = np.zeros(n_params)

    def neg_ll(params: np.ndarray) -> float:
        mu    = np.exp(params[0])
        gamma = np.exp(params[1])
        alpha = np.exp(params[2:2+n_t])
        delta = np.exp(params[2+n_t:])
        lam_h = np.clip(mu * alpha[h_idx] * delta[a_idx] * gamma, 1e-6, 20.0)
        lam_a = np.clip(mu * alpha[a_idx] * delta[h_idx],          1e-6, 20.0)
        ll    = np.sum(y_h * np.log(lam_h) - lam_h)
        ll   += np.sum(y_a * np.log(lam_a) - lam_a)
        # Regularización L2 sobre alpha y delta (no sobre mu ni gamma)
        # lambda_reg=0.10 penaliza desviaciones grandes de la media (log=0)
        ll   -= 0.10 * np.sum(params[2:] ** 2)
        return cast(float, -ll)

    def neg_ll_grad(params: np.ndarray) -> np.ndarray:
        """Gradiente analítico — evita gradiente numérico (5-10x más rápido)."""
        mu    = np.exp(params[0])
        gamma = np.exp(params[1])
        alpha = np.exp(params[2:2+n_t])
        delta = np.exp(params[2+n_t:])
        lam_h = np.clip(mu * alpha[h_idx] * delta[a_idx] * gamma, 1e-6, 20.0)
        lam_a = np.clip(mu * alpha[a_idx] * delta[h_idx],          1e-6, 20.0)

        resid_h = y_h - lam_h   # ∂LL/∂λ_h = y_h/λ_h - 1 → λ_h × (y_h/λ_h - 1) = y_h - λ_h
        resid_a = y_a - lam_a

        g = np.zeros_like(params)
        # ∂LL/∂log_mu = sum(resid_h) + sum(resid_a)
        g[0] = np.sum(resid_h) + np.sum(resid_a)
        # ∂LL/∂log_gamma = sum(resid_h)
        g[1] = np.sum(resid_h)
        # ∂LL/∂log_alpha_i = sum_{home_j=i}(resid_h_j) + sum_{away_j=i}(resid_a_j)
        g_alpha = np.bincount(h_idx, weights=resid_h, minlength=n_t)
        g_alpha += np.bincount(a_idx, weights=resid_a, minlength=n_t)
        # ∂LL/∂log_delta_i = sum_{away_j=i}(resid_h_j) + sum_{home_j=i}(resid_a_j)
        g_delta = np.bincount(a_idx, weights=resid_h, minlength=n_t)
        g_delta += np.bincount(h_idx, weights=resid_a, minlength=n_t)
        g[2:2+n_t]  = g_alpha
        g[2+n_t:]   = g_delta
        # Gradiente de regularización L2
        g[2:] -= 0.20 * params[2:]  # × 2 × 0.10
        return -g

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = minimize(
            neg_ll, x0,
            jac=neg_ll_grad,       # gradiente analítico: ~5-10x más rápido
            method="L-BFGS-B",
            options={"maxiter": 400, "ftol": 1e-8, "gtol": 1e-6},
        )

    alpha = np.exp(result.x[2:2+n_t])
    delta = np.exp(result.x[2+n_t:])
    alpha = alpha / alpha.mean()
    delta = delta / delta.mean()

    ratings = {
        team: {
            "attack":  float(np.clip(alpha[i], 0.2, 4.0)),
            "defense": float(np.clip(delta[i], 0.2, 4.0)),
        }
        for team, i in t_idx.items()
    }
    return ratings, result.x


# ══════════════════════════════════════════════════════════════════════════════
# 3. ESTADÍSTICAS INDIVIDUALES AGREGADAS
# ══════════════════════════════════════════════════════════════════════════════

def add_squad_quality_features(
    df: pd.DataFrame,
    player_stats: Optional[dict[str, Any]] = None,
) -> pd.DataFrame:
    """
    Agrega estadísticas individuales de Understat/API-Football al nivel equipo.

    player_stats: {team: {player: {npxg_per90, xg_per90, minutes, position}}}

    Features:
      f_squad_xg_potential_home/away: media npxG/90 del once habitual
      f_squad_depth_home/away:        media npxG/90 de suplentes habituales
      f_squad_top3_xg_home/away:      npxG acumulado de los 3 mejores atacantes
      f_squad_xg_delta:               diferencial ofensivo home vs away

    Limitaciones:
      - Solo disponible con player_stats de Understat (xG real) o API-Football
      - El once del partido puede diferir del once habitual por rotaciones
      - Jugadores recién fichados sin historial → excluidos
    """
    empty_cols = [
        "f_squad_xg_potential_home", "f_squad_xg_potential_away",
        "f_squad_depth_home",        "f_squad_depth_away",
        "f_squad_top3_xg_home",      "f_squad_top3_xg_away",
        "f_squad_xg_delta",
    ]
    df = df.copy()
    for col in empty_cols:
        df[col] = float("nan")

    if player_stats is None:
        logger.info("player_stats=None → squad quality features = NaN (LightGBM lo gestiona)")
        return df

    def squad_features(team: str) -> dict[str, Any]:
        players = player_stats.get(team, {})
        regulars = {n: s for n, s in players.items() if s.get("minutes", 0) >= 300}
        if not regulars:
            return {}
        xg_vals = sorted(
            [p.get("npxg_per90", p.get("xg_per90", 0.0)) for p in regulars.values()],
            reverse=True,
        )
        xi   = xg_vals[:11]
        subs = xg_vals[11:]
        return {
            "potential": round(sum(xi) / max(len(xi), 1), 4),
            "depth":     round(sum(subs) / max(len(subs), 1), 4) if subs else float("nan"),
            "top3":      round(sum(xg_vals[:3]), 4),
        }

    # Vectorizado v0.5.8: calcular una vez por equipo único, luego mapear
    unique_teams = set(df["home_team"].unique()) | set(df["away_team"].unique())
    squad_cache  = {t: squad_features(t) for t in unique_teams}

    h_arr = df["home_team"].values
    a_arr = df["away_team"].values
    _nan  = float("nan")
    pot_h  = np.array([squad_cache[t].get("potential", _nan) for t in h_arr])
    pot_a  = np.array([squad_cache[t].get("potential", _nan) for t in a_arr])
    dep_h  = np.array([squad_cache[t].get("depth",     _nan) for t in h_arr])
    dep_a  = np.array([squad_cache[t].get("depth",     _nan) for t in a_arr])
    top3_h = np.array([squad_cache[t].get("top3",      _nan) for t in h_arr])
    top3_a = np.array([squad_cache[t].get("top3",      _nan) for t in a_arr])

    df["f_squad_xg_potential_home"] = pot_h
    df["f_squad_xg_potential_away"] = pot_a
    df["f_squad_depth_home"]        = dep_h
    df["f_squad_depth_away"]        = dep_a
    df["f_squad_top3_xg_home"]      = top3_h
    df["f_squad_top3_xg_away"]      = top3_a
    df["f_squad_xg_delta"] = np.round(pot_h - pot_a, 4)

    logger.info("Squad quality: %.0f%% cobertura", pd.Series(pot_h).notna().mean() * 100)
    return df


# ══════════════════════════════════════════════════════════════════════════════
# 4. FORMA POR COMPETICIÓN
# ══════════════════════════════════════════════════════════════════════════════

FORM_COMPETITIONS = {
    "laliga":      "liga",
    "laliga2":     "liga",
    "bundesliga":  "liga",
    "bundesliga2": "liga",
    "premier":     "liga",
    "championship":"liga",
    "seriea":      "liga",
    "ligue1":      "liga",
    "champions":   "europe",
    "europa":      "europe",
    "conference":  "europe",
}


def add_competition_form(df: pd.DataFrame) -> pd.DataFrame:
    """
    Forma reciente separada por tipo de competición.

    Copa del Rey se excluye: rotaciones masivas → goles no representativos.
    Amistosos se excluyen completamente.

    Features:
      f_form_liga_pts_home/away    : media puntos últimos 5 en Liga
      f_form_europe_pts_home/away  : últimos 3 en Europa (NaN si no juega)
      f_form_any_pts_home/away     : últimos 5 en cualquier competición válida
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    team_form: dict[str, dict[str, list[Any]]] = {}
    liga_h, liga_a     = [], []
    europe_h, europe_a = [], []
    any_h, any_a       = [], []

    # Vectorizado v0.5.8: arrays numpy en lugar de iterrows
    _comp_arr = df["competition"].values if "competition" in df.columns else np.full(len(df), "laliga")
    _home_arr = df["home_team"].values
    _away_arr = df["away_team"].values
    _gh_arr   = df["goals_home"].values.astype(float)
    _ga_arr   = df["goals_away"].values.astype(float)

    def _get_form(team: str, comp: str, n: int = 5) -> float:
        hist = team_form.get(team, {}).get(comp, [])
        if len(hist) < 2:
            return float("nan")
        return round(float(np.mean(hist[-n:])), 4)

    for i in range(len(df)):
        comp_raw  = str(_comp_arr[i]).lower()
        comp_type = FORM_COMPETITIONS.get(comp_raw)
        h = _home_arr[i]
        a = _away_arr[i]

        liga_h.append(_get_form(h, "liga"))
        liga_a.append(_get_form(a, "liga"))
        europe_h.append(_get_form(h, "europe", n=3))
        europe_a.append(_get_form(a, "europe", n=3))
        any_h.append(_get_form(h, "any"))
        any_a.append(_get_form(a, "any"))

        if comp_type is None:
            continue

        gh    = _gh_arr[i]
        ga    = _ga_arr[i]
        pts_h = 3.0 if gh > ga else (1.0 if gh == ga else 0.0)
        pts_a = 3.0 - pts_h if gh != ga else 1.0

        for team, pts in ((h, pts_h), (a, pts_a)):
            if team not in team_form:
                team_form[team] = {"liga": [], "europe": [], "any": []}
            team_form[team].setdefault(comp_type, []).append(pts)
            team_form[team].setdefault("any", []).append(pts)

    df["f_form_liga_pts_home"]   = liga_h
    df["f_form_liga_pts_away"]   = liga_a
    df["f_form_europe_pts_home"] = europe_h
    df["f_form_europe_pts_away"] = europe_a
    df["f_form_any_pts_home"]    = any_h
    df["f_form_any_pts_away"]    = any_a

    logger.info("Form por competición: Liga %.0f%% | Europa %.0f%%",
                pd.Series(liga_h).notna().mean() * 100,
                pd.Series(europe_h).notna().mean() * 100)

    # ── f_xg_overperf (#20, v0.5.32): sobrerendimiento respecto a xG ────────
    # goals - xG rolling = señal de "suerte" / "eficiencia clínica"
    # Positivo = equipo marcó más de lo esperado → probable regresión.
    # Negativo = equipo produjo más xG de los que convirtió → candidato a rebotar.
    # Anti-leakage: usa shift(1) en los goles y xG de partidos anteriores.
    if "xg_home" in df.columns and df["xg_home"].notna().mean() > 0.3:
        for side in ["home", "away"]:
            xg_col = f"xg_{side}"
            g_col  = f"goals_{side}"
            tm_col = f"{side}_team"
            # diff rolling 5 últimos partidos (shift 1 = anti-leakage)
            df[f"f_xg_overperf_{side}"] = (
                df.groupby(tm_col)
                .apply(lambda grp: (
                    grp[g_col].shift(1).rolling(5, min_periods=3).mean()
                    - grp[xg_col].shift(1).rolling(5, min_periods=3).mean()
                ))
                .reset_index(level=0, drop=True)
                .round(4)
            )
        df["f_xg_overperf_delta"] = (
            df["f_xg_overperf_home"] - df["f_xg_overperf_away"]
        ).round(4)
    else:
        df["f_xg_overperf_home"]  = np.nan
        df["f_xg_overperf_away"]  = np.nan
        df["f_xg_overperf_delta"] = np.nan

    return df


# ══════════════════════════════════════════════════════════════════════════════
# 5. ALIASES Y UTILIDADES PÚBLICAS
# ══════════════════════════════════════════════════════════════════════════════

def _adjust(raw: float, rival_avg: float, league_avg: float) -> float:
    """Ajuste OA simplificado — alias de compatibilidad para tests."""
    if pd.isna(raw) or pd.isna(rival_avg) or rival_avg <= 0.15:
        return float("nan")
    return round(float(np.clip(raw / rival_avg * league_avg, 0.0, 6.0)), 4)


def _rolling_mean(values: list[Any], window: int = 5) -> float:
    """Media rolling simple — alias de compatibilidad para tests."""
    if not values:
        return float("nan")
    return float(np.mean(values[-window:]))


def get_oa_feature_columns(df: Optional[pd.DataFrame] = None) -> list[str]:
    """
    Lista de features OA disponibles en el DataFrame.

    Incluye las columnas corregidas (f_oa_rolling_*) pero NO las leaky
    (f_oa_xg_for_*, f_oa_xg_against_*) que siguen en LEAKY_FEATURES de
    audit_and_redesign.py como protección adicional.
    """
    cols = [
        # OA corregidas (sin leakage) [NUEVO v2.0]
        "f_oa_rolling_xgf_home", "f_oa_rolling_xgf_away",
        "f_oa_rolling_xga_home", "f_oa_rolling_xga_away",
        "f_oa_attack_delta", "f_oa_defense_delta",
        "f_oa_rival_sample_h", "f_oa_rival_sample_a",
        "f_oa_own_sample_h",   "f_oa_own_sample_a",
        # Strength ratings
        "f_attack_strength_home",  "f_defense_strength_home",
        "f_attack_strength_away",  "f_defense_strength_away",
        "f_strength_score",
        # Squad quality
        "f_squad_xg_potential_home", "f_squad_xg_potential_away",
        "f_squad_top3_xg_home",      "f_squad_top3_xg_away",
        "f_squad_xg_delta",
        # Forma por competición
        "f_form_liga_pts_home",   "f_form_liga_pts_away",
        "f_form_europe_pts_home", "f_form_europe_pts_away",
        "f_form_any_pts_home",    "f_form_any_pts_away",
        # v0.5.32: xG overperformance (#20)
        "f_xg_overperf_home", "f_xg_overperf_away", "f_xg_overperf_delta",
    ]
    if df is not None:
        cols = [c for c in cols if c in df.columns]
    return cols
