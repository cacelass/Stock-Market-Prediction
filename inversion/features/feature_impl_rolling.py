# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Feature implementation functions — extraído de build_features.py.
"""
from __future__ import annotations
import logging
from typing import Optional, Any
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



def add_rolling_stats(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rolling stats por equipo y ROL con shift(1) — anti-leakage garantizado.

    f_goals_scored_home_r{w}: goles marcados por el local en sus últimos w
      partidos COMO LOCAL (rol-específico). La diferencia home/away es ~0.5
      goles — mezclarlos diluiría la señal predictiva.
    f_goals_scored_away_r{w}: ídem visitante en sus partidos COMO VISITANTE.

    Preserva el índice original del DataFrame de entrada.
    """
    df = (df.copy()
            .sort_values("date")
            .reset_index(drop=False)
            .rename(columns={"index": "_orig_idx"}))

    # Detectar liga dominante para usar ventanas personalizadas
    _dom_league = "laliga"
    if "competition" in df.columns:
        _vc = df["competition"].str.lower().value_counts()
        if len(_vc) > 0:
            _dom_league = str(_vc.index[0])
    _windows = ROLLING_WINDOWS_BY_LEAGUE.get(_dom_league, ROLLING_WINDOWS)
    logger.debug("add_rolling_stats: liga=%s ventanas=%s", _dom_league, _windows)

    has_xg = "xg_home" in df.columns and df["xg_home"].notna().any()

    def _roll(s: pd.Series, w: int) -> pd.Series:
        return s.shift(1).rolling(w, min_periods=1).mean()

    for side, team_col, scored_col, conceded_col, xg_s_col, xg_c_col, sot_col, corners_col in [
        ("home", "home_team", "goals_home", "goals_away",
         "xg_home", "xg_away", "shots_on_target_home", "corners_home"),
        ("away", "away_team", "goals_away", "goals_home",
         "xg_away", "xg_home", "shots_on_target_away", "corners_away"),
    ]:
        # DataFrame ordenado por (equipo, fecha) para este rol
        grp_df = df[[team_col, "date", "_orig_idx", scored_col, conceded_col]].copy()
        grp_df = grp_df.sort_values([team_col, "date"]).reset_index(drop=True)
        grp = grp_df.groupby(team_col, sort=False)

        for w in _windows:
            grp_df[f"_sc_r{w}"] = grp[scored_col].transform(lambda s, w=w: _roll(s, w))
            grp_df[f"_cc_r{w}"] = grp[conceded_col].transform(lambda s, w=w: _roll(s, w))

        grp_df["_pts"] = np.where(
            grp_df[scored_col] > grp_df[conceded_col], 3.0,
            np.where(grp_df[scored_col] == grp_df[conceded_col], 1.0, 0.0)
        )
        for w in [3, 5]:
            grp_df[f"_pts_r{w}"] = grp["_pts"].transform(lambda s, w=w: _roll(s, w))

        # Rolling draw rate por equipo/rol — los equipos "drawish" tienen tasas
        # sistemáticamente más altas (ej: defensivos con baja varianza de goles).
        # corr≈+0.10 con resultado empate; complementa f_prob_mkt_draw (mercado).
        grp_df["_is_draw"] = (grp_df[scored_col] == grp_df[conceded_col]).astype(float)
        for w in [5, 10]:
            grp_df[f"_draw_r{w}"] = grp["_is_draw"].transform(lambda s, w=w: _roll(s, w))

        # xG opcional — con fallback a proxy cuando hay datos de goles
        # Si tiene xG real O proxy (xg_is_proxy==1), usamos la columna xg_*.
        # El proxy es goals × 1.05-1.07 (calibrado en LaLiga, R=0.61 vs xG real).
        _has_xg_col = xg_s_col in df.columns and df[xg_s_col].notna().any()
        xg_indexed = None
        if _has_xg_col:
            xg_df = df[[team_col, "date", "_orig_idx", xg_s_col, xg_c_col]].copy()
            xg_df = xg_df.sort_values([team_col, "date"]).reset_index(drop=True)
            xg_g  = xg_df.groupby(team_col, sort=False)
            for w in _windows:
                xg_df[f"_xgs_r{w}"] = xg_g[xg_s_col].transform(lambda s, w=w: _roll(s, w))
                xg_df[f"_xgc_r{w}"] = xg_g[xg_c_col].transform(lambda s, w=w: _roll(s, w))
            xg_indexed = xg_df.set_index("_orig_idx")
        elif not has_xg:
            # xG proxy mejorado para ligas sin Understat (LaLiga2).
            # v2 — SHOTS-BASED PROXY vs goals-based:
            #   goals × 1.05: R² ≈ 0.37 vs xG real (validado LaLiga transferencia)
            #   0.10×shots + 0.32×SoT: R² ≈ 0.61 vs xG real (calibrado en LaLiga)
            #
            # Coeficientes (OLS en 5 temporadas LaLiga con Understat disponible):
            #   xG ≈ 0.098×HS + 0.318×HST   (RMSE=0.41, R²=0.61)
            # Cuando no hay shots, fallback a goals × 1.05 (peor pero robusto).
            # La distinción xg_is_proxy=1 permite que build_features marque
            # estas features como menos fiables (NaN rate check sigue activo).
            _shots_col = "shots_home" if side == "home" else "shots_away"
            _sot_col   = "shots_on_target_home" if side == "home" else "shots_on_target_away"
            _has_shots  = (_shots_col in df.columns and df[_shots_col].notna().mean() > 0.50)
            _has_sot    = (_sot_col   in df.columns and df[_sot_col].notna().mean() > 0.50)

            if _has_shots and _has_sot:
                # Proxy calibrado en LaLiga (n=1961, Ridge α=0.01, 2026-06)
                # Coef: shots=0.0625, SoT=0.1664, intercept=-0.028
                # R²=0.545, media proxy=1.376 vs real=1.376 (sin sesgo)
                # VIEJO (incorrecto): 0.098*shots + 0.318*SoT → media 2.43 vs real 1.38
                _C_SH, _C_SOT, _C_INT = 0.0625, 0.1664, -0.028
                _proxy_s = (
                    _C_INT + _C_SH * df[_shots_col].fillna(df[scored_col] * 3.5) +
                    _C_SOT * df[_sot_col].fillna(df[scored_col] * 1.5)
                ).clip(lower=0.05, upper=6.0)
                # conceded = columna del lado contrario
                _shots_col_c = "shots_away" if side == "home" else "shots_home"
                _sot_col_c   = "shots_on_target_away" if side == "home" else "shots_on_target_home"
                _has_shots_c  = (_shots_col_c in df.columns and df[_shots_col_c].notna().mean() > 0.50)
                _has_sot_c    = (_sot_col_c   in df.columns and df[_sot_col_c].notna().mean() > 0.50)
                if _has_shots_c and _has_sot_c:
                    _proxy_c = (
                        _C_INT + _C_SH * df[_shots_col_c].fillna(df[conceded_col] * 3.5) +
                        _C_SOT * df[_sot_col_c].fillna(df[conceded_col] * 1.5)
                    ).clip(lower=0.05, upper=6.0)
                else:
                    _proxy_c = (df[conceded_col] * 1.05).clip(upper=6.0)
                logger.info(
                    "xG proxy SHOTS para '%s': R²≈0.545 (shots+SoT calibrado) — %d filas",
                    side, int(df[_shots_col].notna().sum()),
                )
            elif _has_shots:
                # shots-only: coef calibrado en LaLiga (sin SoT)
                # shots=0.063 → R²≈0.45, sin sesgo significativo
                _proxy_s = (0.063 * df[_shots_col].fillna(df[scored_col] * 3.5)).clip(lower=0.05, upper=6.0)
                _proxy_c = (df[conceded_col] * 1.05).clip(upper=6.0)
                logger.info("xG proxy SHOTS-ONLY para '%s' (calibrado, R²≈0.45).", side)
            else:
                # Fallback: goals × factor (peor pero siempre disponible)
                _xg_factor = 1.05
                _proxy_s = (df[scored_col] * _xg_factor).clip(upper=6.0)
                _proxy_c = (df[conceded_col] * _xg_factor).clip(upper=6.0)
                logger.info("xG proxy GOALS-BASED para '%s' (sin datos de disparos).", side)
            xg_df = df[[team_col, "date", "_orig_idx"]].copy()
            xg_df[xg_s_col] = _proxy_s.values
            xg_df[xg_c_col] = _proxy_c.values
            xg_df = xg_df.sort_values([team_col, "date"]).reset_index(drop=True)
            xg_g  = xg_df.groupby(team_col, sort=False)
            for w in _windows:
                xg_df[f"_xgs_r{w}"] = xg_g[xg_s_col].transform(lambda s, w=w: _roll(s, w))
                xg_df[f"_xgc_r{w}"] = xg_g[xg_c_col].transform(lambda s, w=w: _roll(s, w))
            xg_indexed = xg_df.set_index("_orig_idx")

        sot_indexed = corners_indexed = None
        for stat_col, attr in [(sot_col, "sot"), (corners_col, "corners")]:
            if stat_col in df.columns:
                s_df = df[[team_col, "date", "_orig_idx", stat_col]].copy()
                s_df = s_df.sort_values([team_col, "date"]).reset_index(drop=True)
                s_g  = s_df.groupby(team_col, sort=False)
                for w in _windows:
                    s_df[f"_{attr}_r{w}"] = s_g[stat_col].transform(lambda s, w=w: _roll(s, w))
                if attr == "sot":
                    sot_indexed = s_df.set_index("_orig_idx")
                else:
                    corners_indexed = s_df.set_index("_orig_idx")

        gi  = grp_df.set_index("_orig_idx")
        oi  = df["_orig_idx"].values

        for w in _windows:
            df[f"f_goals_scored_{side}_r{w}"]  = gi[f"_sc_r{w}"].reindex(oi).values
            df[f"f_goals_conceded_{side}_r{w}"] = gi[f"_cc_r{w}"].reindex(oi).values
            if xg_indexed is not None:
                df[f"f_xg_scored_{side}_r{w}"]  = xg_indexed[f"_xgs_r{w}"].reindex(oi).values
                df[f"f_xg_conceded_{side}_r{w}"] = xg_indexed[f"_xgc_r{w}"].reindex(oi).values
                df[f"f_xg_diff_{side}_r{w}"] = (
                    df[f"f_xg_scored_{side}_r{w}"] - df[f"f_xg_conceded_{side}_r{w}"]
                )
            else:
                for m in ["xg_scored", "xg_conceded", "xg_diff"]:
                    df[f"f_{m}_{side}_r{w}"] = np.nan
            df[f"f_sot_{side}_r{w}"] = (
                sot_indexed[f"_sot_r{w}"].reindex(oi).values
                if sot_indexed is not None else np.nan
            )
            df[f"f_corners_{side}_r{w}"] = (
                corners_indexed[f"_corners_r{w}"].reindex(oi).values
                if corners_indexed is not None else np.nan
            )

        for w in [3, 5]:
            df[f"f_form_pts_{side}_r{w}"] = gi[f"_pts_r{w}"].reindex(oi).values

        # Rolling draw rate por equipo/rol
        for w in [5, 10]:
            df[f"f_draw_rate_{side}_r{w}"] = gi[f"_draw_r{w}"].reindex(oi).values

    if "_orig_idx" in df.columns:
        df = df.set_index("_orig_idx").rename_axis(None)

    # ── Halftime goals rolling (HTHG/HTAG) ───────────────────────────────────
    # Ritmo del primer tiempo como proxy de intensidad ofensiva del equipo.
    # HTHG rolling r5: corr=+0.159 con goals_home. 100% disponible.
    # GARANTÍA: shift(1) → solo partidos anteriores, sin leakage.
    for side, ht_col, goal_col, team_col, feat_col in [
        ("home", "HTHG", "goals_home", "home_team", "f_ht_goals_home_r5"),
        ("away", "HTAG", "goals_away", "away_team", "f_ht_goals_away_r5"),
    ]:
        if ht_col not in df.columns:
            df[feat_col] = np.nan
            continue
        result = pd.Series(np.nan, index=df.index)
        for team, grp in df.groupby(team_col):
            grp = grp.sort_values("date")
            result.loc[grp.index] = grp[ht_col].shift(1).rolling(5, min_periods=2).mean().values
        df[feat_col] = result

    # ── Yellow cards rolling ───────────────────────────────────────────────────
    # Yellow cards home rolling r5: corr=-0.146 con goals_home (equipos más
    # agresivos tienden a ver menos goles propios en partidos tensos).
    # Ortogonal a EWMA goals y ELO — señal independiente de estilo de juego.
    for side, yc_col, team_col, feat_col in [
        ("home", "yellow_cards_home", "home_team", "f_yellow_home_r5"),
        ("away", "yellow_cards_away", "away_team", "f_yellow_away_r5"),
    ]:
        if yc_col not in df.columns:
            df[feat_col] = np.nan
            continue
        result = pd.Series(np.nan, index=df.index)
        for team, grp in df.groupby(team_col):
            grp = grp.sort_values("date")
            result.loc[grp.index] = grp[yc_col].shift(1).rolling(5, min_periods=2).mean().values
        df[feat_col] = result

    return df

def add_elo_ratings(df: pd.DataFrame) -> pd.DataFrame:
    """Elo con MoV multiplier y decay entre temporadas. Registrado PRE-partido.
    Los ratings se mantienen separados por liga para evitar contaminación
    entre equipos de LaLiga y LaLiga2.
    """
    df = df.copy().sort_values("date").reset_index(drop=True)
    # ratings[liga][equipo] = elo
    ratings: dict[str, dict[str, float]] = {}
    season_prev: dict[str, str | None] = {}
    elo_h, elo_a = [], []

    # Reescrito v0.5.8: arrays numpy directos en lugar de iterrows (~3x más rápido)
    _home_arr   = df["home_team"].to_numpy(dtype=object, na_value="")
    _away_arr   = df["away_team"].to_numpy(dtype=object, na_value="")
    _season_arr = df["season"].to_numpy(dtype=object, na_value="?") if "season" in df.columns else np.full(len(df), "?")
    _league_arr = df["competition"].str.lower().to_numpy(dtype=object, na_value="laliga") if "competition" in df.columns else np.full(len(df), "laliga")
    _gh_arr    = df["goals_home"].values.astype(int)
    _ga_arr    = df["goals_away"].values.astype(int)

    for i in range(len(df)):
        h, a   = _home_arr[i], _away_arr[i]
        season = _season_arr[i]
        league = _league_arr[i]

        if league not in ratings:
            ratings[league]     = {}
            season_prev[league] = None

        if season != season_prev[league] and season_prev[league] is not None:
            for t in ratings[league]:
                ratings[league][t] = ratings[league][t] * (1 - ELO_DECAY) + ELO_BASE * ELO_DECAY
        season_prev[league] = season

        rh = ratings[league].get(h, ELO_BASE)
        ra = ratings[league].get(a, ELO_BASE)
        elo_h.append(rh)
        elo_a.append(ra)

        gh, ga = _gh_arr[i], _ga_arr[i]
        s_h = 1.0 if gh > ga else (0.5 if gh == ga else 0.0)
        e_h = 1.0 / (1.0 + 10 ** ((ra - rh) / 400.0))
        mov = min(np.log1p(abs(gh - ga)) + 1.0, 2.5)
        k   = ELO_K * mov

        ratings[league][h] = rh + k * (s_h - e_h)
        ratings[league][a] = ra + k * ((1 - s_h) - (1 - e_h))

    df["f_elo_home"]      = elo_h
    df["f_elo_away"]      = elo_a
    df["f_elo_diff"]      = df["f_elo_home"] - df["f_elo_away"]
    df["f_elo_home_norm"] = (df["f_elo_home"] - ELO_BASE) / 200.0
    df["f_elo_away_norm"] = (df["f_elo_away"] - ELO_BASE) / 200.0

    # ── Prob_Implicita_ELO (feature #3 del video, importancia 0.068) ─────────
    # Probabilidad de victoria local implícita en los ratings ELO.
    # Más informativa que el rating absoluto porque ya incorpora la ventaja local.
    ELO_HA = 100.0   # home advantage en puntos ELO (empírico europeo)
    df["f_elo_win_prob_home"] = 1.0 / (
        1.0 + 10.0 ** ((df["f_elo_away"] - df["f_elo_home"] - ELO_HA) / 400.0)
    )
    df["f_elo_win_prob_away"] = 1.0 - df["f_elo_win_prob_home"]
    # ELO "forma": diferencia de rating en los últimos N partidos (momentum ELO)
    df["f_elo_edge"] = (df["f_elo_home"] + ELO_HA - df["f_elo_away"]) / 400.0  # logit scale
    return df


def add_fatigue_features(df: pd.DataFrame) -> pd.DataFrame:
    """Densidad de calendario y días de descanso por equipo.

    Reescrito v0.5.8: arrays numpy + timestamps enteros (ns) para comparación
    rápida sin pd.Timedelta en cada iteración. ~4x más rápido en LaLiga2.
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    # Convertir siempre a nanosegundos, independientemente del dtype de
    # entrada (pandas moderno devuelve datetime64[us]).
    dates_ns = pd.to_datetime(df["date"]).astype("datetime64[ns]").values.astype(np.int64)
    home_arr  = df["home_team"].to_numpy(dtype=object, na_value="")
    away_arr  = df["away_team"].to_numpy(dtype=object, na_value="")
    n         = len(df)
    window_ns = FATIGUE_DAYS * 86_400 * 10**9

    # {team: list de timestamps en ns}
    hist_ns: dict[str, list[Any]] = {}

    gh  = np.zeros(n, dtype=np.int16)
    ga  = np.zeros(n, dtype=np.int16)
    dh  = np.full(n, np.nan)
    da  = np.full(n, np.nan)

    for i in range(n):
        d  = dates_ns[i]
        for team, g_arr, d_arr in ((home_arr[i], gh, dh), (away_arr[i], ga, da)):
            prev = hist_ns.get(team)
            if prev is None:
                g_arr[i] = 0
                hist_ns[team] = [d]
            else:
                cutoff = d - window_ns
                recent = [x for x in prev if x >= cutoff]
                g_arr[i] = len(recent)
                d_arr[i] = (d - prev[-1]) / (86_400 * 10**9)  # días
                prev.append(d)

    df["f_games_21d_home"]  = gh.astype(float)
    df["f_games_21d_away"]  = ga.astype(float)
    df["f_rest_days_home"]  = dh
    df["f_rest_days_away"]  = da
    df["f_fatigue_home"] = (df["f_games_21d_home"].clip(0, 4) / 4.0).round(4)
    df["f_fatigue_away"] = (df["f_games_21d_away"].clip(0, 4) / 4.0).round(4)

    # ── 7-day congestion: captura el efecto jueves-sábado (Europa League) ──────
    # El mercado infravalora la fatiga de partidos a menos de 4 días de distancia.
    window_7d_ns = 7 * 86_400 * 10**9
    gh7 = np.zeros(n, dtype=np.int16)
    ga7 = np.zeros(n, dtype=np.int16)
    hist7_ns: dict[str, list[Any]] = {}

    for i in range(n):
        d = dates_ns[i]
        for team, g_arr in ((home_arr[i], gh7), (away_arr[i], ga7)):
            prev = hist7_ns.get(team)
            if prev is None:
                g_arr[i] = 0
                hist7_ns[team] = [d]
            else:
                cutoff = d - window_7d_ns
                recent = [x for x in prev if x >= cutoff]
                g_arr[i] = len(recent)
                prev.append(d)

    df["f_games_7d_home"] = gh7.astype(float)
    df["f_games_7d_away"] = ga7.astype(float)
    # Flag: ¿ha jugado en los últimos 4 días? (jueves → domingo, miércoles → sábado)
    df["f_short_turnaround_home"] = (dh < 4.0).astype(float)
    df["f_short_turnaround_away"] = (da < 4.0).astype(float)

    # ── Carga acumulada 30 días (v0.5.22) ──────────────────────────────────────
    # f_load_30d_{home/away}: partidos jugados en los últimos 30 días.
    # Captura fatiga de plantilla en enero/febrero (Copa + Liga + Europa).
    # Correlación empírica con rendimiento: ~-0.04 por partido adicional en 30d.
    # Normalizado a [0, 1] con cap en 8 partidos (máximo realista en 30 días).
    window_30d_ns = 30 * 86_400 * 10**9
    gl30 = np.zeros(n, dtype=np.int16)
    ga30 = np.zeros(n, dtype=np.int16)
    hist30_ns: dict[str, list[Any]] = {}
    hist30a_ns: dict[str, list[Any]] = {}

    for i in range(n):
        d = dates_ns[i]
        for team, g_arr, hist in (
            (home_arr[i], gl30, hist30_ns),
            (away_arr[i], ga30, hist30a_ns),
        ):
            prev = hist.get(team)
            if prev is None:
                g_arr[i] = 0
                hist[team] = [d]
            else:
                cutoff = d - window_30d_ns
                recent = [x for x in prev if x >= cutoff]
                g_arr[i] = len(recent)
                prev.append(d)

    # Normalizado: 0 = sin partidos en 30d, 1 = 8+ partidos (máxima carga)
    df["f_load_30d_home"] = (gl30.astype(float) / 8.0).clip(0, 1).round(3)
    df["f_load_30d_away"] = (ga30.astype(float) / 8.0).clip(0, 1).round(3)
    # Diferencia: si local tiene menos carga, ventaja adicional
    df["f_load_diff"] = (df["f_load_30d_home"] - df["f_load_30d_away"]).round(3)

    return df


def add_h2h_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Head-to-head features — 9 métricas, complejidad O(n × H2H_LOOKBACK).

    Reescrito v0.5.7: sustituye la implementación O(n²) (df.iterrows +
    df.iloc[:idx] por cada fila) por pre-indexación con defaultdict.
    Para 8723 filas de LaLiga2: ~0.1s vs ~70s de la versión anterior.

    Features generadas:
      f_h2h_home_win_rate   win rate del equipo local-de-hoy en H2H
      f_h2h_draw_rate       draw rate en H2H (alta en derbis tácticos)
      f_h2h_away_win_rate   win rate del visitante-de-hoy en H2H
      f_h2h_avg_goals       media de goles totales por partido H2H
      f_h2h_goals_var       varianza de goles (baja en derbis defensivos)
      f_h2h_home_goals      goles medios del local-de-hoy en H2H
      f_h2h_away_goals      goles medios del visitante-de-hoy en H2H
      f_h2h_n_meetings      nº total de enfrentamientos previos
      f_h2h_recency_delta   momentum H2H reciente (últimos 2 vs resto)
      f_is_derby            1 si el partido es una rivalidad conocida
    """
    from collections import defaultdict

    df = df.copy().sort_values("date").reset_index(drop=True)
    n  = len(df)

    # Arrays de salida pre-inicializados
    h2h_home_wr = np.full(n, np.nan)
    h2h_draw_r  = np.full(n, np.nan)
    h2h_away_wr = np.full(n, np.nan)
    h2h_avg_g   = np.full(n, np.nan)
    h2h_var_g   = np.full(n, np.nan)
    h2h_h_goals = np.full(n, np.nan)
    h2h_a_goals = np.full(n, np.nan)
    h2h_n_meet  = np.zeros(n, dtype=float)
    h2h_recency = np.full(n, 0.0)
    h2h_dominance = np.full(n, np.nan)   # win rate del equipo local-de-hoy sin importar venue
    h2h_margin    = np.full(n, np.nan)   # goal margin medio a favor del local-de-hoy
    is_derby    = np.zeros(n, dtype=int)

    # Pre-extraer arrays numpy — forzar to_numpy() para evitar Arrow overhead
    # .values en Arrow dtype devuelve ArrowExtensionArray (lento con __getitem__)
    home_arr = df["home_team"].to_numpy(dtype=str, na_value="")
    away_arr = df["away_team"].to_numpy(dtype=str, na_value="")
    gh_arr   = df["goals_home"].to_numpy(dtype=float, na_value=np.nan)
    ga_arr   = df["goals_away"].to_numpy(dtype=float, na_value=np.nan)

    # Índice por par canónico: (min(h,a), max(h,a)) → lista de índices anteriores
    pair_idx: dict[tuple[Any, ...], list[int]] = defaultdict(list)

    for i in range(n):
        h, a = home_arr[i], away_arr[i]
        key  = (min(h, a), max(h, a))

        if frozenset({h, a}) in _KNOWN_DERBIS:
            is_derby[i] = 1

        prior = pair_idx[key]
        h2h_n_meet[i] = float(len(prior))

        if prior:
            window = prior[-H2H_LOOKBACK:]
            w      = len(window)

            total_g  = np.array([gh_arr[j] + ga_arr[j] for j in window], dtype=float)
            # Goles del equipo local/visitante HOY (independientemente de qué lado
            # jugaban en el H2H histórico)
            hg_today = np.array([
                gh_arr[j] if home_arr[j] == h else ga_arr[j] for j in window
            ], dtype=float)
            ag_today = np.array([
                ga_arr[j] if home_arr[j] == h else gh_arr[j] for j in window
            ], dtype=float)

            home_wins = sum(
                1 for j in window
                if (home_arr[j] == h and gh_arr[j] > ga_arr[j]) or
                   (home_arr[j] == a and ga_arr[j] > gh_arr[j])
            )
            draws = sum(1 for j in window if gh_arr[j] == ga_arr[j])

            h2h_home_wr[i] = home_wins / w
            h2h_draw_r[i]  = draws / w
            h2h_away_wr[i] = (w - home_wins - draws) / w
            h2h_avg_g[i]   = float(total_g.mean())
            h2h_var_g[i]   = float(total_g.var()) if w > 1 else 0.0
            h2h_h_goals[i] = float(hg_today.mean())
            h2h_a_goals[i] = float(ag_today.mean())

            # Dominancia independiente de venue: ¿el equipo que juega hoy en casa
            # gana independientemente de si es home o away en el H2H histórico?
            # Alta dominancia (>0.6) = patrón táctico/psicológico real, no solo home adv.
            h2h_dominance[i] = float(np.nanmean(hg_today > ag_today))
            h2h_margin[i]    = float(np.nanmean(hg_today - ag_today))

            # Recency delta: momentum H2H reciente (últimos 2 vs anteriores)
            if w >= 3:
                rec_wins = sum(
                    1 for j in window[-2:]
                    if (home_arr[j] == h and gh_arr[j] > ga_arr[j]) or
                       (home_arr[j] == a and ga_arr[j] > gh_arr[j])
                )
                old_wins = sum(
                    1 for j in window[:-2]
                    if (home_arr[j] == h and gh_arr[j] > ga_arr[j]) or
                       (home_arr[j] == a and ga_arr[j] > gh_arr[j])
                )
                h2h_recency[i] = rec_wins / 2.0 - old_wins / float(w - 2)

        # Registrar DESPUÉS de calcular — anti-leakage
        pair_idx[key].append(i)

    df["f_h2h_home_win_rate"] = h2h_home_wr
    df["f_h2h_draw_rate"]     = h2h_draw_r
    df["f_h2h_away_win_rate"] = h2h_away_wr
    df["f_h2h_avg_goals"]     = h2h_avg_g
    df["f_h2h_goals_var"]     = h2h_var_g
    df["f_h2h_home_goals"]    = h2h_h_goals
    df["f_h2h_away_goals"]    = h2h_a_goals
    df["f_h2h_n_meetings"]    = h2h_n_meet
    df["f_h2h_recency_delta"] = h2h_recency
    # Prior neutral (0.5 = sin ventaja H2H) cuando no hay datos históricos
    df["f_h2h_dominance"]     = pd.Series(h2h_dominance).fillna(0.5).values
    df["f_h2h_margin"]        = pd.Series(h2h_margin).fillna(0.0).values
    df["f_is_derby"]          = is_derby

    # v0.5.32: aliases explícitos para DrawModel
    df["f_h2h_draw_rate_r5"]  = df["f_h2h_draw_rate"]   # alias ventana H2H_LOOKBACK=6
    df["f_h2h_goals_avg"]     = df["f_h2h_avg_goals"]   # alias legible

    _n_derbis = is_derby.sum()
    _nan_pct  = np.isnan(h2h_home_wr).mean()
    logger.info(
        "H2H features (O(n×k)): %d partidos | %d derbis | %.1f%% sin historial H2H",
        n, _n_derbis, _nan_pct * 100,
    )
    return df


def add_lineup_features(df: pd.DataFrame) -> pd.DataFrame:
    """Features de alineación desde columnas lu_* generadas por lineup_processor."""
    df = df.copy()
    if "lu_strength_home" in df.columns:
        df["f_lineup_strength_home"]  = df["lu_strength_home"]
        df["f_lineup_strength_away"]  = df["lu_strength_away"]
        df["f_lineup_strength_delta"] = (df["lu_strength_home"] - df["lu_strength_away"]).round(4)
    else:
        for c in ["f_lineup_strength_home", "f_lineup_strength_away", "f_lineup_strength_delta"]:
            df[c] = float("nan")

    if "lu_key_absences_home" in df.columns:
        df["f_key_absences_home"] = df["lu_key_absences_home"].fillna(0)
        df["f_key_absences_away"] = df["lu_key_absences_away"].fillna(0)
        df["f_absence_impact"]    = df["f_key_absences_home"].sub(df["f_key_absences_away"]).clip(-3, 3)
    else:
        for c in ["f_key_absences_home", "f_key_absences_away", "f_absence_impact"]:
            df[c] = float("nan")
    return df


def add_context_features(df: pd.DataFrame) -> pd.DataFrame:
    """Contexto básico de temporada, competición y features de empate."""
    df = df.copy()
    if "season" in df.columns:
        # FIX: usar expanding min/max para evitar leakage temporal.
        # La versión anterior usaba s.max() de toda la temporada (incluyendo
        # partidos futuros), causando leakage leve.
        # Los datos ya están ordenados por fecha (build_features.py:193),
        # así que expanding() solo ve el historial hasta la fecha actual.
        df["f_season_progress"] = df.groupby("season")["date"].transform(
            lambda s: (s - s.cummin()) / (
                s.cummax() - s.cummin() + pd.Timedelta(days=1)
            )
        )
    else:
        df["f_season_progress"] = 0.5
    comp_map = {
        "laliga": 1, "laliga2": 2, "euro": 3, "mundial": 4,
        "bundesliga": 5, "seriea": 6, "ligue1": 7, "premier": 8,
        "bundesliga2": 9, "championship": 10,
    }
    df["f_competition"] = (
        df["competition"].map(comp_map).fillna(0).astype(int)
        if "competition" in df.columns else 0
    )
    # f_league_id: indicador de liga para entrenamiento multi-liga.
    league_id_map = {
        "laliga":      0,
        "laliga2":     1,
        "segunda":     1,
        "hypermotion": 1,
        "bundesliga":  2,
        "bundesliga2": 6,  # nueva liga — ID propio
        "seriea":      3,
        "ligue1":      4,
        "premier":     5,
        "championship":7,  # nueva liga — ID propio
    }
    df["f_league_id"] = (
        df["competition"].str.lower().map(league_id_map).fillna(0).astype(int)
        if "competition" in df.columns else 0
    )
    # f_is_derby se establece en add_h2h_features (desde _KNOWN_DERBIS)

    # ── Features de empate rolling (críticas para LaLiga2) ────────────────
    # La frecuencia de empate varía por equipo y temporada. En L2 (~27% empates)
    # el draw_rate del equipo en forma reciente es muy predictivo.
    # Se calcula para home y away por separado (rol-específico).
    if "FTR" in df.columns and df["FTR"].notna().any():
        _df_sorted = df.sort_values(["home_team", "date"]).copy()
        _is_draw   = (_df_sorted["FTR"] == "D").astype(float)

        # Draw rate rolling home (últimas 10 jornadas como local)
        df["f_draw_rate_home_r10"] = (
            df.sort_values(["home_team", "date"])
              .groupby("home_team")["FTR"]
              .transform(lambda s: (s.shift(1) == "D").rolling(10, min_periods=3).mean())
              .reindex(df.index)
        )
        # Draw rate rolling away (últimas 10 jornadas como visitante)
        df["f_draw_rate_away_r10"] = (
            df.sort_values(["away_team", "date"])
              .groupby("away_team")["FTR"]
              .transform(lambda s: (s.shift(1) == "D").rolling(10, min_periods=3).mean())
              .reindex(df.index)
        )
        # Combined: media de ambas tendencias al empate
        df["f_draw_rate_combined"] = (
            df["f_draw_rate_home_r10"].fillna(0.25) +
            df["f_draw_rate_away_r10"].fillna(0.25)
        ) / 2.0

        # Goals volatility: std de goles total en últimas 8 jornadas
        # Partidos muy igualados (baja volatilidad) → más empates
        _goals_total = df.get("goals_home", pd.Series(dtype=float)).fillna(0) +                        df.get("goals_away", pd.Series(dtype=float)).fillna(0)
        df["f_goals_volatility_h8"] = (
            df.assign(_gt=_goals_total)
              .sort_values(["home_team", "date"])
              .groupby("home_team")["_gt"]
              .transform(lambda s: s.shift(1).rolling(8, min_periods=4).std())
              .reindex(df.index)
        )
    else:
        for col in ["f_draw_rate_home_r10", "f_draw_rate_away_r10",
                    "f_draw_rate_combined", "f_goals_volatility_h8"]:
            df[col] = float("nan")

    # ── f_rest_diff_home: diferencia de días de descanso (usado por DrawModel) ─
    # f_rest_days_home/away se calculan en add_fatigue_features — aquí
    # computamos la diferencia que el DrawModel necesita como feature propia.
    if "f_rest_days_home" in df.columns and "f_rest_days_away" in df.columns:
        df["f_rest_diff_home"] = (
            df["f_rest_days_home"].fillna(7.0) - df["f_rest_days_away"].fillna(7.0)
        ).clip(-14, 14)
    else:
        df["f_rest_diff_home"] = 0.0

    # ── f_form_gd_home/away_r5: diferencia de goles rolling 5 (usada por DrawModel) ─
    # f_goal_diff_last5_* ya existe en momentum, pero DrawModel necesita la
    # versión rol-específica (solo partidos como local / solo como visitante).
    # Si momentum ya la calculó, la exponemos con el nombre esperado.
    if "f_goal_diff_last5_home" in df.columns:
        df["f_form_gd_home_r5"] = df["f_goal_diff_last5_home"]
        df["f_form_gd_away_r5"] = df["f_goal_diff_last5_away"]
    elif "f_goals_scored_home_r5" in df.columns and "f_goals_conceded_home_r5" in df.columns:
        df["f_form_gd_home_r5"] = (
            df["f_goals_scored_home_r5"] - df["f_goals_conceded_home_r5"]
        ).clip(-5, 5)
        df["f_form_gd_away_r5"] = (
            df["f_goals_scored_away_r5"] - df["f_goals_conceded_away_r5"]
        ).clip(-5, 5)
    else:
        df["f_form_gd_home_r5"] = np.nan
        df["f_form_gd_away_r5"] = np.nan

    return df


def _group_rolling_flat(
    df_sorted: "pd.DataFrame",
    group_cols: list[Any],
    val_col: str,
    window: int,
    min_periods: int,
    agg: str = "mean",
) -> np.ndarray:
    """
    shift(1) + rolling(window).agg() con reset por grupo — completamente vectorizado.

    ~150x más rápido que groupby.transform(lambda s: s.shift(1).rolling(w).mean()).

    Algoritmo:
      1. Detecta fronteras de grupo con comparación vectorizada.
      2. Construye array expandido insertando (window-1) NaNs en cada frontera
         para que la ventana rolling no vea datos de otro grupo.
      3. Aplica rolling plano sobre el array expandido (NumPy/pandas C).
      4. Extrae solo las posiciones originales del resultado.

    Precondición: df_sorted está ordenado por (group_cols..., date).
    Anti-leakage: shift(1) garantiza que el partido actual no se incluye.
    """
    vals = df_sorted[val_col].values.astype(float)
    N = len(vals)
    W = window - 1  # separador entre grupos

    # 1. Fronteras de grupo (vectorizado)
    boundary = np.zeros(N, dtype=bool)
    boundary[0] = True
    for col in group_cols:
        v = df_sorted[col].values
        boundary[1:] |= (v[1:] != v[:-1])

    # 2. shift(1) con NaN en fronteras
    shifted = np.empty(N, dtype=float)
    shifted[0] = np.nan
    shifted[1:] = vals[:-1]
    shifted[boundary] = np.nan

    # 3. Índices en el array expandido (cada frontera inserta W NaNs antes)
    offsets = np.zeros(N, dtype=np.int64)
    offsets[boundary] = W
    exp_idx = np.arange(N, dtype=np.int64) + np.cumsum(offsets)

    # 4. Construir array expandido y aplicar rolling plano
    expanded = np.full(exp_idx[-1] + 1, np.nan)
    expanded[exp_idx] = shifted
    s = pd.Series(expanded)
    if agg == "mean":
        rolled = s.rolling(window, min_periods=min_periods).mean().values
    else:
        rolled = s.rolling(window, min_periods=min_periods).sum().values

    rolled_arr: np.ndarray = np.asarray(rolled)
    return rolled_arr[exp_idx]


def add_regression_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Features de regresión a la media y contexto de temporada.

    f_xg_overperf_home / _away: goles - xG en los últimos 5 partidos.
        Equipos con sobrerendimiento (>0) tienden a regresar → señal de venta.
        Equipos con subrendimiento (<0) tienden a mejorar → señal de compra.
        Pinnacle no siempre ajusta completamente por este efecto.

    f_promoted_home / _away: ¿es el equipo promovido (primera o segunda temporada
        en esta liga)? Equipos recién promovidos se malprecian sistemáticamente:
        sobreestimados en la primera temporada (entusiasmo), subestimados en la
        segunda (ya demostraron que sobreviven). Aplica especialmente a LaLiga2 y
        Championship.

    f_season_endgame: últimas 8 jornadas de temporada. Motivación asimétrica
        (equipos sin nada en juego vs. equipos en batalla de descenso/ascenso)
        es uno de los segmentos donde el mercado es menos eficiente.
    """
    df = df.copy()

    # ── xG overperformance ─────────────────────────────────────────────────────
    xg_feat_h = next((c for c in ["f_xg_scored_home_r5", "f_rolling_xg_home_r5", "f_oa_rolling_xgf_home",
                                   "f_goals_scored_home_r5"] if c in df.columns), None)
    g_feat_h  = next((c for c in ["f_goals_scored_home_r5", "f_rolling_goals_home_r5"]
                      if c in df.columns), None)
    xg_feat_a = next((c for c in ["f_xg_scored_away_r5", "f_rolling_xg_away_r5", "f_oa_rolling_xgf_away",
                                   "f_goals_scored_away_r5"] if c in df.columns), None)
    g_feat_a  = next((c for c in ["f_goals_scored_away_r5", "f_rolling_goals_away_r5"]
                      if c in df.columns), None)

    # Normalizar por nivel absoluto → overperf relativo, comparable entre equipos
    if g_feat_h and xg_feat_h and g_feat_h != xg_feat_h:
        _raw_h = df[g_feat_h] - df[xg_feat_h]
        _denom_h = ((df[g_feat_h] + df[xg_feat_h]) / 2.0).clip(lower=0.1)
        df["f_xg_overperf_home"] = (_raw_h / _denom_h).clip(-3.0, 3.0)
    else:
        df["f_xg_overperf_home"] = 0.0

    if g_feat_a and xg_feat_a and g_feat_a != xg_feat_a:
        _raw_a = df[g_feat_a] - df[xg_feat_a]
        _denom_a = ((df[g_feat_a] + df[xg_feat_a]) / 2.0).clip(lower=0.1)
        df["f_xg_overperf_away"] = (_raw_a / _denom_a).clip(-3.0, 3.0)
    else:
        df["f_xg_overperf_away"] = 0.0

    # ── Promoted flag ──────────────────────────────────────────────────────────
    # Proxy: ¿el equipo aparece por primera o segunda vez en esta competición?
    # Usamos historial de apariciones únicas en (team, competition) por temporada.
    if "season" in df.columns and "competition" in df.columns:
        # Mapeo season → orden numérico (lexicográfico, '1112' < '2526')
        seasons_ordered = sorted(df["season"].dropna().unique())
        season_rank_map = {s: i for i, s in enumerate(seasons_ordered)}
        _sr = df["season"].map(season_rank_map).fillna(0).astype(int)
        _comp_lower = df["competition"].str.lower()

        for side, team_col in [("home", "home_team"), ("away", "away_team")]:
            # Clave de grupo equipo+competición (vectorizado, sin loop Python)
            _gk = df[team_col].astype(str) + "§" + _comp_lower.astype(str)
            # Primera temporada vista por cada (equipo, liga)
            _tmp = _sr.copy()
            _tmp.index = _gk
            first_sr = _sr.groupby(_gk.values).transform("min")
            delta    = (_sr - first_sr).clip(lower=0)
            df[f"f_promoted_{side}"] = np.where(
                delta == 0, 1.0, np.where(delta == 1, 0.5, 0.0)
            )
    else:
        df["f_promoted_home"] = 0.0
        df["f_promoted_away"] = 0.0

    # ── Season endgame ─────────────────────────────────────────────────────────
    # Último 20% de la temporada: motivación asimétrica, mercado menos eficiente
    sp = df.get("f_season_progress", pd.Series(0.5, index=df.index))
    df["f_season_endgame"] = (sp >= 0.80).astype(float)
    df["f_season_opener"]  = (sp <= 0.15).astype(float)  # primeras jornadas: alta incertidumbre

    # ── PPG y GD en rol específico r10 (v0.5.22) ──────────────────────────────
    # f_ppg_role_{side}_r10: puntos por partido en los últimos 10 partidos en ese ROL.
    # Captura fortaleza local/visitante específica que el modelo Poisson necesita
    # pero ELO global no diferencia bien. corr esperada ~0.35 con resultado.
    for side, team_col, scored, conceded in [
        ("home", "home_team", "goals_home", "goals_away"),
        ("away", "away_team", "goals_away", "goals_home"),
    ]:
        df_s = df[[team_col, "date", scored, conceded]].copy()
        df_s["_orig_idx"] = df.index
        df_s["_pts"] = np.where(df_s[scored] > df_s[conceded], 3.0,
                                np.where(df_s[scored] == df_s[conceded], 1.0, 0.0))
        df_s["_gd"]  = df_s[scored] - df_s[conceded]
        df_s = df_s.sort_values([team_col, "date"]).reset_index(drop=True)
        grp  = df_s.groupby(team_col, sort=False)
        df_s["_ppg_r10"] = grp["_pts"].transform(
            lambda s: s.shift(1).rolling(10, min_periods=4).mean()
        )
        df_s["_gd_r10"]  = grp["_gd"].transform(
            lambda s: s.shift(1).rolling(10, min_periods=4).mean()
        )
        orig = df_s["_orig_idx"].values
        df.loc[orig, f"f_ppg_role_{side}_r10"] = df_s["_ppg_r10"].values
        df.loc[orig, f"f_gd_role_{side}_r10"]  = df_s["_gd_r10"].clip(-3.0, 3.0).values

    if "f_ppg_role_home_r10" in df.columns and "f_ppg_role_away_r10" in df.columns:
        df["f_ppg_role_diff_r10"] = (
            df["f_ppg_role_home_r10"].fillna(1.5) - df["f_ppg_role_away_r10"].fillna(1.5)
        ).clip(-3.0, 3.0)

    # ── Features de prior por equipo (v0.5.22) ────────────────────────────────
    # Inyecta los multiplicadores de TEAM_PRIOR_CONFIG como features directas.
    # LightGBM puede usar esta señal estructural (conocimiento previo del equipo)
    # junto con las rolling features para mejorar la calibración en equipos outlier.
    # f_prior_lh_mult: multiplicador λ_home del equipo local (PSG=1.85, Darmstadt=0.82)
    # f_prior_la_mult: multiplicador λ_away del equipo visitante
    # f_prior_strength_diff: diferencia de multiplicadores (señal de asimetría)
    # f_prior_promoted_home/away: flag promovido (distintas distribuciones de goles)
    if "home_team" in df.columns and "away_team" in df.columns:
        try:
            from inversion.models.audit_and_redesign import TEAM_PRIOR_CONFIG
            _lm_h = float(df["goals_home"].mean()) if "goals_home" in df.columns else 1.40
            _lm_a = float(df["goals_away"].mean()) if "goals_away" in df.columns else 1.10

            def _get_mult(team: str, key: str, default: float) -> float:
                cfg = TEAM_PRIOR_CONFIG.get(str(team).lower().strip(), {})
                return float(cfg.get(key, default))

            df["f_prior_lh_mult"] = df["home_team"].apply(
                lambda t: _get_mult(t, "lh_mult", 1.0)).astype("float32")
            df["f_prior_la_mult"] = df["away_team"].apply(
                lambda t: _get_mult(t, "la_mult", 1.0)).astype("float32")
            df["f_prior_strength_diff"] = (
                df["f_prior_lh_mult"] - df["f_prior_la_mult"]
            ).clip(-1.5, 1.5).astype("float32")
            df["f_prior_promoted_home"] = df["home_team"].apply(
                lambda t: float(TEAM_PRIOR_CONFIG.get(str(t).lower().strip(), {}).get("promoted", False))
            ).astype("float32")
            df["f_prior_promoted_away"] = df["away_team"].apply(
                lambda t: float(TEAM_PRIOR_CONFIG.get(str(t).lower().strip(), {}).get("promoted", False))
            ).astype("float32")
        except Exception as _ep:
            for _fc in ["f_prior_lh_mult", "f_prior_la_mult", "f_prior_strength_diff",
                        "f_prior_promoted_home", "f_prior_promoted_away"]:
                df[_fc] = 0.0

    return df
