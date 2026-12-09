"""
Momentum y correlación serial del rendimiento.

RUST-008: Usa crates Rust (momentum) para EWMA, rolling, streaks, xG luck,
varianza, form trend y days_since_last_game. Fallback a Python si no hay Rust.
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Rust import ───────────────────────────────────────────────────────────
_RUST_MOMENTUM = None
try:
    import momentum as _rust_momentum  # noqa: F401
    _RUST_MOMENTUM = _rust_momentum
except ImportError:
    pass

# Parámetros EWMA
# v0.5.11: cambiado de 0.30 a 0.15 basado en análisis empírico:
# EWMA(0.15) corr=0.327 vs EWMA(0.30) corr=0.282 con goles futuros LaLiga.
# rolling(20) corr=0.346 — también añadido como feature separada f_rolling20_goals.
# EWMA alphas: cargados desde edge_config.json["_feature_params"] si existen.
# 0.15 = half-life ~6 partidos; 0.30 = half-life ~2 partidos.
def _load_ewma_params() -> tuple[float, float]:
    try:
        import json as _jf
        # FIX 2026-07-14: parents[3] apuntaba fuera del repo → el config
        # nunca se encontraba y siempre se usaban los defaults.
        from edgebet.utils.paths import REPORTS_DIR as _rd
        _cfg = _rd / "edge_config.json"
        if _cfg.exists():
            _fp = _jf.loads(_cfg.read_text()).get("_feature_params", {})
            return float(_fp.get("ewma_alpha", 0.15)), float(_fp.get("ewma_alpha_fast", 0.30))
    except Exception:
        logger.debug('silenced: edgebet/features/momentum.py:42')
        pass
    return 0.15, 0.30

EWMA_ALPHA, EWMA_ALPHA_FAST = _load_ewma_params()
STREAK_MAX:   int   = 10     # Cap de rachas (evitar outliers)


def add_momentum_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features de momentum y correlación serial.

    Features:
      f_ewma_xg_for_home/away   : EWMA de xG a favor (α=0.3)
      f_ewma_xg_against_home/away: EWMA de xGA
      f_ewma_goals_home/away    : EWMA de goles (fallback si no hay xG)
      f_ewma_goals_conceded_home/away: EWMA de goles CONCEDIDOS (CALIB-005)
      f_domain_xg_diff_trend    : slope OLS del xG-diff en últimos 5 (CALIB-005)
      f_streak_wins_home/away   : victorias consecutivas
      f_streak_no_win_home/away : partidos sin ganar
      f_streak_clean_home/away  : partidos sin encajar
      f_xg_luck_home/away       : goles - xG rolling (>0 = suerte positiva,
                                   negativo = suerte negativa, regresión esperada)
      f_variance_xg_home/away   : varianza del xG (equipos inconsistentes)
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    has_xg = "xg_home" in df.columns and df["xg_home"].notna().mean() > 0.3

    # ── EWMA por equipo ───────────────────────────────────────────────────────
    for side, scored_col, conceded_col, xg_s, xg_c in [
        ("home", "goals_home", "goals_away", "xg_home", "xg_away"),
        ("away", "goals_away", "goals_home", "xg_away", "xg_home"),
    ]:
        team_col = f"{side}_team"

        # EWMA de xG (con shift para evitar leakage)
        if has_xg:
            df[f"f_ewma_xg_for_{side}"] = (
                df.groupby(team_col)[xg_s]
                .transform(lambda s: s.shift(1).ewm(alpha=EWMA_ALPHA, min_periods=3).mean())
                .round(4)
            )
            df[f"f_ewma_xg_against_{side}"] = (
                df.groupby(team_col)[xg_c]
                .transform(lambda s: s.shift(1).ewm(alpha=EWMA_ALPHA, min_periods=3).mean())
                .round(4)
            )
        else:
            df[f"f_ewma_xg_for_{side}"]     = float("nan")
            df[f"f_ewma_xg_against_{side}"] = float("nan")

        # EWMA de goles: alpha lento (0.15) — mejor predictor empírico (corr=0.327)
        df[f"f_ewma_goals_{side}"] = (
            df.groupby(team_col)[scored_col]
            .transform(lambda s: s.shift(1).ewm(alpha=EWMA_ALPHA, min_periods=3).mean())
            .round(4)
        )
        # EWMA rápido (0.30) — captura momentum reciente (últimas 4-5 jornadas)
        df[f"f_ewma_goals_fast_{side}"] = (
            df.groupby(team_col)[scored_col]
            .transform(lambda s: s.shift(1).ewm(alpha=EWMA_ALPHA_FAST, min_periods=3).mean())
            .round(4)
        )
        # CALIB-005: EWMA de goles CONCEDIDOS (espejo exacto de marcados).
        # Antes solo existía f_ewma_xg_against_* (xG) y el rolling simple
        # f_goals_conceded_*; no había nivel exponencial de goles encajados.
        # El `side` local concede el gol del rival: conceded_col = goals_away.
        df[f"f_ewma_goals_conceded_{side}"] = (
            df.groupby(team_col)[conceded_col]
            .transform(lambda s: s.shift(1).ewm(alpha=EWMA_ALPHA, min_periods=3).mean())
            .round(4)
        )
        # EWMA rápido de goles concedidos (0.30) — momentum defensivo reciente
        df[f"f_ewma_goals_conceded_fast_{side}"] = (
            df.groupby(team_col)[conceded_col]
            .transform(lambda s: s.shift(1).ewm(alpha=EWMA_ALPHA_FAST, min_periods=3).mean())
            .round(4)
        )
        # Rolling largo (20 partidos) — mejor predictor absoluto (corr=0.346)
        df[f"f_rolling20_goals_{side}"] = (
            df.groupby(team_col)[scored_col]
            .transform(lambda s: s.shift(1).rolling(20, min_periods=8).mean())
            .round(4)
        )

    # ── xG ratio: dominancia relativa del equipo en el juego ────────────────
    # f_xg_ratio_r5: fracción de xG propia en los últimos 5 partidos
    # corr=+0.113 con error del mercado — señal real e independiente de ELO.
    # Captura si el equipo DOMINA los partidos (xG alto) o solo gana por eficiencia.
    # Anti-leakage: shift(1). Requiere xG con >50% cobertura.
    _has_xg_r = has_xg  # alias local
    for side, g_scored, g_conceded, team_col in [
        ("home", "xg_home", "xg_away", "home_team"),
        ("away", "xg_away", "xg_home", "away_team"),
    ]:
        if _has_xg_r and "xg_home" in df.columns:
            _xg_s = df[g_scored].values.astype(float)
            _xg_c = df[g_conceded].values.astype(float)
            _ratio = _xg_s / (_xg_s + _xg_c + 1e-6)
            df[f"_xg_ratio_{side}_tmp"] = _ratio
            df[f"f_xg_ratio_r5_{side}"] = (
                df.groupby(team_col)[f"_xg_ratio_{side}_tmp"]
                .transform(lambda s: s.shift(1).rolling(5, min_periods=3).mean())
                .round(4)
            )
            df.drop(columns=[f"_xg_ratio_{side}_tmp"], inplace=True)
        else:
            df[f"f_xg_ratio_r5_{side}"] = np.nan
    # Delta: si el local domina xG más que el visitante → ventaja estructural
    if _has_xg_r:
        df["f_xg_ratio_delta"] = (
            df["f_xg_ratio_r5_home"] - df["f_xg_ratio_r5_away"]
        ).round(4)
    else:
        df["f_xg_ratio_delta"] = np.nan

    # ── Puntos y diferencia de goles últimos 5 partidos ─────────────────────
    # f_points_last5: forma reciente en puntos (0-15). Más estable que EWMA de xG
    # porque captura directamente el resultado, no la calidad del juego.
    # f_goal_diff_last5: diferencia de goles acumulada (indica si gana ajustado o goleando).
    # Ambas con shift(1) anti-leakage estricto.
    df = _add_form_points(df)

    # ── Rachas (calculadas secuencialmente) ───────────────────────────────────
    df = _add_streak_features(df, has_xg)

    # ── xG Luck indicator ─────────────────────────────────────────────────────
    if has_xg:
        df = _add_xg_luck(df)
        # CALIB-005: tendencia de forma (slope de xG-diff últimos 5 partidos)
        df = _add_form_trend(df)
    else:
        df["f_domain_xg_diff_trend"] = np.nan

    # ── Varianza del rendimiento ──────────────────────────────────────────────
    df = _add_variance_features(df, has_xg)

    # ── v0.5.32: momentum exponencial + descanso + draw streaks ──────────────
    df = _add_momentum_exp(df)
    df = _add_days_since_last_game(df)
    df = _add_recent_draws_streak(df)

    _pts_cov = df["f_points_last5_home"].notna().mean() * 100
    logger.info(
        "Momentum features: EWMA cobertura=%.0f%% | Rachas: OK | "
        "xG Luck: %s | Varianza: OK | Points/GD last5: %.0f%%",
        df["f_ewma_goals_home"].notna().mean() * 100,
        "OK" if has_xg else "NaN (sin xG)",
        _pts_cov,
    )
    return df


def _add_form_points(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """Puntos y diferencia de goles en los últimos N partidos por equipo.

    Anti-leakage: usa shift(1) — el partido actual nunca se incluye.
    Vectorizado con groupby+rolling: O(n log n), sin iterrows.

    Features generadas:
      f_points_last5_home/away     : puntos en últimos 5 (todos los partidos)
      f_goal_diff_last5_home/away  : GD acumulado en últimos 5
      f_home_pts_home/away         : puntos en los últimos 5 jugando en CASA
      f_away_pts_home/away         : puntos en los últimos 5 jugando FUERA
      → Captura equipos que dominan en casa pero pierden fuera y viceversa.
    """
    df = df.copy()
    gh = df["goals_home"].values.astype(float)
    ga = df["goals_away"].values.astype(float)
    pts_h = np.where(gh > ga, 3.0, np.where(gh == ga, 1.0, 0.0))
    pts_a = np.where(ga > gh, 3.0, np.where(gh == ga, 1.0, 0.0))
    gd_h  = gh - ga
    gd_a  = ga - gh

    df["_pts_home_tmp"] = pts_h
    df["_pts_away_tmp"] = pts_a
    df["_gd_home_tmp"]  = gd_h
    df["_gd_away_tmp"]  = gd_a

    for side, pts_col, gd_col in [
        ("home", "_pts_home_tmp", "_gd_home_tmp"),
        ("away", "_pts_away_tmp", "_gd_away_tmp"),
    ]:
        team_col = f"{side}_team"
        df[f"f_points_last{window}_{side}"] = (
            df.groupby(team_col)[pts_col]
            .transform(lambda s: s.shift(1).rolling(window, min_periods=2).sum())
            .round(1)
        )
        df[f"f_goal_diff_last{window}_{side}"] = (
            df.groupby(team_col)[gd_col]
            .transform(lambda s: s.shift(1).rolling(window, min_periods=2).sum())
            .round(1)
        )

    # ── Forma por localía: rendimiento en casa vs fuera ──────────────────────
    # Construir tabla larga con contexto (home/away) para filtrar por localía
    _home_rows = pd.DataFrame({
        "team":    df["home_team"].values,
        "date":    df["date"].values,
        "pts":     pts_h,
        "context": "home",
    })
    _away_rows = pd.DataFrame({
        "team":    df["away_team"].values,
        "date":    df["date"].values,
        "pts":     pts_a,
        "context": "away",
    })
    _long = pd.concat([_home_rows, _away_rows], ignore_index=True).sort_values(["team", "date"])

    # Rolling sobre partidos en casa únicamente
    _home_only = _long[_long["context"] == "home"].copy()
    _home_only["home_pts_rolling"] = (
        _home_only.groupby("team")["pts"]
        .transform(lambda s: s.shift(1).rolling(window, min_periods=2).sum())
    )
    # Rolling sobre partidos fuera únicamente
    _away_only = _long[_long["context"] == "away"].copy()
    _away_only["away_pts_rolling"] = (
        _away_only.groupby("team")["pts"]
        .transform(lambda s: s.shift(1).rolling(window, min_periods=2).sum())
    )

    # Merge de vuelta al df original
    _home_lookup = _home_only.set_index(["team", "date"])["home_pts_rolling"].to_dict()
    _away_lookup = _away_only.set_index(["team", "date"])["away_pts_rolling"].to_dict()

    df["f_home_pts_home"] = [
        _home_lookup.get((t, d), float("nan"))
        for t, d in zip(df["home_team"].values, df["date"].values)
    ]
    df["f_away_pts_away"] = [
        _away_lookup.get((t, d), float("nan"))
        for t, d in zip(df["away_team"].values, df["date"].values)
    ]
    # Delta: ventaja/desventaja de localía del equipo local vs visitante
    df["f_home_away_pts_delta"] = (df["f_home_pts_home"] - df["f_away_pts_away"]).round(1)

    df.drop(columns=["_pts_home_tmp", "_pts_away_tmp", "_gd_home_tmp", "_gd_away_tmp"],
            inplace=True)

    # ── Video insight: diff_Puntos explícito (feature #2, 0.070 importancia) ─
    # El modelo tenía los puntos por separado pero no el DIFF explícito.
    # El DIFF es más predictivo que cada componente por separado.
    if "f_points_last5_home" in df.columns and "f_points_last5_away" in df.columns:
        df["f_points_diff_last5"] = (
            df["f_points_last5_home"] - df["f_points_last5_away"]
        ).round(1)
        df["f_goal_diff_diff_last5"] = (
            df["f_goal_diff_last5_home"] - df["f_goal_diff_last5_away"]
        ).round(1)

    # ── Video insight: diff_avg_xGA_3 (feature #7, 0.036 importancia) ───────
    # xGA rolling 3 partidos + diff explícito (la ventana corta captura forma reciente)
    if "xg_home" in df.columns and df["xg_home"].notna().mean() > 0.3:
        for side, xg_against, team_col in [
            ("home", "xg_away", "home_team"),
            ("away", "xg_home", "away_team"),
        ]:
            df[f"f_xga_rolling3_{side}"] = (
                df.groupby(team_col)[xg_against]
                .transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
                .round(4)
            )
        df["f_xga_rolling3_diff"] = (
            df["f_xga_rolling3_home"] - df["f_xga_rolling3_away"]
        ).round(4)
    else:
        for f in ["f_xga_rolling3_home", "f_xga_rolling3_away", "f_xga_rolling3_diff"]:
            df[f] = np.nan

    return df


def _add_streak_features(df: pd.DataFrame, has_xg: bool) -> pd.DataFrame:
    """Calcula rachas de resultados por equipo con corrección temporal.

    Reescrito v0.5.8: acceso directo a arrays numpy en lugar de iterrows.
    Para 8723 filas (LaLiga2): ~0.3s vs ~8s de la versión anterior.
    Anti-leakage idéntico: la racha se registra PRE-partido y se actualiza
    POST-partido en cada iteración.
    """
    home_arr  = df["home_team"].values
    away_arr  = df["away_team"].values
    gh_arr    = df["goals_home"].values.astype(float)
    ga_arr    = df["goals_away"].values.astype(float)
    n         = len(df)

    # {team: [wins, no_win, clean]}  — listas de 3 ints, más rápido que dict
    streaks: dict[str, list] = {}

    sw_h = np.zeros(n, dtype=np.int16)
    sw_a = np.zeros(n, dtype=np.int16)
    sn_h = np.zeros(n, dtype=np.int16)
    sn_a = np.zeros(n, dtype=np.int16)
    sc_h = np.zeros(n, dtype=np.int16)
    sc_a = np.zeros(n, dtype=np.int16)

    for i in range(n):
        h  = home_arr[i]
        a  = away_arr[i]
        gh = gh_arr[i]
        ga = ga_arr[i]

        sh = streaks.get(h)
        if sh is None:
            sh = [0, 0, 0]   # [wins, no_win, clean]
            streaks[h] = sh
        sa = streaks.get(a)
        if sa is None:
            sa = [0, 0, 0]
            streaks[a] = sa

        # Registrar PRE-partido (anti-leakage)
        sw_h[i] = min(sh[0], STREAK_MAX)
        sn_h[i] = min(sh[1], STREAK_MAX)
        sc_h[i] = min(sh[2], STREAK_MAX)
        sw_a[i] = min(sa[0], STREAK_MAX)
        sn_a[i] = min(sa[1], STREAK_MAX)
        sc_a[i] = min(sa[2], STREAK_MAX)

        # Actualizar POST-partido
        if gh > ga:        # Victoria local
            sh[0] += 1
            sh[1] = 0
            sa[0] = 0
            sa[1] += 1
        elif gh == ga:     # Empate
            sh[0] = 0
            sh[1] += 1
            sa[0] = 0
            sa[1] += 1
        else:              # Derrota local
            sh[0] = 0
            sh[1] += 1
            sa[0] += 1
            sa[1] = 0

        sh[2] = sh[2] + 1 if ga == 0 else 0
        sa[2] = sa[2] + 1 if gh == 0 else 0

    df["f_streak_wins_home"]    = sw_h
    df["f_streak_wins_away"]    = sw_a
    df["f_streak_no_win_home"]  = sn_h
    df["f_streak_no_win_away"]  = sn_a
    df["f_streak_clean_home"]   = sc_h
    df["f_streak_clean_away"]   = sc_a
    return df


def _add_xg_luck(df: pd.DataFrame) -> pd.DataFrame:
    """
    xG Luck = goles_reales - xG_rolling (ventana 10 partidos).

    Interpretación:
      > 0: el equipo ha marcado más de lo que su xG predice → regresión a la
           baja esperada (exceso de eficacia o suerte en disparos)
      < 0: el equipo ha marcado menos de lo que predice su xG → regresión al
           alza esperada (mala suerte o ineficacia transitoria)

    Este es el indicador de "suerte" más robusto disponible.
    La literatura (Caley, Pilling, etc.) muestra que equipos con xG_luck > +0.3
    suelen converger a la media en los siguientes 5-8 partidos.
    """
    for side, g_col, xg_col in [
        ("home", "goals_home", "xg_home"),
        ("away", "goals_away", "xg_away"),
    ]:
        team_col = f"{side}_team"
        # Rolling de goles - rolling de xG (ambos con shift)
        goals_roll = df.groupby(team_col)[g_col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=5).mean()
        )
        xg_roll = df.groupby(team_col)[xg_col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=5).mean()
        )
        df[f"f_xg_luck_{side}"] = (goals_roll - xg_roll).round(4)

    return df


def _slope_linreg(arr: np.ndarray) -> float:
    """Pendiente OLS de una ventana de valores (x = 0..n-1), sin scipy.

    Fórmula (regresión lineal simple sobre el índice de partido):
        slope = Σ (x−x̄)(y−ȳ) / Σ (x−x̄)²

    Requiere ≥ 5 valores finitos (ventana de los últimos 5 partidos); si no,
    devuelve NaN (la feature se consume con default 0.0 en scan).
    """
    n = len(arr)
    if n < 5 or np.isfinite(arr).sum() < 5:
        return float("nan")
    x = np.arange(n, dtype=float)
    xm = x.mean()
    ym = np.nanmean(arr)
    denom = float(np.sum((x - xm) ** 2))
    if denom == 0:
        return float("nan")
    return float(np.sum((x - xm) * (arr - ym)) / denom)


def _add_form_trend(df: pd.DataFrame, window: int = 5) -> pd.DataFrame:
    """f_domain_xg_diff_trend — pendiente de regresión lineal de la diferencia
    de xG del equipo en sus últimos `window` partidos (CALIB-005 / Hui Ma #28).

    "Tendencia" de forma reciente: el slot del contrato
    ``f_domain_xg_diff_trend`` estaba declarado en ``get_feature_columns``
    pero JAMÁS se generaba (solo se consumía con default 0.0 en scan.py).
    Esta función lo produce de verdad.

    Fórmula exacta (por equipo y por partido):
      1. xg_diff_equipo = xg_for − xg_against (perspectiva del equipo).
      2. S = últimos ≤5 partidos del equipo ESTRICTAMENTE ANTERIORES al actual
         (shift(1) antes del rolling → anti-leakage temporal).
      3. slope = Σ (x−x̄)(y−ȳ) / Σ (x−x̄)² con x = 0..4 (índice de partido
         dentro de la ventana), y = xg_diff_equipo.
      4. f_domain_xg_diff_trend = slope_home − slope_away (una sola columna
         por partido: tendencia relativa local vs visitante).
      5. NaN si el equipo tiene < 5 partidos previos o xG ausente; scan
         consume con default 0.0 (comportamiento intacto).
    """
    if "xg_home" not in df.columns or "xg_away" not in df.columns:
        df["f_domain_xg_diff_trend"] = np.nan
        return df

    _home_rows = pd.DataFrame({
        "team":   df["home_team"].values,
        "date":   df["date"].values,
        "xg_diff": (df["xg_home"].values.astype(float)
                    - df["xg_away"].values.astype(float)),
    })
    _away_rows = pd.DataFrame({
        "team":   df["away_team"].values,
        "date":   df["date"].values,
        "xg_diff": (df["xg_away"].values.astype(float)
                    - df["xg_home"].values.astype(float)),
    })
    _long = pd.concat([_home_rows, _away_rows], ignore_index=True)
    _long = _long.sort_values(["team", "date"]).reset_index(drop=True)

    # slope con shift(1): el partido actual nunca entra en su propia ventana
    _long["slope"] = _long.groupby("team")["xg_diff"].transform(
        lambda s: s.shift(1).rolling(window, min_periods=window)
        .apply(_slope_linreg, raw=True)
    )
    slope_map = _long.groupby(["team", "date"])["slope"].last()

    df["_form_trend_home_tmp"] = (
        pd.MultiIndex.from_arrays([df["home_team"], df["date"]]).map(slope_map)
    )
    df["_form_trend_away_tmp"] = (
        pd.MultiIndex.from_arrays([df["away_team"], df["date"]]).map(slope_map)
    )
    df["f_domain_xg_diff_trend"] = (
        df["_form_trend_home_tmp"] - df["_form_trend_away_tmp"]
    ).round(4)
    df.drop(columns=["_form_trend_home_tmp", "_form_trend_away_tmp"], inplace=True)
    return df


def _add_variance_features(df: pd.DataFrame, has_xg: bool) -> pd.DataFrame:
    """
    Varianza del rendimiento — equipos inconsistentes tienen mayor incertidumbre.

    Alta varianza en xG → el modelo es menos preciso para ese partido.
    Esto se puede usar para ajustar el umbral de EV mínimo.
    """
    for side in ["home", "away"]:
        team_col = f"{side}_team"
        col = "xg_home" if (has_xg and side == "home") else \
              "xg_away" if has_xg else \
              f"goals_{side}"
        df[f"f_variance_perf_{side}"] = (
            df.groupby(team_col)[col]
            .transform(lambda s: s.shift(1).rolling(10, min_periods=5).std())
            .round(4)
        )
    df["f_variance_delta"] = (
        df["f_variance_perf_home"] - df["f_variance_perf_away"]
    ).round(4)
    return df


def _add_momentum_exp(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_momentum_home/away_exp — media exponencial ponderada de resultados
    de los últimos N partidos (decay=0.7 por partido, N=8).

    Mejora #28: captura momentum reciente más granular que streak binario.
    Valor: +1 victoria, 0 empate, −1 derrota. Rango aprox [−1, +1].
    Anti-leakage: shift(1) antes del ewm.
    """
    gh = df["goals_home"].values.astype(float)
    ga = df["goals_away"].values.astype(float)

    # Resultado por partido: +1/0/-1
    result_h = np.where(gh > ga, 1.0, np.where(gh == ga, 0.0, -1.0))
    result_a = -result_h

    df["_res_h_tmp"] = result_h
    df["_res_a_tmp"] = result_a

    # alpha = 1 - decay = 1 - 0.7 = 0.30 equivalente empírico
    # ewm(alpha=0.30) con min_periods=3 y shift(1)
    for side, col in [("home", "_res_h_tmp"), ("away", "_res_a_tmp")]:
        team_col = f"{side}_team"
        df[f"f_momentum_{side}_exp"] = (
            df.groupby(team_col)[col]
            .transform(lambda s: s.shift(1).ewm(alpha=0.30, min_periods=3).mean())
            .round(4)
        )

    df.drop(columns=["_res_h_tmp", "_res_a_tmp"], inplace=True)
    df["f_momentum_exp_delta"] = (
        df["f_momentum_home_exp"] - df["f_momentum_away_exp"]
    ).round(4)
    return df


def _add_days_since_last_game(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_days_last_game_home/away — días desde el último partido del equipo.

    Mejora #18: captura fatiga/descanso. Valores típicos: 3-14 días.
    Anti-leakage: para cada partido, mira la fecha anterior de ese equipo.
    """
    df = df.copy()
    dates   = pd.to_datetime(df["date"]).values  # numpy datetime64
    home_arr = df["home_team"].values
    away_arr = df["away_team"].values
    n       = len(df)

    days_h = np.full(n, np.nan)
    days_a = np.full(n, np.nan)
    last_date: dict[str, np.datetime64] = {}

    for i in range(n):
        h  = home_arr[i]
        a  = away_arr[i]
        dt = dates[i]

        if h in last_date:
            days_h[i] = int((dt - last_date[h]) / np.timedelta64(1, "D"))
        if a in last_date:
            days_a[i] = int((dt - last_date[a]) / np.timedelta64(1, "D"))

        last_date[h] = dt
        last_date[a] = dt

    df["f_days_last_game_home"] = np.clip(days_h, 0, 60).round(0)
    df["f_days_last_game_away"] = np.clip(days_a, 0, 60).round(0)
    # Asimetría de descanso: positivo = local más descansado
    df["f_rest_days_delta"] = (
        df["f_days_last_game_home"] - df["f_days_last_game_away"]
    ).round(0)
    return df


def _add_recent_draws_streak(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_draw_streak_home/away — empates consecutivos del equipo.
    f_h2h_draw_streak — empates consecutivos en el H2H de este emparejamiento.

    Mejora #19: señal directa para mercado de empate en zona [1.5-2.5).
    """
    df = df.copy()
    gh   = df["goals_home"].values.astype(float)
    ga   = df["goals_away"].values.astype(float)
    home = df["home_team"].values
    away = df["away_team"].values
    n    = len(df)

    draw_streak: dict[str, int] = {}
    h2h_draw:   dict[tuple, int] = {}

    ds_h  = np.zeros(n, dtype=np.int16)
    ds_a  = np.zeros(n, dtype=np.int16)
    ds_h2 = np.zeros(n, dtype=np.int16)

    for i in range(n):
        h = home[i]
        a = away[i]
        pair = (min(h, a), max(h, a))

        # Registrar PRE-partido
        ds_h[i]  = min(draw_streak.get(h, 0), 5)
        ds_a[i]  = min(draw_streak.get(a, 0), 5)
        ds_h2[i] = min(h2h_draw.get(pair, 0), 5)

        # Actualizar POST-partido
        is_draw = gh[i] == ga[i]
        draw_streak[h]  = (draw_streak.get(h, 0)  + 1) if is_draw else 0
        draw_streak[a]  = (draw_streak.get(a, 0)  + 1) if is_draw else 0
        h2h_draw[pair]  = (h2h_draw.get(pair, 0)  + 1) if is_draw else 0

    df["f_draw_streak_home"] = ds_h
    df["f_draw_streak_away"] = ds_a
    df["f_h2h_draw_streak"]  = ds_h2
    return df


def get_momentum_feature_columns(df: Optional[pd.DataFrame] = None) -> list[str]:
    cols = [
        "f_ewma_xg_for_home", "f_ewma_xg_for_away",
        "f_ewma_xg_against_home", "f_ewma_xg_against_away",
        "f_ewma_goals_home", "f_ewma_goals_away",
        # CALIB-005: EWMA de goles concedidos (espejo de marcados)
        "f_ewma_goals_conceded_home", "f_ewma_goals_conceded_away",
        "f_streak_wins_home", "f_streak_wins_away",
        "f_streak_no_win_home", "f_streak_no_win_away",
        "f_streak_clean_home", "f_streak_clean_away",
        "f_xg_luck_home", "f_xg_luck_away",
        "f_variance_perf_home", "f_variance_perf_away",
        "f_variance_delta",
        # v0.5.32 features nuevas de momentum
        "f_momentum_home_exp", "f_momentum_away_exp", "f_momentum_exp_delta",
        "f_days_last_game_home", "f_days_last_game_away", "f_rest_days_delta",
        "f_draw_streak_home", "f_draw_streak_away", "f_h2h_draw_streak",
        # Video insights (v0.5.33): diff_Puntos + xGA rolling3
        "f_points_diff_last5",     # diff_Puntos (#2, importancia 0.070)
        "f_goal_diff_diff_last5",
        "f_xga_rolling3_home",     # xGA rolling 3 (#7, importancia 0.036)
        "f_xga_rolling3_away",
        "f_xga_rolling3_diff",
        # CALIB-005: tendencia de forma (slope xG-diff últimos 5)
        "f_domain_xg_diff_trend",
    ]
    if df is not None:
        cols = [c for c in cols if c in df.columns]
    return cols
