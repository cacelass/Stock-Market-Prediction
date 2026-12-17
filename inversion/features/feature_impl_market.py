# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Feature implementation functions — extraído de build_features.py.
"""
from __future__ import annotations
import logging
from typing import Optional, Any, cast
import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)

# ── Constantes ────────────────────────────────────────────────────────────────
ROLLING_WINDOWS  = [3, 5, 10]  # default
# Championship/LaLiga2: temporadas largas (46/42 partidos) → ventanas más amplias capturan mejor la forma
# Bundesliga1: temporada 34 partidos → window=10 es 29% de la temporada, window=20=59% (demasiado)
# LaLiga/Premier/SerieA/Ligue1: 38 partidos → default [3,5,10] óptimo
ROLLING_WINDOWS_BY_LEAGUE: dict[str, list[int]] = {
    "laliga":      [3, 5, 10],
    "laliga2":     [3, 5, 10, 20],   # 42 jornadas → window 20 = último 48% de temporada
    "bundesliga":  [3, 5, 10],
    "bundesliga2": [3, 5, 10, 17],  # 34 jornadas → window 17 = último 50% de temporada
    "premier":     [3, 5, 10],
    "seriea":      [3, 5, 10],
    "ligue1":      [3, 5, 10],
    "championship":[3, 5, 10, 20],   # 46 jornadas → window 20 muy informativo
    "champions":   [3, 5, 10],
    "europa":      [3, 5, 10],
}

ELO_K            = 32.0
ELO_BASE         = 1500.0
ELO_DECAY        = 0.05
DECAY_HALF_LIFE  = 270.0
FATIGUE_DAYS     = 21
H2H_LOOKBACK     = 6

# Rivalidades conocidas LaLiga + LaLiga2 — para f_is_derby
# Formato: frozenset de los dos nombres normalizados según el parquet
_KNOWN_DERBIS: set[frozenset[Any]] = {
    # LaLiga
    frozenset({"Real Madrid",  "Barcelona"}),     # El Clásico
    frozenset({"Real Madrid",  "Ath Madrid"}),    # Derby Madrileño
    frozenset({"Barcelona",    "Espanol"}),        # Derby Catalán
    frozenset({"Ath Bilbao",   "Sociedad"}),       # Derby Vasco
    frozenset({"Sevilla",      "Betis"}),          # Gran Derbi Sevillano
    frozenset({"Valencia",     "Villarreal"}),     # Derby Valenciano
    frozenset({"Valencia",     "Levante"}),        # Derby de Valencia
    frozenset({"La Coruna",    "Celta"}),          # Derbi Galego
    frozenset({"Sp Gijon",     "Oviedo"}),         # Derbi Asturiano
    frozenset({"Vallecano",    "Ath Madrid"}),     # Derby madrileño menor
    frozenset({"Vallecano",    "Getafe"}),         # Derby sur de Madrid
    frozenset({"Getafe",       "Ath Madrid"}),     # Derby madrileño menor
    frozenset({"Alaves",       "Ath Bilbao"}),     # Derby Vasco (Alavés)
    frozenset({"Alaves",       "Sociedad"}),       # Derby Vasco (Alavés)
    frozenset({"Girona",       "Espanol"}),        # Derby Catalán menor
    frozenset({"Girona",       "Barcelona"}),      # Derby Catalán menor
    frozenset({"Santander",    "Sp Gijon"}),       # Derby Cántabro-Asturiano
    frozenset({"Malaga",       "Granada"}),        # Derby Andaluz (L2)
    frozenset({"Almeria",      "Granada"}),        # Derby Andaluz
    frozenset({"Almeria",      "Malaga"}),         # Derby Andaluz
    frozenset({"Zaragoza",     "Huesca"}),         # Derby Aragonés
    frozenset({"Las Palmas",   "Tenerife"}),       # Derby Canario (L2)
    # Premier League
    frozenset({"Arsenal",       "Tottenham"}),     # North London Derby
    frozenset({"Man United",    "Man City"}),      # Manchester Derby
    frozenset({"Liverpool",     "Everton"}),       # Merseyside Derby
    frozenset({"Chelsea",       "Arsenal"}),       # London Derby
    frozenset({"Chelsea",       "Tottenham"}),     # London Derby
    frozenset({"Chelsea",       "Fulham"}),        # West London Derby
    frozenset({"Newcastle",     "Sunderland"}),    # Tyne-Wear Derby
    frozenset({"Leeds",         "Man United"}),    # Yorkshire-Manchester
    frozenset({"Aston Villa",   "Birmingham"}),    # Second City Derby
    frozenset({"West Ham",      "Millwall"}),      # East London Derby
    frozenset({"Brighton",      "Crystal Palace"}),# M23 Derby
    frozenset({"Leicester",     "Nott'm Forest"}), # East Midlands Derby
    frozenset({"Wolves",        "Aston Villa"}),   # West Midlands Derby
    frozenset({"Liverpool",     "Man United"}),    # North West Derby
    # Bundesliga
    frozenset({"Dortmund",      "Schalke 04"}),    # Revierderby
    frozenset({"Bayern Munich", "Dortmund"}),      # Der Klassiker
    frozenset({"Hamburg",       "Werder Bremen"}), # Nordderby
    frozenset({"Hertha",        "Union Berlin"}),  # Stadtderby Berlin
    frozenset({"Dortmund",      "Bochum"}),        # Revierderby menor
    frozenset({"FC Koln",       "Leverkusen"}),    # Rheinisches Derby
    frozenset({"FC Koln",       "Gladbach"}),      # Rheinisches Derby
    frozenset({"Leverkusen",    "Gladbach"}),      # Rheinisches Derby
    frozenset({"Nurnberg",      "Greuther Furth"}),# Frankenderby
    # Serie A
    frozenset({"Juventus",      "Torino"}),         # Derby della Mole
    frozenset({"Inter",         "AC Milan"}),       # Derby della Madonnina
    frozenset({"Inter",         "Juventus"}),       # Derby d'Italia
    frozenset({"AC Milan",      "Juventus"}),       # Derby d'Italia (Milan)
    frozenset({"Roma",          "Lazio"}),          # Derby della Capitale
    frozenset({"Napoli",        "Roma"}),           # Derby del Sud
    frozenset({"Fiorentina",    "Juventus"}),       # Derby italiano histórico
    frozenset({"Fiorentina",    "Roma"}),           # Derby toscano-romano
    frozenset({"Atalanta",      "Inter"}),          # Derby lombardo
    frozenset({"Genoa",         "Sampdoria"}),      # Derby della Lanterna
    frozenset({"Bologna",       "Fiorentina"}),     # Derby emiliano-toscano
    # Ligue 1
    frozenset({"Paris SG",      "Marseille"}),      # Le Classique
    frozenset({"Paris SG",      "Lyon"}),           # Classique du Nord-Sud
    frozenset({"Lyon",          "Saint-Etienne"}),  # Derby du Rhône
    frozenset({"Marseille",     "Monaco"}),         # Derby de la Méditerranée
    frozenset({"Lille",         "Lens"}),           # Derby du Nord
    frozenset({"Bordeaux",      "Toulouse"}),       # Derby du Sud-Ouest
    frozenset({"Nice",          "Monaco"}),         # Derby de la Côte d'Azur
    frozenset({"Nantes",        "Rennes"}),         # Derby de l'Ouest
    frozenset({"Strasbourg",    "Metz"}),           # Derby de l'Est
    # Bundesliga 2
    frozenset({"Schalke 04",    "Bochum"}),         # Revierderby (BL2)
    frozenset({"Hamburg",       "St Pauli"}),       # Stadtderby Hamburg
    frozenset({"Hannover",      "Braunschweig"}),   # Niedersachsenderby
    frozenset({"Nurnberg",      "Furth"}),          # Frankenderby (BL2)
    frozenset({"Dusseldorf",    "Koln"}),           # Rheinderby (BL2)
    # Championship
    frozenset({"Leeds",         "Sheffield Weds"}), # Yorkshire Derby
    frozenset({"Leeds",         "Huddersfield"}),   # West Yorkshire Derby
    frozenset({"Derby",         "Nott'm Forest"}),  # East Midlands Derby
    frozenset({"Ipswich",       "Norwich"}),        # East Anglian Derby
    frozenset({"Sheffield Weds","Sheffield Utd"}),  # Steel City Derby
    frozenset({"Sunderland",    "Middlesbrough"}),  # Tees-Wear Derby
    frozenset({"Burnley",       "Blackburn"}),      # East Lancashire Derby
    frozenset({"Millwall",      "Charlton"}),       # South London Derby
}

# Prefijos prohibidos en features — verificados en runtime
FORBIDDEN_PREFIXES = ("mkt_", "goals_", "result", "xg_home", "xg_away")
# Features OA leaky de v1.0 — bloqueadas explícitamente aunque no tengan
# prefijo "goals_". R²=0.761 con goals_home confirmado empíricamente.
LEAKY_OA_FEATURES = {
    "f_oa_xg_for_home", "f_oa_xg_for_away",
    "f_oa_xg_against_home", "f_oa_xg_against_away",
}
FORBIDDEN_FEATURE_PREFIXES = FORBIDDEN_PREFIXES   # alias público para tests



from inversion.features.feature_impl_rolling import (  # noqa: E402
    DECAY_HALF_LIFE,
    _group_rolling_flat,
)



def add_season_stats(df: pd.DataFrame) -> pd.DataFrame:
    """
    Estadísticas acumuladas de temporada — complementan los rolling cortos.

    f_pts_ratio_home/away   : puntos / máximo posible en temporada (0..1)
    f_goal_diff_season      : diferencia de goles acumulada en temporada
    f_btts_rate             : Both Teams To Score rate (últimas 15)
    f_clean_sheet_rate      : % partidos sin encajar (últimas 15)
    f_scoring_rate          : % partidos marcando (últimas 15)
    f_goals_per_shot        : goles/disparo (eficacia ofensiva, últimas 10)
    f_elo_form_blend        : ELO × forma reciente ponderada

    Implementación (v0.5.18): _group_rolling_flat — ~150x más rápido que
    groupby.transform(lambda: rolling). Ver docstring de _group_rolling_flat.
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    for side, scored, conceded, team_col in [
        ("home", "goals_home", "goals_away", "home_team"),
        ("away", "goals_away", "goals_home", "away_team"),
    ]:
        # Ordenar por (equipo, temporada, fecha) para este rol
        grp_key = [team_col, "season"]
        df_s = df[[team_col, "season", "date", scored, conceded]].copy()
        df_s["_orig_idx"] = df.index
        df_s = df_s.sort_values(grp_key + ["date"]).reset_index(drop=True)

        s = df_s[scored].values.astype(float)
        c = df_s[conceded].values.astype(float)

        pts  = np.where(s > c, 3.0, np.where(s == c, 1.0, 0.0))
        gd   = s - c
        btts = ((s > 0) & (c > 0)).astype(float)
        cs   = (c == 0).astype(float)
        sc   = (s > 0).astype(float)

        # Fronteras de grupo
        ht_v = df_s[team_col].values
        ss_v = df_s["season"].values
        boundary = np.zeros(len(df_s), dtype=bool)
        boundary[0] = True
        boundary[1:] = (ht_v[1:] != ht_v[:-1]) | (ss_v[1:] != ss_v[:-1])

        # cumsum con reset por grupo — vectorizado con truco de subtracción
        cum_pts = np.cumsum(pts)
        cum_gd  = np.cumsum(gd)
        n_local = np.cumsum(np.ones(len(df_s)))
        # Valor del cumsum al inicio de cada grupo (para reset)
        grp_start_pts = pd.Series(
            np.where(boundary, cum_pts - pts, np.nan)
        ).ffill().fillna(0).values
        grp_start_gd  = pd.Series(
            np.where(boundary, cum_gd - gd, np.nan)
        ).ffill().fillna(0).values
        grp_start_n   = pd.Series(
            np.where(boundary, n_local - 1, np.nan)
        ).ffill().fillna(0).values

        cum_pts_loc = cum_pts - grp_start_pts
        cum_gd_loc  = cum_gd  - grp_start_gd
        n_loc       = n_local - grp_start_n

        # shift(1) con reset en frontera
        def _shift1(arr):
            out = np.empty_like(arr)
            out[0] = np.nan
            out[1:] = arr[:-1]
            out[boundary] = np.nan
            return out

        s_cum_pts = _shift1(cum_pts_loc)
        s_cum_gd  = _shift1(cum_gd_loc)
        s_n       = n_loc - 1  # partidos jugados ANTES del actual

        denom = np.where(s_n > 0, 3.0 * s_n, np.nan)
        pts_ratio = np.where(denom > 0, s_cum_pts / denom, np.nan)

        # Rolling 15 plano (~150x más rápido que groupby.transform)
        df_s["_btts"] = btts
        df_s["_cs"]   = cs
        df_s["_sc"]   = sc
        btts_roll = _group_rolling_flat(df_s, grp_key, "_btts", 15, 5)
        cs_roll   = _group_rolling_flat(df_s, grp_key, "_cs",   15, 5)
        sc_roll   = _group_rolling_flat(df_s, grp_key, "_sc",   15, 5)

        # Reindexar al orden original del df
        orig = df_s["_orig_idx"].values
        df.loc[orig, f"f_pts_ratio_{side}"]        = np.clip(pts_ratio, 0.0, 1.0)
        df.loc[orig, f"f_goal_diff_season_{side}"] = np.clip(s_cum_gd, -30, 30)
        df.loc[orig, f"f_btts_rate_{side}"]        = btts_roll
        df.loc[orig, f"f_clean_sheet_rate_{side}"]  = cs_roll
        df.loc[orig, f"f_scoring_rate_{side}"]      = sc_roll

    # ── Goles por disparo (flat rolling — sin groupby.transform) ─────────────
    for side, g_col, shot_col, team_col in [
        ("home", "goals_home", "shots_home", "home_team"),
        ("away", "goals_away", "shots_away", "away_team"),
    ]:
        if shot_col in df.columns and df[shot_col].notna().mean() > 0.4:
            df_s2 = df[[team_col, "date", g_col, shot_col]].copy()
            df_s2["_orig_idx"] = df.index
            df_s2 = df_s2.sort_values([team_col, "date"]).reset_index(drop=True)
            g_roll = _group_rolling_flat(df_s2, [team_col], g_col,   10, 4, agg="sum")
            s_roll = _group_rolling_flat(df_s2, [team_col], shot_col, 10, 4, agg="sum")
            ratio  = np.clip(g_roll / np.clip(s_roll, 1.0, None), 0.0, 0.5)
            orig2  = df_s2["_orig_idx"].values
            df.loc[orig2, f"f_goals_per_shot_{side}"] = ratio
        else:
            df[f"f_goals_per_shot_{side}"] = np.nan

    # ── ELO × forma blend ────────────────────────────────────────────────────
    if "f_elo_home" in df.columns and "f_form_pts_home_r3" in df.columns:
        _form_h = df["f_form_pts_home_r3"].fillna(1.5) / 3.0 - 0.5
        _form_a = df["f_form_pts_away_r3"].fillna(1.5) / 3.0 - 0.5
        df["f_elo_form_blend_home"] = (df["f_elo_home"] * (1.0 + 0.15 * _form_h)).round(1)
        df["f_elo_form_blend_away"] = (df["f_elo_away"] * (1.0 + 0.15 * _form_a)).round(1)
        df["f_elo_form_blend_diff"] = (
            df["f_elo_form_blend_home"] - df["f_elo_form_blend_away"]
        ).round(1)
    else:
        df["f_elo_form_blend_home"] = np.nan
        df["f_elo_form_blend_away"] = np.nan
        df["f_elo_form_blend_diff"] = np.nan

    # ── Video insights: diff_Puntos (#2, 0.070) + clean_sheet_rate_5 (#16, 0.019) ──
    # diff_Puntos: diferencia explícita de puntos acumulados en temporada.
    # El modelo tenía f_pts_ratio por separado pero no el DIFF que el video
    # identifica como segunda feature más importante.
    if "f_pts_ratio_home" in df.columns:
        df["f_pts_ratio_diff"] = (
            df["f_pts_ratio_home"] - df["f_pts_ratio_away"]
        ).round(4)
    else:
        df["f_pts_ratio_diff"] = np.nan

    # clean_sheet_rate_5: ventana de 5 partidos (el video usa exactamente esta ventana).
    # La ventana de 15 que ya tenemos captura el largo plazo; la de 5 captura forma reciente.
    for side, g_conceded, team_col in [
        ("home", "goals_away", "home_team"),
        ("away", "goals_home", "away_team"),
    ]:
        df_cs5 = df[[team_col, "date", g_conceded]].copy()
        df_cs5["_orig_idx"] = df.index
        df_cs5 = df_cs5.sort_values([team_col, "date"]).reset_index(drop=True)
        df_cs5["_cs5"] = (df_cs5[g_conceded] == 0).astype(float)
        cs5_roll = _group_rolling_flat(df_cs5, [team_col], "_cs5", 5, 3)
        df.loc[df_cs5["_orig_idx"].values, f"f_clean_sheet_rate5_{side}"] = cs5_roll

    df["f_clean_sheet_rate5_diff"] = (
        df["f_clean_sheet_rate5_home"] - df["f_clean_sheet_rate5_away"]
    ).round(4)

    return df
def _shin_2way_vectorized(home_odds: np.ndarray, away_odds: np.ndarray) -> np.ndarray:
    """Devig Shin k=2: P(home) por fila. NaN donde las cuotas no son válidas
    (<= 1.0 o no finitas).

    DEVIG-001: delegaba en una copia local de la aproximación z=over/(over+2)
    que se desincronizaba de la función canónica (implied_prob_shin de
    ev_calculator, que el CLV usa). Ahora delega directamente en la canónica
    fila a fila: mismo contrato, una sola fuente de verdad. f_consensus_ah_ou
    es OFF del entrenamiento (no está en get_feature_columns), así que esta
    alineación no desalinea el modelo activo."""
    from inversion.betting.ev_calculator import implied_prob_shin

    home_odds = np.asarray(home_odds, dtype=float)
    away_odds = np.asarray(away_odds, dtype=float)
    out = np.full(home_odds.shape, np.nan, dtype=float)
    n = len(home_odds)
    for i in range(n):
        h = home_odds[i]
        a = away_odds[i]
        if not (np.isfinite(h) and np.isfinite(a) and h > 1.0 and a > 1.0):
            continue
        p = implied_prob_shin(np.array([h, a]))
        out[i] = p[0]
    return out


def _consensus_ah_ou_vectorized(
    ah_home: np.ndarray, ah_away: np.ndarray,
    ou_over: np.ndarray, ou_under: np.ndarray,
) -> np.ndarray:
    """Blend log-lineal AH+O/U apertura (LIT-006) vectorizado.

    media logit simple (pesos fijos 0.5/0.5, sin parámetros entrenados) de
    P(local cubre AH) y P(over 2.5), ambas deviggeadas con Shin desde cuotas
    de APERTURA (AvgAHH/AvgAHA y Avg>2.5/Avg<2.5). Devuelve p_consensus por
    fila; NaN si falta alguno de los dos mercados.
    """
    ah_home = np.asarray(ah_home, dtype=float)
    ah_away = np.asarray(ah_away, dtype=float)
    ou_over = np.asarray(ou_over, dtype=float)
    ou_under = np.asarray(ou_under, dtype=float)
    p_ah = _shin_2way_vectorized(ah_home, ah_away)
    p_ou = _shin_2way_vectorized(ou_over, ou_under)
    valid = np.isfinite(p_ah) & np.isfinite(p_ou)
    out = np.full(p_ah.shape, np.nan, dtype=float)
    if not valid.any():
        return out
    pai = np.clip(p_ah[valid], 1e-9, 1.0 - 1e-9)
    poi = np.clip(p_ou[valid], 1e-9, 1.0 - 1e-9)
    logit_ah = np.log(pai / (1.0 - pai))
    logit_ou = np.log(poi / (1.0 - poi))
    logit_c = 0.5 * logit_ah + 0.5 * logit_ou
    out[valid] = 1.0 / (1.0 + np.exp(-logit_c))
    return out


def add_market_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Features derivadas de cuotas de mercado PRE-PARTIDO (sin leakage).

    GARANTÍA ANTI-LEAKAGE:
    - Solo se usan cuotas de apertura (mkt_open_*) y O/U (mkt_open_over25).
    - Las cuotas de cierre (mkt_close_*) se usan SOLO para el movimiento
      apertura→cierre, que refleja información pública ya incorporada al mercado
      antes del partido — no hay leakage porque es información ex-ante.
    - NUNCA se usan cuotas post-partido ni resultados.

    Por qué incluir estas features:
    - f_prob_mkt_home:  Probabilidad implícita Shin de apertura. corr=+0.388 con
                        resultado local — mayor señal que cualquier feature del modelo.
                        Representa el consenso agregado de miles de apostadores
                        con información privada (lesiones, meteorología, etc.).
    - f_prob_mkt_draw:  Probabilidad implícita Shin del empate. corr=+0.150 con
                        resultado empate. CRÍTICO en zonas [1.5-2.0) y [2.5-3.5)
                        donde la tasa de empate es 26-32% — sin esta feature el
                        modelo no puede estimar correctamente los lambdas ahí.
                        Se calcula del mismo ps vectorizado que home/away, era
                        ps[:,1] que se computaba pero se descartaba.
    - f_mkt_move_h:     Movimiento de cuota open→close (% cambio relativo).
                        corr=-0.137 con victoria local. Captura flujo de dinero
                        informado post-apertura (ej: noticia de baja clave).
    - f_ou25_implied:   Probabilidad implícita over 2.5 goles. corr=+0.237 con
                        goles_home. El mercado de totales tiene información sobre
                        el ritmo esperado del partido que el modelo no tiene.

    Estas features NO crean leakage en la calibración Brier porque son observables
    antes del pitido inicial. Son inputs del modelo igual que el ELO.
    """
    df = df.copy()

    # ── Probabilidad implícita Shin de apertura ───────────────────────────────
    oh = df.get("mkt_open_h", pd.Series(dtype=float))
    od = df.get("mkt_open_d", pd.Series(dtype=float))
    oa = df.get("mkt_open_a", pd.Series(dtype=float))

    valid_1x2 = (oh > 1.0) & (od > 1.0) & (oa > 1.0) & oh.notna() & od.notna() & oa.notna()

    if valid_1x2.any():
        ph_shin  = pd.Series(np.nan, index=df.index)
        pd_shin  = pd.Series(np.nan, index=df.index)   # NUEVO: empate
        pa_shin  = pd.Series(np.nan, index=df.index)
        p_ou     = pd.Series(np.nan, index=df.index)

        oh_v = oh[valid_1x2].values.astype(float)
        od_v = od[valid_1x2].values.astype(float)
        oa_v = oa[valid_1x2].values.astype(float)

        # Shin vectorizado (N,3)
        p_raw  = np.stack([1/oh_v, 1/od_v, 1/oa_v], axis=1)
        over   = p_raw.sum(axis=1) - 1.0
        no_ov  = over <= 1e-6
        ps     = np.zeros_like(p_raw)
        if no_ov.any():
            ps[no_ov] = p_raw[no_ov] / p_raw[no_ov].sum(axis=1, keepdims=True)
        if (~no_ov).any():
            # CONTRATO DE ENTRENAMIENTO (DEVIG-001): aproximación de un paso
            # z=over/(over+n) — el modelo activo se entrenó con esta definición
            # de f_prob_mkt_*. La función canónica completa es
            # ev_calculator.implied_prob_shin (la usa clv.py para el CLV).
            # Alinear ESTAS features con la función canónica requiere
            # REENTRENAR el modelo; cambiar aquí en caliente desalinearía la
            # señal en vivo (scan.py) respecto al entrenamiento.
            z  = over[~no_ov] / (over[~no_ov] + 3)
            p2 = p_raw[~no_ov]
            d  = np.sum(p2**2, axis=1, keepdims=True)
            s  = (np.sqrt(z[:,None]**2 + 4*(1-z[:,None])*p2**2/d) - z[:,None]) / (2*(1-z[:,None]))
            ps[~no_ov] = s / s.sum(axis=1, keepdims=True)

        idx = df.index[valid_1x2]
        ph_shin.iloc[df.index.get_indexer(idx)] = ps[:, 0]
        pd_shin.iloc[df.index.get_indexer(idx)] = ps[:, 1]   # NUEVO: antes ps[:,1] se descartaba
        pa_shin.iloc[df.index.get_indexer(idx)] = ps[:, 2]

        # O/U 2.5 implied prob (over) — CONTRATO DE ENTRENAMIENTO (DEVIG-001):
        # 1/cuota BRUTA, sin devigar. El modelo activo se entrenó así; cambiar
        # a devigada requiere reentrenar (alinear con implied_prob_shin).
        if "mkt_open_over25" in df.columns:
            mask_ou = df["mkt_open_over25"].notna() & (df["mkt_open_over25"] > 1.0)
            p_ou[mask_ou] = 1.0 / df.loc[mask_ou, "mkt_open_over25"]

        df["f_prob_mkt_home"] = ph_shin
        df["f_prob_mkt_draw"] = pd_shin   # NUEVO
        df["f_prob_mkt_away"] = pa_shin
        df["f_ou25_implied"]  = p_ou
    else:
        df["f_prob_mkt_home"] = np.nan
        df["f_prob_mkt_draw"] = np.nan    # NUEVO
        df["f_prob_mkt_away"] = np.nan
        df["f_ou25_implied"]  = np.nan

    # ── Consenso multi-mercado AH + O/U apertura (LIT-006) ────────────────────
    # f_consensus_ah_ou = blend log-lineal (media logit simple, pesos fijos
    # 0.5/0.5, sin parámetros entrenados) del devig Shin de APERTURA de la
    # cuota AH (AvgAHH/AvgAHA — P(local cubre)) y del devig Shin de APERTURA
    # del total 2.5 (Avg>2.5/Avg<2.5 — P(over)). La decisión AH del pipeline
    # se toma a APERTURA: usar cierre sería leakage (explorer-LIT-006 punto 4,
    # misma política que f_pinnacle_ou_implied en LEAKY_FEATURES).
    # Additiva y OFF por defecto: NO está en get_feature_columns() (contrato de
    # entrenamiento) — solo se materializa en el parquet para diagnóstico/OOS.
    ah_h = df.get("AvgAHH", pd.Series(dtype=float))
    ah_a = df.get("AvgAHA", pd.Series(dtype=float))
    ou_o = df.get("Avg>2.5", pd.Series(dtype=float))
    ou_u = df.get("Avg<2.5", pd.Series(dtype=float))
    if ah_h.notna().any() and ah_a.notna().any() and ou_o.notna().any() and ou_u.notna().any():
        df["f_consensus_ah_ou"] = _consensus_ah_ou_vectorized(
            ah_h.to_numpy(dtype=float), ah_a.to_numpy(dtype=float),
            ou_o.to_numpy(dtype=float), ou_u.to_numpy(dtype=float),
        )
    else:
        df["f_consensus_ah_ou"] = np.nan

    # ── Movimiento de cuota apertura→cierre ───────────────────────────────────
    # Refleja flujo de dinero informado (bajas de último minuto, meteorología, etc.)
    # Solo calculado cuando ambas cuotas están disponibles.
    ch = df.get("mkt_close_h", pd.Series(dtype=float))
    cd = df.get("mkt_close_d", pd.Series(dtype=float))
    ca = df.get("mkt_close_a", pd.Series(dtype=float))

    if ch.notna().any() and ca.notna().any():
        valid_move = valid_1x2 & ch.notna() & cd.notna() & ca.notna() & (ch > 1.0) & (cd > 1.0) & (ca > 1.0)
        move_h = pd.Series(np.nan, index=df.index)
        move_d = pd.Series(np.nan, index=df.index)  # NUEVO: movimiento cuota empate
        move_a = pd.Series(np.nan, index=df.index)
        pd_shin_close = pd.Series(np.nan, index=df.index)  # NUEVO: Shin draw de cierre

        if valid_move.any():
            move_h[valid_move] = (ch[valid_move] - oh[valid_move]) / oh[valid_move].clip(lower=0.01)
            move_d[valid_move] = (cd[valid_move] - od[valid_move]) / od[valid_move].clip(lower=0.01)
            move_a[valid_move] = (ca[valid_move] - oa[valid_move]) / oa[valid_move].clip(lower=0.01)

            # Shin de cierre para el empate — incorpora flujo informado tardío
            ch_v = ch[valid_move].values.astype(float)
            cd_v = cd[valid_move].values.astype(float)
            ca_v = ca[valid_move].values.astype(float)
            p_cl  = np.stack([1/ch_v, 1/cd_v, 1/ca_v], axis=1)
            ov_cl = p_cl.sum(1) - 1
            z_cl  = ov_cl / (ov_cl + 3)
            d_cl  = np.sum(p_cl**2, axis=1, keepdims=True)
            s_cl  = (np.sqrt(z_cl[:,None]**2 + 4*(1-z_cl[:,None])*p_cl**2/d_cl) - z_cl[:,None]) / (2*(1-z_cl[:,None]))
            ps_cl = s_cl / s_cl.sum(1, keepdims=True)
            pd_shin_close.iloc[df.index.get_indexer(df.index[valid_move])] = ps_cl[:, 1]

        df["f_mkt_move_h"]          = move_h
        df["f_mkt_move_d"]          = move_d          # NUEVO
        df["f_mkt_move_a"]          = move_a
        df["f_close_draw_shin"]     = pd_shin_close   # NUEVO

        # ── Pinnacle closing Shin probabilities (home/draw/away) ────────────
        # Probabilidades Shin completas derivadas de Pinnacle closing odds.
        # Sirven como baseline del mercado para el modelo ensemble.
        pinn_home = pd.Series(np.nan, index=df.index)
        pinn_draw = pd.Series(np.nan, index=df.index)
        pinn_away = pd.Series(np.nan, index=df.index)
        if valid_move.any():
            # Reusar las probabilidades Shin ya calculadas
            pinn_home.iloc[df.index.get_indexer(df.index[valid_move])] = ps_cl[:, 0]
            pinn_draw.iloc[df.index.get_indexer(df.index[valid_move])] = ps_cl[:, 1]
            pinn_away.iloc[df.index.get_indexer(df.index[valid_move])] = ps_cl[:, 2]
        df["f_pinnacle_close_home"] = pinn_home
        df["f_pinnacle_close_draw"] = pinn_draw
        df["f_pinnacle_close_away"] = pinn_away
    else:
        df["f_mkt_move_h"]      = np.nan
        df["f_mkt_move_d"]      = np.nan              # NUEVO
        df["f_mkt_move_a"]      = np.nan
        df["f_close_draw_shin"] = np.nan              # NUEVO
        df["f_pinnacle_close_home"] = np.nan
        df["f_pinnacle_close_draw"] = np.nan
        df["f_pinnacle_close_away"] = np.nan

    # ── Pinnacle O/U closing — probabilidad implícita de over 2.5 goles ───────
    # PC>2.5 / P>2.5 son las cuotas de cierre de Pinnacle para over 2.5.
    # corr=+0.254 con total_goals, disponible 94.8%.
    # Más informativa que mkt_open_over25 (open) por incorporar flujo tardío.
    pinnacle_over_col = None
    for col in ["PC>2.5", "P>2.5"]:  # preferir cierre Pinnacle
        if col in df.columns and df[col].notna().mean() > 0.3:
            pinnacle_over_col = col
            break

    if pinnacle_over_col:
        mask_pc = df[pinnacle_over_col].notna() & (df[pinnacle_over_col] > 1.0)
        f_pc = pd.Series(np.nan, index=df.index)
        f_pc[mask_pc] = 1.0 / df.loc[mask_pc, pinnacle_over_col]
        df["f_pinnacle_ou_implied"] = f_pc
    else:
        df["f_pinnacle_ou_implied"] = np.nan

    return df


def add_sot_efficiency_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Eficiencia de disparo: ratio SoT/shots rolling por equipo.

    shots_on_target tiene corr=+0.562 con goles del mismo partido (leakage),
    pero el rolling de partidos anteriores (shift(1)) es señal legítima
    de la calidad ofensiva histórica del equipo.

    f_sot_ratio_home/away: SoT_r5 / shots_r5 = precisión histórica de disparo.
    Captura la diferencia entre equipos que generan disparos de calidad vs
    equipos que disparan mucho desde mala posición.
    """
    df = df.copy()

    for side in ["home", "away"]:
        sot_col  = f"shots_on_target_{side}"
        shot_col = f"shots_{side}"
        ratio_col = f"f_sot_ratio_{side}"
        team_col  = f"{side}_team"

        if sot_col not in df.columns or shot_col not in df.columns:
            df[ratio_col] = np.nan
            continue

        result = pd.Series(np.nan, index=df.index)
        for team, grp in df.groupby(team_col):
            grp = grp.sort_values("date")
            sot_r  = grp[sot_col].shift(1).rolling(5, min_periods=2).mean()
            shot_r = grp[shot_col].shift(1).rolling(5, min_periods=2).mean()
            ratio  = (sot_r / shot_r.clip(lower=0.1)).clip(0.0, 1.0)
            result.loc[grp.index] = ratio.values
        df[ratio_col] = result

    # ── Volatilidad histórica de cuotas por equipo (ex-ante, sin leakage) ────
    # Cuánto suelen moverse las cuotas de apertura→cierre en los partidos de
    # cada equipo. Es una propiedad estructural del equipo (alta incertidumbre
    # sobre alineación, lesiones recurrentes, etc.) — observable ex-ante porque
    # se calcula solo sobre partidos ANTERIORES al actual (shift+rolling).
    #
    # f_odds_vol_home: volatilidad media del movimiento de cuota local en los
    #                  últimos 10 partidos como local.
    # f_odds_vol_away: ídem para el visitante.
    # f_overround_open: overround de apertura Pinnacle — proxy de incertidumbre
    #                   del mercado antes de recibir flujo informado.
    #
    # Alta volatilidad histórica → más información privada disponible sobre ese
    # equipo → más difícil para el modelo → calibrar con más cautela.
    if all(c in df.columns for c in ["mkt_open_h", "mkt_open_d", "mkt_open_a",
                                      "mkt_close_h", "mkt_close_d", "mkt_close_a"]):
        # Movimiento absoluto de la cuota local (|open - close| / open)
        valid_mv = (
            df["mkt_open_h"].notna() & df["mkt_close_h"].notna() &
            (df["mkt_open_h"] > 1.0)  & (df["mkt_close_h"] > 1.0)
        )
        abs_move_h = pd.Series(np.nan, index=df.index)
        abs_move_a = pd.Series(np.nan, index=df.index)
        abs_move_h[valid_mv] = (
            (df.loc[valid_mv, "mkt_close_h"] - df.loc[valid_mv, "mkt_open_h"]).abs()
            / df.loc[valid_mv, "mkt_open_h"]
        )
        abs_move_a[valid_mv] = (
            (df.loc[valid_mv, "mkt_close_a"] - df.loc[valid_mv, "mkt_open_a"]).abs()
            / df.loc[valid_mv, "mkt_open_a"]
        )

        vol_home_result = pd.Series(np.nan, index=df.index)
        vol_away_result = pd.Series(np.nan, index=df.index)

        df["_abs_move_h"] = abs_move_h
        df["_abs_move_a"] = abs_move_a

        for team, grp_idx in df.groupby("home_team").groups.items():
            grp = df.loc[grp_idx].sort_values("date")
            vol = grp["_abs_move_h"].shift(1).rolling(10, min_periods=3).mean()
            vol_home_result.loc[grp.index] = vol.values

        for team, grp_idx in df.groupby("away_team").groups.items():
            grp = df.loc[grp_idx].sort_values("date")
            vol = grp["_abs_move_a"].shift(1).rolling(10, min_periods=3).mean()
            vol_away_result.loc[grp.index] = vol.values

        df["f_odds_vol_home"] = vol_home_result
        df["f_odds_vol_away"] = vol_away_result
        df.drop(columns=["_abs_move_h", "_abs_move_a"], inplace=True)
    else:
        df["f_odds_vol_home"] = np.nan
        df["f_odds_vol_away"] = np.nan

    # Overround de apertura — refleja incertidumbre del mercado
    # Menor overround = mercado más seguro de la cuota (menos margen)
    # Mayor overround = más incertidumbre (equipos menos conocidos, ligas menores)
    if all(c in df.columns for c in ["mkt_open_h", "mkt_open_d", "mkt_open_a"]):
        valid_or = (
            df["mkt_open_h"].notna() & df["mkt_open_d"].notna() &
            df["mkt_open_a"].notna() &
            (df["mkt_open_h"] > 1.0) & (df["mkt_open_d"] > 1.0) & (df["mkt_open_a"] > 1.0)
        )
        overround = pd.Series(np.nan, index=df.index)
        overround[valid_or] = (
            1.0 / df.loc[valid_or, "mkt_open_h"] +
            1.0 / df.loc[valid_or, "mkt_open_d"] +
            1.0 / df.loc[valid_or, "mkt_open_a"] - 1.0
        )
        df["f_overround_open"] = overround
    else:
        df["f_overround_open"] = np.nan

    return df


# ══════════════════════════════════════════════════════════════════════════════
# LIT-008 — PRESIÓN / xG PRE-MATCH CON DECAY TEMPORAL (OFF-CONTRACT)
# ══════════════════════════════════════════════════════════════════════════════
# Media móvil con decaimiento exponencial POR DÍAS (semivida fija) del historial
# de TIRO/xG de cada equipo, calculada SOLO con partidos ANTERIORES al actual.
#
# GARANTÍA ANTI-LEAKAGE:
#   - Cada fila se computa con el historial acumulado hasta la fila anterior
#     (la actualización del historial ocurre DESPUÉS de computar la fila).
#   - NUNCA se usan las stats del partido en curso (shift temporal equivalente
#     al shift(1) de los rolling clásicos, pero con peso exponencial por días).
#   - Idéntico patrón secuencial que add_opponent_adjusted_xg / home_advantage.
#
# Por qué decay por DÍAS y no ventana fija de N partidos:
#   - Ya existen rolling por conteo (f_xg_*_r{w}, f_sot_*_r{w} con shift(1)) y
#     EWMA por partido (f_ewma_xg_*). El decay temporal valora los partidos por
#     antigüedad REAL: una baja de 6 semanas pesa menos que 6 jornadas seguidas.
#   - Es el "medias móviles decay de xG/tiro/presión" de la hipótesis LIT-008.
#
# Poseción y EPV: no existen columnas crudas en el datastore (verificado en los
# 8 parquets pooled) → se usa la señal disponible: xG a favor/en contra, tiros a
# puerta, córners (proxy de presión) y un índice compuesto de esfuerzo.
#
# OFF-CONTRACT: estas columnas NO entran en get_feature_columns() (patrón
# LIT-006/f_consensus_ah_ou). El entrenamiento de producción no las consume
# salvo activación explícita tras medir la ganancia OOS.
PRESS_DECAY_HALF_LIFE = 180.0      # semivida del decaimiento exponencial (días)
PRESS_MIN_PRIOR = 3                # mínimo de partidos previos con dato válido

PRESS_FEATURE_COLUMNS: list[str] = [
    "f_press_xg_for_home", "f_press_xg_for_away",
    "f_press_xg_against_home", "f_press_xg_against_away",
    "f_press_xg_diff",
    "f_press_sot_for_home", "f_press_sot_for_away",
    "f_press_corners_for_home", "f_press_corners_for_away",
    "f_press_effort_home", "f_press_effort_away",
    "f_press_effort_diff",
]


def add_xg_pressure_features(df: pd.DataFrame) -> pd.DataFrame:
    """Features pre-match de presión/xG con decaimiento temporal (LIT-008).

    Para cada partido y cada equipo, media ponderada por decaimiento
    exponencial (semivida PRESS_DECAY_HALF_LIFE) de las stats del historial
    PREVIO del equipo: xG a favor/en contra, tiros a puerta, córners e índice
    de esfuerzo (tiros + tiros a puerta + córners). Sin datos del propio
    partido (anti-leakage estricto por construcción).

    Columnas generadas (OFF-CONTRACT, ver PRESS_FEATURE_COLUMNS):
      f_press_xg_for_{home,away}       : xG histórico a favor (decay)
      f_press_xg_against_{home,away}   : xG histórico en contra (decay)
      f_press_xg_diff                  : ventaja ofensiva local - visitante
      f_press_sot_for_{home,away}      : tiros a puerta históricos (decay)
      f_press_corners_for_{home,away}  : córners históricos (decay)
      f_press_effort_{home,away}       : índice compuesto de esfuerzo (decay)
      f_press_effort_diff              : ventaja de esfuerzo local - visitante

    NaN si el equipo no tiene PRESS_MIN_PRIOR partidos previos con dato válido
    (LightGBM imputa con splitting condicional, igual que el resto del pipeline).
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    home_arr = df["home_team"].to_numpy(dtype=str, na_value="")
    away_arr = df["away_team"].to_numpy(dtype=str, na_value="")
    date_arr = pd.to_datetime(df["date"]).to_numpy()

    def _col(name: str) -> np.ndarray:
        if name in df.columns:
            return cast(np.ndarray, df[name].to_numpy(dtype=float, na_value=np.nan))
        return np.full(len(df), np.nan)

    xg_h, xg_a = _col("xg_home"), _col("xg_away")
    sh_h, sh_a = _col("shots_home"), _col("shots_away")
    sot_h, sot_a = _col("shots_on_target_home"), _col("shots_on_target_away")
    cor_h, cor_a = _col("corners_home"), _col("corners_away")
    has_xg = xg_h[np.isfinite(xg_h)].size / max(len(df), 1) > 0.30

    # Historial por equipo: stat_key -> [num, den, cnt, last_date] (O(1)/fila).
    # num/den = Σ w_j·v_j / Σ w_j con w_j ∝ exp(-ln2·(D_ref - D_j)/HL): el factor
    # común exp(-ln2·D_ref/HL) se cancela en la razón, así que manteniendo la
    # suma relativa a la última fecha insertada la media decay es exacta y
    # constante por fila (idéntico al recompute naive, sin coste cuadrático).
    hist: dict[str, dict[str, list[Any]]] = {}

    def _decayed_mean(acc: list[Any]) -> float:
        """Media ponderada exponencialmente por días (O(1) usando el acumulador)."""
        if acc is None or acc[2] < PRESS_MIN_PRIOR:
            return float("nan")
        return float(acc[0] / acc[1])

    def _push(acc: list[Any], date: pd.Timestamp, value: float) -> None:
        """Inserta value en el acumulador decay (reajusta escala a la nueva fecha)."""
        if not np.isfinite(value):
            return
        if acc[2] == 0:
            acc[0], acc[1], acc[2], acc[3] = value, 1.0, 1, date
            return
        days = (date - acc[3]).days
        scale = np.exp(-np.log(2) * max(days, 0) / PRESS_DECAY_HALF_LIFE)
        acc[0] = acc[0] * scale + value
        acc[1] = acc[1] * scale + 1.0
        acc[2] += 1
        acc[3] = date

    n = len(df)
    out_xgf_h = np.full(n, np.nan)
    out_xgf_a = np.full(n, np.nan)
    out_xga_h = np.full(n, np.nan)
    out_xga_a = np.full(n, np.nan)
    out_sot_h = np.full(n, np.nan)
    out_sot_a = np.full(n, np.nan)
    out_cor_h = np.full(n, np.nan)
    out_cor_a = np.full(n, np.nan)
    out_eff_h = np.full(n, np.nan)
    out_eff_a = np.full(n, np.nan)

    for i in range(n):
        h, a = home_arr[i], away_arr[i]
        ref = pd.Timestamp(date_arr[i])

        hh = hist.setdefault(h, {})
        ah = hist.setdefault(a, {})

        # ── Media decay del historial PREVIO (sin el partido actual) ────────
        out_xgf_h[i] = _decayed_mean(hh.get("xgf", None))
        out_xgf_a[i] = _decayed_mean(ah.get("xgf", None))
        out_xga_h[i] = _decayed_mean(hh.get("xga", None))
        out_xga_a[i] = _decayed_mean(ah.get("xga", None))
        out_sot_h[i] = _decayed_mean(hh.get("sot", None))
        out_sot_a[i] = _decayed_mean(ah.get("sot", None))
        out_cor_h[i] = _decayed_mean(hh.get("corners", None))
        out_cor_a[i] = _decayed_mean(ah.get("corners", None))
        out_eff_h[i] = _decayed_mean(hh.get("effort", None))
        out_eff_a[i] = _decayed_mean(ah.get("effort", None))

        # ── Actualizar historial DESPUÉS de computar (anti-leakage) ─────────
        def _effort(sh: float, sot: float, cor: float) -> float:
            return float(sh) + (sot if np.isfinite(sot) else 0.0) + (cor if np.isfinite(cor) else 0.0)

        if has_xg:
            _push(hh.setdefault("xgf", [0.0, 1.0, 0, ref]), ref, xg_h[i])
            _push(ah.setdefault("xga", [0.0, 1.0, 0, ref]), ref, xg_h[i])
            _push(ah.setdefault("xgf", [0.0, 1.0, 0, ref]), ref, xg_a[i])
            _push(hh.setdefault("xga", [0.0, 1.0, 0, ref]), ref, xg_a[i])
        _push(hh.setdefault("sot", [0.0, 1.0, 0, ref]), ref, sot_h[i])
        _push(ah.setdefault("sot", [0.0, 1.0, 0, ref]), ref, sot_a[i])
        _push(hh.setdefault("corners", [0.0, 1.0, 0, ref]), ref, cor_h[i])
        _push(ah.setdefault("corners", [0.0, 1.0, 0, ref]), ref, cor_a[i])
        _push(hh.setdefault("effort", [0.0, 1.0, 0, ref]), ref, _effort(sh_h[i], sot_h[i], cor_h[i]))
        _push(ah.setdefault("effort", [0.0, 1.0, 0, ref]), ref, _effort(sh_a[i], sot_a[i], cor_a[i]))

    df["f_press_xg_for_home"]     = np.clip(out_xgf_h, 0.05, 6.0).round(4)
    df["f_press_xg_for_away"]     = np.clip(out_xgf_a, 0.05, 6.0).round(4)
    df["f_press_xg_against_home"] = np.clip(out_xga_h, 0.05, 6.0).round(4)
    df["f_press_xg_against_away"] = np.clip(out_xga_a, 0.05, 6.0).round(4)
    df["f_press_xg_diff"] = (df["f_press_xg_for_home"] - df["f_press_xg_for_away"]).round(4)
    df["f_press_sot_for_home"]     = np.clip(out_sot_h, 0.0, 20.0).round(4)
    df["f_press_sot_for_away"]     = np.clip(out_sot_a, 0.0, 20.0).round(4)
    df["f_press_corners_for_home"] = np.clip(out_cor_h, 0.0, 25.0).round(4)
    df["f_press_corners_for_away"] = np.clip(out_cor_a, 0.0, 25.0).round(4)
    df["f_press_effort_home"]      = np.clip(out_eff_h, 0.0, 60.0).round(4)
    df["f_press_effort_away"]      = np.clip(out_eff_a, 0.0, 60.0).round(4)
    df["f_press_effort_diff"] = (df["f_press_effort_home"] - df["f_press_effort_away"]).round(4)

    return df


def compute_temporal_weights(
    df: pd.DataFrame,
    reference_date: Optional[pd.Timestamp] = None,
) -> pd.Series:
    """Pesos de decaimiento exponencial. Semivida: 180 días."""
    if reference_date is None:
        reference_date = df["date"].max()
    days_ago = (reference_date - df["date"]).dt.days.clip(lower=0)
    w = np.exp(-np.log(2) / DECAY_HALF_LIFE * days_ago)
    return w / w.max()


# ══════════════════════════════════════════════════════════════════════════════
# PIPELINE PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════
