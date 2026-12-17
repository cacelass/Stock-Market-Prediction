# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Factores contextuales y motivacionales con señal predictiva real.

CLASIFICACIÓN HONESTA DE CADA FACTOR:
═══════════════════════════════════════

✅ SEÑAL REAL Y CUANTIFICABLE (implementamos):
  - Presión por descenso/ascenso: +0.3 goles de varianza extra, tasa de
    tarjetas +15%, patrón estadísticamente demostrable en últimas 5 jornadas
  - Horario del partido: lunes 21h y martes/miércoles tienen menor rendimiento
    ofensivo (~-0.12 goles vs sábado 16h), efecto pequeño pero consistente
  - Fatiga por prórrogas recientes: 30 minutos extra equivalen a ~2 días menos
    de descanso en términos de rendimiento físico
  - Jugador convocado en selección: viaje + vuelta = días efectivos de recuperación
    reducidos, especialmente en ventanas FIFA largas (10-12 días fuera)
  - Partido de alta importancia (motivación alta): clasificación para Champions,
    evitar descenso en última jornada → mayor intensidad → más tarjetas,
    posiblemente menos goles por repliegue táctico
  - Copa con rotaciones vs Liga: ya manejado en competition_form.py
    (equipos mediocres juegan con titulares, grandes rotan → xG engañoso)
  - Amistosos: excluidos completamente del pipeline

⚠️ SEÑAL DÉBIL O BIDIRECCIONAL (no implementamos como feature predictiva):
  - "Miedo escénico" en partidos grandes: bidireccional, sin dirección clara
  - Revancha/rivalidad: capturado parcialmente por H2H features
  - Motivación psicológica general: no separable de la calidad del equipo

❌ NO MODELABLE CON DATOS DISPONIBLES:
  - Estado mental de vestuario
  - Instrucciones tácticas del entrenador
  - Conflictos internos

FUENTES:
  - Jornada y clasificación: football-data.co.uk o API-Football
  - Horario: columna 'Time' de football-data.co.uk (cuando disponible)
  - Convocatorias de selección: ventanas FIFA oficiales (tabla estática)
  - Prórrogas recientes: columna FTHG/FTAG + tiempo extra de API-Football
"""

from __future__ import annotations

import logging
from typing import Optional, Any, cast
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Ventanas FIFA 2024/25 y 2025/26 (fechas oficiales) ────────────────────────
# Partidos dentro de estos rangos → jugadores pueden estar convocados
FIFA_WINDOWS: list[tuple[str, str]] = [
    ("2024-09-02", "2024-09-10"),
    ("2024-10-07", "2024-10-15"),
    ("2024-11-11", "2024-11-19"),
    ("2025-03-17", "2025-03-25"),
    ("2025-06-02", "2025-06-10"),
    ("2025-09-01", "2025-09-09"),
    ("2025-10-06", "2025-10-14"),
    ("2025-11-10", "2025-11-18"),
    ("2026-03-23", "2026-03-31"),
]

# Puntos necesarios para zona de relevancia al final de temporada (LaLiga)
RELEGATION_ZONE_MATCHES_LEFT:  int = 8   # últimas 8 jornadas
TITLE_ZONE_POINTS_GAP:         int = 6   # a ≤6 puntos del líder

    # ── Segunda división — estructura motivacional única ──────────────────────────
    # LaLiga2: 22 equipos, 42 jornadas.
    #   Ascenso directo: pos 1-2 | Playoff: pos 3-6 | Descenso: pos 20-22
    #   Tierra de nadie: pos 7-19
    #
    # Bundesliga 2: 18 equipos, 34 jornadas.
    #   Ascenso directo: pos 1-2 | Promo playoff: pos 3 | Descenso: pos 16-18
    #   Playoff descenso: pos 16 | Tierra de nadie: pos 4-15
    #
    # Estas ligas tienen un impacto motivacional muy superior a las primeras porque:
    #   a) El ascenso es económicamente transformador → intensidad extra
    #   b) Los equipos en "tierra de nadie" reducen intensidad antes
    #   c) El descenso a categorías inferiores es devastador
    # Liga estructures: loaded from edge_config.json["_league_structure"] if available.
def _load_league_structure() -> dict[str, Any]:
    try:
        import json as _jls
        # FIX 2026-07-14: parents[3] apuntaba fuera del repo → el config
        # nunca se encontraba y siempre se usaban los defaults.
        from inversion.utils.paths import REPORTS_DIR as _rd
        _ec = _rd / "edge_config.json"
        if _ec.exists():
            return cast(dict[str, Any], _jls.loads(_ec.read_text()).get("_league_structure", {}))
    except Exception:
        logger.debug('silenced: edgebet/features/contextual_factors.py:91')
        pass
    return {}

_LS = _load_league_structure()
L2_PROMOTION_DIRECT_SPOTS:   int = _LS.get("l2_promotion_direct",  2)
L2_PLAYOFF_SPOTS:             int = _LS.get("l2_playoff_spots",     6)
L2_PLAYOFF_ONLY_SPOTS:        int = _LS.get("l2_playoff_only",      4)
L2_RELEGATION_SPOTS:          int = _LS.get("l2_relegation",        3)
L2_N_TEAMS:                   int = _LS.get("l2_n_teams",           22)
L2_PLAYOFF_RACE_JORNADA:      int = _LS.get("l2_playoff_race_j",    21)
L2_PROMOTION_POINTS_GAP:      int = _LS.get("l2_promotion_gap",     8)
L2_PLAYOFF_POINTS_GAP:        int = _LS.get("l2_playoff_gap",       6)

# Bundesliga 2 structure (18 equipos, 34 jornadas)
BL2_N_TEAMS:          int = _LS.get("bl2_n_teams",          18)
BL2_PROMO_SPOTS:      int = _LS.get("bl2_promotion",         2)
BL2_RELEG_SPOTS:      int = _LS.get("bl2_relegation",        3)  # 2 directos + 1 playoff
BL2_PROMO_PTS_GAP:    int = _LS.get("bl2_promotion_gap",    10)
BL2_RELEG_PTS_GAP:    int = _LS.get("bl2_relegation_gap",    8)

# Estructura de cada liga de 2ª división
L2_STRUCTURES: dict[str, dict[str, Any]] = {
    "laliga2": {
        "n_teams": L2_N_TEAMS, "n_jornadas": 42,
        "promo_direct": L2_PROMOTION_DIRECT_SPOTS,
        "playoff_start": L2_PROMOTION_DIRECT_SPOTS + 1,
        "playoff_end": L2_PLAYOFF_SPOTS,
        "relegation_start": L2_N_TEAMS - L2_RELEGATION_SPOTS + 1,
        "relegation_playoff": 0,  # no hay
        "promo_early": 0.35, "playoff_early": 0.50, "midtable_early": 0.60,
    },
    "bundesliga2": {
        "n_teams": BL2_N_TEAMS, "n_jornadas": 34,
        "promo_direct": BL2_PROMO_SPOTS,
        "playoff_start": BL2_PROMO_SPOTS + 1,       # pos 3
        "playoff_end": BL2_PROMO_SPOTS + 1,          # solo pos 3
        "relegation_start": BL2_N_TEAMS - BL2_RELEG_SPOTS + 2,  # pos 16
        "relegation_playoff": BL2_N_TEAMS - BL2_RELEG_SPOTS + 1,  # pos 16
        "relegation_direct": BL2_N_TEAMS - BL2_RELEG_SPOTS + 2,   # pos 17+
        "promo_early": 0.30, "playoff_early": 0.45, "midtable_early": 0.55,
    },
}


def _add_draw_context(df: pd.DataFrame) -> pd.DataFrame:
    """Añade f_draw_calibration_zone y f_draw_bias_continuous (contexto de empate)."""
    # ── f_draw_calibration_zone (v0.5.13) ──────────────────────────────────────
    # El mercado Pinnacle subestima empates en zonas [1.8-2.8) ~3pp,
    # y los sobreestima en [1.0-1.4) ~3.3pp. Feature expone ese sesgo al modelo.
    # FIX v0.5.39: usar SOLO mkt_open para evitar train/serve mismatch.
    if "mkt_open_h" in df.columns:
        _odds_h = df["mkt_open_h"].values.astype(float)
        df["f_draw_calibration_zone"] = np.where(
            (_odds_h >= 1.8) & (_odds_h < 2.8), 1.0,
            np.where(_odds_h < 1.4, -1.0, 0.0)
        ).astype("float32")
    elif "f_prob_mkt_home" in df.columns:
        _p_h = df["f_prob_mkt_home"].values.astype(float)
        df["f_draw_calibration_zone"] = np.where(
            (_p_h > 0.36) & (_p_h <= 0.56), 1.0,
            np.where(_p_h > 0.71, -1.0, 0.0)
        ).astype("float32")

    # ── f_draw_bias_continuous (v0.5.22) ─────────────────────────────────────
    # Versión continua del sesgo de draw: función del exceso de probabilidad
    # de draw que el mercado asigna vs la tasa histórica real por zona de cuota.
    # Corrige Bundesliga [1.5-2.0) donde f_draw_calibration_zone es ±1 discreto.
    # f_draw_bias_continuous > 0 → mercado subestima draws aquí → modelo debe subir p_draw
    # f_draw_bias_continuous < 0 → mercado sobreestima draws → modelo debe bajar p_draw
    # FIX v0.5.39: usar SOLO mkt_open para evitar data leak en inferencia.
    if "mkt_open_d" in df.columns and "mkt_open_h" in df.columns:
        _pd_mkt  = (1.0 / df["mkt_open_d"].clip(lower=1.01)).astype(float)
        _oh      = df["mkt_open_h"].clip(lower=1.01).astype(float)
        # Calibración empírica de Pinnacle por zona (fuente: análisis 50k+ partidos)
        # Estos valores reflejan la tasa de draw real menos la probabilidad implícita
        _bias = np.zeros(len(df), dtype=np.float32)
        _bias[(_oh >= 1.0) & (_oh < 1.4)]  = -0.033   # sobreestima draws 3.3pp
        _bias[(_oh >= 1.4) & (_oh < 1.5)]  = -0.015   # sobreestima 1.5pp
        _bias[(_oh >= 1.5) & (_oh < 1.8)]  = +0.010   # subestima 1.0pp
        _bias[(_oh >= 1.8) & (_oh < 2.3)]  = +0.030   # subestima 3.0pp
        _bias[(_oh >= 2.3) & (_oh < 2.8)]  = +0.025   # subestima 2.5pp
        _bias[(_oh >= 2.8) & (_oh < 3.5)]  = +0.005   # casi neutro
        _bias[(_oh >= 3.5)]                 = -0.010   # sobreestima en underdogs locales
        df["f_draw_bias_continuous"] = _bias

    return df


def _add_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    """Jornada y etapa de temporada."""
    # ── Jornada y etapa de temporada ─────────────────────────────────────────
    if "matchday" in df.columns:
        df["f_matchday"] = df["matchday"].fillna(0).astype(int)
    elif "season" in df.columns:
        # Estimar jornada por posición dentro de la temporada
        df["f_matchday"] = df.groupby("season").cumcount() // 10 + 1
    else:
        df["f_matchday"] = 0

    df["f_season_stage"] = df.get("f_season_progress", pd.Series(0.5, index=df.index))

    return df


def _add_standings_features(df: pd.DataFrame, standings_df) -> pd.DataFrame:
    """Presión por clasificación (real o estimada del histórico)."""
    # ── Presión por clasificación ─────────────────────────────────────────────
    if standings_df is not None:
        df = _add_standings_pressure(df, standings_df)
    else:
        df = _estimate_pressure_from_history(df)

    return df


def _add_fifa_features(df: pd.DataFrame) -> pd.DataFrame:
    """Días desde la última ventana FIFA y flag de fatiga post-ventana."""
    # ── Post ventana FIFA ─────────────────────────────────────────────────────
    windows = [(pd.Timestamp(s), pd.Timestamp(e)) for s, e in FIFA_WINDOWS]

    def days_since_fifa(date: pd.Timestamp) -> float:
        """Días desde que acabó la última ventana FIFA antes de este partido."""
        relevant = [(s, e) for s, e in windows if e < date]
        if not relevant:
            return 365.0   # Sin ventana reciente → sin efecto
        last_end = max(e for _, e in relevant)
        return float((date - last_end).days)

    df["f_days_since_fifa_window"] = df["date"].map(days_since_fifa)
    # Feature binaria: partido dentro de los 10 días tras ventana FIFA
    df["f_post_fifa_fatigue"] = (df["f_days_since_fifa_window"] <= 10).astype(float)

    return df


def _add_weekday_features(df: pd.DataFrame) -> pd.DataFrame:
    """Día de la semana y flag de partido entre semana."""
    # ── Día de la semana del partido ──────────────────────────────────────────
    # Lunes = 0, Domingo = 6
    # Efecto documentado: lunes y martes tienen ~0.12 goles menos que sábado
    df["f_weekday_kickoff"] = df["date"].dt.dayofweek.astype(float)
    # Codificación de "partido de entre semana" (lunes-miércoles)
    df["f_midweek_match"] = df["f_weekday_kickoff"].isin([0, 1, 2]).astype(float)

    return df


def _add_division2_features(df: pd.DataFrame, standings_df) -> tuple[pd.DataFrame, str, bool]:
    """Presión de ascenso/playoff en segunda división; devuelve competición y flag."""
    # ── 2ª división: presión de ascenso y playoff (mayor impacto que descenso) ──
    # Inicializar en 0 para todas las ligas — solo se computan si es 2ª división
    for _feat in [
        "f_home_promotion_pressure", "f_away_promotion_pressure",
        "f_home_playoff_zone",       "f_away_playoff_zone",
        "f_home_midtable_stagnation","f_away_midtable_stagnation",
        "f_promotion_clash",         "f_relegation_vs_promotion",
    ]:
        df[_feat] = 0.0

    _competition = str(df["competition"].iloc[0]).lower() if "competition" in df.columns else ""
    _is_division2 = _competition in ("laliga2", "bundesliga2")
    if _is_division2 and standings_df is not None:
        df = _add_division2_promotion_features(df, standings_df, _competition)
    elif _is_division2:
        df = _estimate_division2_pressure_from_points(df, _competition)

    return df, _competition, _is_division2


def _add_european_zone_features(df: pd.DataFrame) -> pd.DataFrame:
    """Zonas Champions/Europa League estimadas con Elo relativo."""
    # ── Champions/Europa League zone (Premier, Serie A, Bundesliga, Ligue 1) ─
    # Equipos en zona CL o EL juegan con máxima intensidad en el tramo final.
    # Estimación via f_elo_rank relativo y f_season_progress.
    # Liga que tiene top-4 en CL: premier, seriea, bundesliga, ligue1, laliga.
    # Se detecta desde f_elo_rank_* (percentil de Elo relativo al campo).
    #
    # Implementación sin standings reales: usamos Elo relativo como proxy de posición.
    # Correlación Elo-posición ≈ 0.82 en ligas grandes — suficiente para esta señal.
    # f_season_progress > 0.55 = segunda mitad de temporada (jornada 21+ en Liga de 38).
    _has_elo = "f_elo_home" in df.columns and "f_elo_away" in df.columns
    for _feat in ["f_home_cl_zone", "f_away_cl_zone",
                  "f_home_el_zone", "f_away_el_zone",
                  "f_home_nothing_european"]:
        df[_feat] = 0.0

    if _has_elo and "f_season_progress" in df.columns:
        # Elo percentil relativo: dentro de cada partido, estimar posición relativa.
        # Aproximación: Elo > 1600 → probable top-4 (umbral empírico LaLiga, Premier, Serie A).
        # Umbral adaptativo: median Elo del dataset + σ/2 (captura top tercio).
        _elo_h = df["f_elo_home"].fillna(1500.0)
        _elo_a = df["f_elo_away"].fillna(1500.0)
        _med   = pd.concat([_elo_h, _elo_a]).median()
        _std   = pd.concat([_elo_h, _elo_a]).std()
        _thr_cl = _med + 0.60 * _std   # top ~27% → aproxima top 5-6 de 20
        _thr_el = _med + 0.20 * _std   # top ~42% → aproxima top 8 de 20

        _late  = df["f_season_progress"] > 0.55   # segunda mitad de temporada

        df["f_home_cl_zone"] = ((_elo_h >= _thr_cl) & _late).astype(float)
        df["f_away_cl_zone"] = ((_elo_a >= _thr_cl) & _late).astype(float)
        df["f_home_el_zone"] = ((_elo_h >= _thr_el) & (_elo_h < _thr_cl) & _late).astype(float)
        df["f_away_el_zone"] = ((_elo_a >= _thr_el) & (_elo_a < _thr_cl) & _late).astype(float)
        # Equipo sin nada en juego europeo (mitad de tabla en tramo final)
        df["f_home_nothing_european"] = ((_elo_h < _thr_el) & _late).astype(float)

    return df


def _add_high_stakes(df: pd.DataFrame) -> pd.DataFrame:
    """Flag de partido con algo en juego para al menos un equipo."""
    # ── Partido de alta importancia (ambos equipos se la juegan) ─────────────
    df["f_high_stakes_match"] = (
        (df["f_home_relegation_pressure"] + df["f_away_relegation_pressure"] +
         df.get("f_home_title_pressure", 0) + df.get("f_away_title_pressure", 0) +
         df["f_home_promotion_pressure"]  + df["f_away_promotion_pressure"] +
         df["f_home_playoff_zone"]        + df["f_away_playoff_zone"] +
         df["f_home_cl_zone"]             + df["f_away_cl_zone"]) > 0
    ).astype(float)

    return df


def _add_rest_features(df: pd.DataFrame) -> pd.DataFrame:
    """Días de descanso entre partidos y flags de carga alta."""
    # ── Días de descanso entre partidos ────────────────────────────────────
    # Fatiga por carga de partidos: <4 días = carga alta (martes-sábado).
    # Impacto empírico en LaLiga: win rate 55% con <4d vs 46% con 7+d.
    # Más relevante en Premier (Boxing Day), Bundesliga, UCL midweek.
    if "date" in df.columns and "home_team" in df.columns:
        _dates  = pd.to_datetime(df["date"])
        _home_t = df["home_team"].values
        _away_t = df["away_team"].values if "away_team" in df.columns else _home_t
        _rest_h = np.full(len(df), np.nan)
        _rest_a = np.full(len(df), np.nan)
        _prev_h: dict[str, Any] = {}
        _prev_a: dict[str, Any] = {}
        for _i, (_d, _h, _a) in enumerate(zip(_dates, _home_t, _away_t)):
            if _h in _prev_h:
                _rest_h[_i] = float((_d - _prev_h[_h]).days)
            if _a in _prev_a:
                _rest_a[_i] = float((_d - _prev_a[_a]).days)
            _prev_h[_h] = _d
            _prev_a[_a] = _d
        df["f_rest_days_home"]    = np.clip(_rest_h, 1, 30)
        df["f_rest_days_away"]    = np.clip(_rest_a, 1, 30)
        df["f_rest_advantage"]    = (
            df["f_rest_days_home"] - df["f_rest_days_away"]
        ).clip(-14, 14)
        df["f_home_short_rest"]   = (_rest_h < 4).astype(float)
        df["f_away_short_rest"]   = (_rest_a < 4).astype(float)
    else:
        for _col in ["f_rest_days_home", "f_rest_days_away", "f_rest_advantage",
                     "f_home_short_rest", "f_away_short_rest"]:
            df[_col] = np.nan

    return df


def _add_rest_asymmetry(df: pd.DataFrame) -> pd.DataFrame:
    """Diferencia de descanso local-visitante normalizada."""
    # ── f_rest_asymmetry (v0.5.22) ─────────────────────────────────────────
    # Diferencia de descanso normalizada — corrige LaLiga [2.0-2.5) donde
    # f_away_short_rest tiene corr=+0.072 con home_win.
    # Cuando visitante tiene menos descanso que local, se beneficia el local.
    if "f_rest_days_home" in df.columns and "f_rest_days_away" in df.columns:
        _rh = df["f_rest_days_home"].fillna(7.0).clip(0, 21)
        _ra = df["f_rest_days_away"].fillna(7.0).clip(0, 21)
        df["f_rest_asymmetry"] = ((_rh - _ra) / 14.0).clip(-1.0, 1.0).astype("float32")

    return df


def _add_team_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Outliers de equipo y flags de inicio de temporada."""
    # ── f_outlier_team_flag (v0.5.22) ──────────────────────────────────────
    # Flag para equipos con lh_mult > 1.60 (PSG, Bayern, Man City) — modelos
    # Poisson sin xG tienden a subestimar su dominancia en cuotas extremas.
    # Separar esta señal del resto del dataset ayuda en [1.0-1.5) y [3.5+).
    if "home_team" in df.columns:
        try:
            from inversion.models.audit_and_redesign import TEAM_PRIOR_CONFIG as _TPC
            _outlier_home = df["home_team"].str.lower().str.strip().map(
                lambda t: float(_TPC.get(t, {}).get("lh_mult", 1.0) > 1.60)
            ).fillna(0.0).astype("float32")
            _outlier_away = df["away_team"].str.lower().str.strip().map(
                lambda t: float(_TPC.get(t, {}).get("la_mult", 1.0) > 1.50)
            ).fillna(0.0).astype("float32") if "away_team" in df.columns else pd.Series(0.0, index=df.index)
            df["f_outlier_team_home"] = _outlier_home
            df["f_outlier_team_away"] = _outlier_away
            # Combinado: partido con outlier como favorito vs equipo normal
            df["f_outlier_match"]     = ((_outlier_home > 0) | (_outlier_away > 0)).astype("float32")
        except Exception:
            df["f_outlier_team_home"] = 0.0
            df["f_outlier_team_away"] = 0.0
            df["f_outlier_match"]     = 0.0

    # ── f_season_start_flag (v0.5.13) ────────────────────────────────────────
    # Agosto: mercado sobreestima al local en 6.9pp (sesgo de inicio de temporada).
    # El modelo puede corregir este sesgo sistemático.
    if "date" in df.columns:
        _months = pd.to_datetime(df["date"]).dt.month
        df["f_season_start_flag"] = (_months == 8).astype("float32")
        # Diciembre/enero: más empates históricamente (fatiga acumulada)
        df["f_winter_phase"] = (_months.isin([12, 1])).astype("float32")

    return df


def _add_european_game_features(df: pd.DataFrame) -> pd.DataFrame:
    """Proxy de partido europeo entre semana en los 7 días previos."""
    # ── f_european_game_this_week (#34, v0.5.32) ─────────────────────────────
    # Detecta si un equipo jugó un partido europeo en los 7 días previos.
    # Proxy: si el equipo tiene 2+ partidos en 7 días según el propio dataset
    # (el segundo puede ser el partido de liga después de uno entre semana).
    # Solo aplica a ligas con equipos europeos: premier, laliga, seriea,
    # bundesliga, ligue1 (championship y laliga2 no tienen UCL/UEL).
    _EURO_LEAGUES = {"premier", "laliga", "seriea", "bundesliga", "ligue1"}  # NOT bundesliga2
    _comp_lc = str(df["competition"].iloc[0]).lower() if "competition" in df.columns else ""
    if _comp_lc in _EURO_LEAGUES and "date" in df.columns:
        _dates_np = pd.to_datetime(df["date"]).values
        _home_arr2 = df["home_team"].values
        _away_arr2 = df["away_team"].values
        _n2 = len(df)
        _last_game: dict[str, np.datetime64] = {}
        _euro_h = np.zeros(_n2, dtype=np.float32)
        _euro_a = np.zeros(_n2, dtype=np.float32)
        for _i2 in range(_n2):
            _h2 = _home_arr2[_i2]
            _a2 = _away_arr2[_i2]
            _dt2 = _dates_np[_i2]
            _7d = np.timedelta64(7, "D")
            # Si el último partido fue ≤7 días antes y era entre semana → proxy europeo
            if _h2 in _last_game:
                _gap_h = int((_dt2 - _last_game[_h2]) / np.timedelta64(1, "D"))
                if 2 <= _gap_h <= 5:  # turnaround de 2-5 días = entresemana
                    _euro_h[_i2] = 1.0
            if _a2 in _last_game:
                _gap_a = int((_dt2 - _last_game[_a2]) / np.timedelta64(1, "D"))
                if 2 <= _gap_a <= 5:
                    _euro_a[_i2] = 1.0
            _last_game[_h2] = _dt2
            _last_game[_a2] = _dt2
        df["f_european_game_home"] = _euro_h
        df["f_european_game_away"] = _euro_a
        # Asimetría: local con fatiga europea enfrenta visitante descansado → ventaja visitante
        df["f_european_fatigue_delta"] = (_euro_a - _euro_h).astype("float32")
    else:
        df["f_european_game_home"] = 0.0
        df["f_european_game_away"] = 0.0
        df["f_european_fatigue_delta"] = 0.0

    return df


def _add_season_stakes(df: pd.DataFrame) -> pd.DataFrame:
    """Granularidad de stakes: descenso, título o partido intrascendente."""
    # ── f_season_stakes (#31, v0.5.32) ─────────────────────────────────────────
    # Tipo de partido por momento de temporada y clasificación:
    # high_relegation=1, high_title=1, low_stakes=1 (mutuamente excluyentes).
    # Complementa f_high_stakes_match con granularidad para calibración de empate.
    if "f_home_relegation_pressure" in df.columns and "f_home_title_pressure" in df.columns:
        _rel  = (df["f_home_relegation_pressure"] + df["f_away_relegation_pressure"]).clip(0, 1)
        _tit  = (df["f_home_title_pressure"]      + df["f_away_title_pressure"]).clip(0, 1)
        _both = df.get("f_home_nothing_at_stake", pd.Series(0, index=df.index))
        df["f_season_high_relegation"] = _rel.astype("float32")
        df["f_season_high_title"]      = _tit.astype("float32")
        df["f_season_low_stakes"]      = _both.fillna(0).astype("float32")
    else:
        df["f_season_high_relegation"] = 0.0
        df["f_season_high_title"]      = 0.0
        df["f_season_low_stakes"]      = 0.0

    return df


def add_contextual_features(
    df: pd.DataFrame,
    standings_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Añade features contextuales y motivacionales al DataFrame.

    Args:
        df:            DataFrame principal de partidos
        standings_df:  clasificación por jornada (opcional — de API-Football).
                       Si no se proporciona, se estima de los datos históricos.

    Features generadas:
      f_matchday                    : jornada del partido [1-38/42]
      f_season_stage                : early/mid/late season [0.0-1.0]
      f_home_relegation_pressure    : 1 si el local está en zona de descenso
      f_away_relegation_pressure    : ídem visitante
      f_home_title_pressure         : 1 si el local está en carrera por el título
      f_home_nothing_at_stake       : 1 si el partido es intrascendente para ambos
      f_high_stakes_match           : 1 si al menos un equipo tiene algo importante
      f_post_fifa_window_home/away  : días desde que acabó la última ventana FIFA
                                      (mayor = más recuperado de viaje)
      f_recent_extra_time_home/away : 1 si el equipo jugó prórroga en los últimos
                                      7 días (fatiga adicional significativa)
      f_weekday_kickoff             : codificación del día de la semana
                                      (lunes=0, sábado=5 — peor rendimiento en lunes)

      ── LaLiga2 exclusive (cuando competition == 'laliga2') ─────────────
      f_home_promotion_pressure     : carrera por ascenso directo (pos 1-2, gap≤8pts)
      f_away_promotion_pressure     : ídem visitante
      f_home_playoff_zone           : en zona playoff (pos 3-6, gap≤6pts al 6º)
      f_away_playoff_zone           : ídem visitante
      f_home_midtable_stagnation    : "tierra de nadie" (pos 7-19, última mitad temporada)
      f_away_midtable_stagnation    : ídem visitante
      f_promotion_clash             : ambos equipos con objetivos de ascenso (directo o PO)
      f_relegation_vs_promotion     : local en descenso vs visitante en ascenso o viceversa
    """
    df = df.copy().sort_values("date").reset_index(drop=False).rename(columns={"index": "_orig_idx"})

    df = _add_calendar_features(df)
    df = _add_standings_features(df, standings_df)
    df = _add_fifa_features(df)
    df = _add_weekday_features(df)
    df = _add_recent_extratime_feature(df)
    df = _add_rest_features(df)
    df, _competition, _is_division2 = _add_division2_features(df, standings_df)
    df = _add_european_zone_features(df)
    df = _add_high_stakes(df)
    _l2_prom_pct  = df["f_home_promotion_pressure"].mean() * 100 if _is_division2 else 0.0
    _l2_plaof_pct = df["f_home_playoff_zone"].mean() * 100 if _is_division2 else 0.0
    logger.info(
        "Contextual features añadidas. "
        "Post-FIFA fatigue: %.0f%% partidos | High-stakes: %.0f%%%s",
        df["f_post_fifa_fatigue"].mean() * 100,
        df["f_high_stakes_match"].mean() * 100,
        f" | {_competition} promotion: {_l2_prom_pct:.0f}% | playoff: {_l2_plaof_pct:.0f}%" if _is_division2 else "",
    )
    df = _add_draw_context(df)

    df = _add_rest_asymmetry(df)
    df = _add_team_flags(df)
    df = _add_european_game_features(df)
    df = _add_season_stakes(df)
    # Restaurar índice original para que los tests puedan usar .loc con índices originales
    if "_orig_idx" in df.columns:
        df = df.set_index("_orig_idx").rename_axis(None)
    return df


def _add_standings_pressure(df: pd.DataFrame, standings_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula presión por clasificación usando standings_df de API-Football.

    standings_df debe tener: team, matchday, season, points, position, n_teams
    """
    df["f_home_relegation_pressure"] = 0.0
    df["f_away_relegation_pressure"] = 0.0
    df["f_home_title_pressure"]      = 0.0
    df["f_away_title_pressure"]      = 0.0
    df["f_home_nothing_at_stake"]    = 0.0

    # Merge por equipo, jornada y temporada
    for side in ["home", "away"]:
        team_col = f"{side}_team"
        merged = df.merge(
            standings_df.rename(columns={"team": team_col}),
            on=[team_col, "season"],
            how="left",
            suffixes=("", f"_{side}"),
        )
        # Zona de descenso: posición en últimas 3
        # n_teams determina el total de jornadas: LaLiga=38, LaLiga2=42
        # Si no hay standings_df, n_teams viene del merge; fallback=38
        n_total_matches = merged.get("n_teams", 20).apply(
            lambda n: (n - 1) * 2 if not pd.isna(n) else 38
        )
        relegation = (merged["position"] >= merged["n_teams"] - 2) & \
                     (merged["matchday"] >= n_total_matches - RELEGATION_ZONE_MATCHES_LEFT)
        df[f"f_{side}_relegation_pressure"] = relegation.astype(float).values

        # Carrera por el título: a ≤6 puntos del líder
        title = merged["points"] >= merged["leader_points"] - TITLE_ZONE_POINTS_GAP
        df[f"f_{side}_title_pressure"] = title.astype(float).values

    return df


def _estimate_pressure_from_history(df: pd.DataFrame) -> pd.DataFrame:
    """
    Estimación de presión sin standings_df.

    Aproximación mejorada v0.5.22: combina f_pts_ratio (puntos acumulados /
    posibles en la temporada) con f_form_pts_r5 (forma reciente) para
    una señal de presión más precisa que solo la forma rolling.

    Lógica:
    - Relegation: pts_ratio bajo (zona de descenso estimada) EN etapa final
    - Title:      pts_ratio alto (zona de título/CL estimada) EN etapa final
    - Nothing:    pts_ratio medio Y etapa final → sin presión
    """
    df["f_home_relegation_pressure"] = 0.0
    df["f_away_relegation_pressure"] = 0.0
    df["f_home_title_pressure"]      = 0.0
    df["f_away_title_pressure"]      = 0.0
    df["f_home_nothing_at_stake"]    = 0.0

    if "f_season_progress" not in df.columns:
        return df

    late_season  = df["f_season_progress"] > 0.80
    mid_late     = df["f_season_progress"] > 0.65  # desde 65% para title pressure

    # Señal primaria: pts_ratio (más estable que forma reciente)
    _has_pts_ratio = "f_pts_ratio_home" in df.columns and "f_pts_ratio_away" in df.columns
    # Señal secundaria: forma reciente r5
    _has_form = "f_form_pts_home_r5" in df.columns

    if _has_pts_ratio:
        # Zona de descenso: últimos ~4 equipos → pts_ratio < ~0.30 (bottom 20%)
        # Zona de título/CL: top ~4 → pts_ratio > ~0.70 (top 20%)
        # Estos percentiles son aproximaciones conservadoras para 20 equipos.
        bad_h  = df["f_pts_ratio_home"] < 0.32
        bad_a  = df["f_pts_ratio_away"] < 0.32
        good_h = df["f_pts_ratio_home"] > 0.68
        good_a = df["f_pts_ratio_away"] > 0.68
        mid_h  = (df["f_pts_ratio_home"] >= 0.35) & (df["f_pts_ratio_home"] <= 0.65)
        mid_a  = (df["f_pts_ratio_away"] >= 0.35) & (df["f_pts_ratio_away"] <= 0.65)

        # Refinar con forma reciente si disponible
        if _has_form:
            bad_h  = bad_h  | (df["f_form_pts_home_r5"].fillna(1.5) < 1.2)
            bad_a  = bad_a  | (df["f_form_pts_away_r5"].fillna(1.5) < 1.2)
            good_h = good_h | (df["f_form_pts_home_r5"].fillna(1.5) > 2.3)
            good_a = good_a | (df["f_form_pts_away_r5"].fillna(1.5) > 2.3)

        df["f_home_relegation_pressure"] = (late_season & bad_h).astype(float)
        df["f_away_relegation_pressure"] = (late_season & bad_a).astype(float)
        df["f_home_title_pressure"]      = (mid_late & good_h).astype(float)
        df["f_away_title_pressure"]      = (mid_late & good_a).astype(float)
        df["f_home_nothing_at_stake"]    = (late_season & mid_h & mid_a).astype(float)

    elif _has_form:
        # Fallback legacy: solo forma reciente
        bad_form_home = df["f_form_pts_home_r5"].fillna(1.5) < 1.0
        bad_form_away = df["f_form_pts_away_r5"].fillna(1.5) < 1.0
        df["f_home_relegation_pressure"] = (late_season & bad_form_home).astype(float)
        df["f_away_relegation_pressure"] = (late_season & bad_form_away).astype(float)
        good_form_home = df["f_form_pts_home_r5"].fillna(1.5) > 2.2
        good_form_away = df["f_form_pts_away_r5"].fillna(1.5) > 2.2
        df["f_home_title_pressure"] = (late_season & good_form_home).astype(float)
        df["f_away_title_pressure"] = (late_season & good_form_away).astype(float)
    elif "f_form_liga_pts_home" in df.columns:
        # Fallback legacy antiguo
        bad_form_home = df["f_form_liga_pts_home"] < 1.0
        bad_form_away = (df["f_form_liga_pts_away"] < 1.0
                         if "f_form_liga_pts_away" in df.columns
                         else pd.Series(False, index=df.index))
        df["f_home_relegation_pressure"] = (late_season & bad_form_home).astype(float)
        df["f_away_relegation_pressure"] = (late_season & bad_form_away).astype(float)
        good_form_home = df["f_form_liga_pts_home"] > 2.2
        good_form_away = (df["f_form_liga_pts_away"] > 2.2
                          if "f_form_liga_pts_away" in df.columns
                          else pd.Series(False, index=df.index))
        df["f_home_title_pressure"] = (late_season & good_form_home).astype(float)
        df["f_away_title_pressure"] = (late_season & good_form_away).astype(float)

    return df


def _add_recent_extratime_feature(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detecta si un equipo jugó prórroga (90+ min) en los últimos 7 días.

    Aproximación: si el partido más reciente duró >90 minutos
    (inferido de columnas de tiempo extra si están disponibles, o
    de datos de Copa/eliminatorias donde son frecuentes las prórrogas).

    Sin datos de tiempo extra: la feature queda en 0 (sin prórroga detectada).
    """
    df["f_recent_extratime_home"] = 0.0
    df["f_recent_extratime_away"] = 0.0

    # Si hay columna de tiempo extra (API-Football la proporciona)
    if "extra_time_played" not in df.columns:
        return df

    df = df.copy()
    team_last_et: dict[str, Optional[pd.Timestamp]] = {}

    et_h_list, et_a_list = [], []
    for _, row in df.iterrows():
        d = row["date"]
        h, a = row["home_team"], row["away_team"]

        # ¿Jugó prórroga alguno de los dos equipos en los últimos 7 días?
        cutoff = d - pd.Timedelta(days=7)
        last_et_h = team_last_et.get(h)
        last_et_a = team_last_et.get(a)
        et_h_list.append(1.0 if last_et_h and last_et_h >= cutoff else 0.0)
        et_a_list.append(1.0 if last_et_a and last_et_a >= cutoff else 0.0)

        # Actualizar si este partido tuvo prórroga
        if row.get("extra_time_played", 0):
            team_last_et[h] = d
            team_last_et[a] = d

    df["f_recent_extratime_home"] = et_h_list
    df["f_recent_extratime_away"] = et_a_list
    return df


# ══════════════════════════════════════════════════════════════════════════════
# 2ª división — Funciones de presión de ascenso/playoff
# ══════════════════════════════════════════════════════════════════════════════

def _add_division2_promotion_features(
    df: pd.DataFrame,
    standings_df: pd.DataFrame,
    competition: str,
) -> pd.DataFrame:
    """
    Calcula features de ascenso/playoff para ligas de 2ª división usando standings reales.

    standings_df debe tener: team, matchday, season, points, position, n_teams

    Soporta: laliga2, bundesliga2
    """
    s = L2_STRUCTURES.get(competition, L2_STRUCTURES["laliga2"])

    for side in ["home", "away"]:
        team_col = f"{side}_team"

        try:
            merged = df[["_orig_idx", team_col, "f_matchday", "season"]].merge(
                standings_df.rename(columns={"team": team_col})
                            .assign(matchday_prev=lambda x: x["matchday"] + 1),
                left_on=[team_col, "f_matchday", "season"],
                right_on=[team_col, "matchday_prev", "season"],
                how="left",
            )
            merged = merged.set_index("_orig_idx")
        except Exception:
            continue

        if "position" not in merged.columns or "points" not in merged.columns:
            continue

        pos = merged["position"]

        promo_direct = (
            (pos <= s["promo_direct"]) |
            (merged.get("gap_to_2nd", pd.Series(999, index=merged.index)) <= (
                L2_PROMOTION_POINTS_GAP if competition == "laliga2" else BL2_PROMO_PTS_GAP
            ))
        ) & (df["f_season_progress"] > s["promo_early"])

        playoff = (
            (pos >= s["playoff_start"]) & (pos <= s["playoff_end"])
        ) & (df["f_season_progress"] > s["playoff_early"])

        midtable = (
            (pos > s["playoff_end"]) & (pos < s["relegation_start"])
        ) & (df["f_season_progress"] > s["midtable_early"])

        df.loc[merged.index, f"f_{side}_promotion_pressure"] = promo_direct.reindex(df.index, fill_value=False).astype(float)
        df.loc[merged.index, f"f_{side}_playoff_zone"]       = playoff.reindex(df.index, fill_value=False).astype(float)
        df.loc[merged.index, f"f_{side}_midtable_stagnation"]= midtable.reindex(df.index, fill_value=False).astype(float)

    df["f_promotion_clash"] = (
        ((df["f_home_promotion_pressure"] + df["f_home_playoff_zone"]) > 0) &
        ((df["f_away_promotion_pressure"] + df["f_away_playoff_zone"]) > 0)
    ).astype(float)

    df["f_relegation_vs_promotion"] = (
        (
            (df["f_home_relegation_pressure"] > 0) &
            ((df["f_away_promotion_pressure"] + df["f_away_playoff_zone"]) > 0)
        ) | (
            (df["f_away_relegation_pressure"] > 0) &
            ((df["f_home_promotion_pressure"] + df["f_home_playoff_zone"]) > 0)
        )
    ).astype(float)

    return df


def _estimate_division2_pressure_from_points(
    df: pd.DataFrame,
    competition: str,
) -> pd.DataFrame:
    """
    Estimación de presión para 2ª división sin standings externos.
    """
    if "f_season_progress" not in df.columns:
        return df

    _need_cols = {"home_team", "away_team", "goals_home", "goals_away", "season"}
    if not _need_cols.issubset(df.columns):
        return df

    s = L2_STRUCTURES.get(competition, L2_STRUCTURES["laliga2"])

    _df_sorted = df.sort_values(["season", "date"]).reset_index(drop=True)
    _gh = _df_sorted["goals_home"].values
    _ga = _df_sorted["goals_away"].values

    _pts_h = np.where(_gh > _ga, 3, np.where(_gh == _ga, 1, 0)).astype(float)
    _pts_a = np.where(_ga > _gh, 3, np.where(_gh == _ga, 1, 0)).astype(float)

    _home_df = pd.DataFrame({
        "team":   _df_sorted["home_team"].values,
        "season": _df_sorted["season"].values,
        "date":   _df_sorted["date"].values,
        "pts":    _pts_h,
    })
    _away_df = pd.DataFrame({
        "team":   _df_sorted["away_team"].values,
        "season": _df_sorted["season"].values,
        "date":   _df_sorted["date"].values,
        "pts":    _pts_a,
    })
    pts_df = pd.concat([_home_df, _away_df], ignore_index=True).sort_values(["season", "team", "date"])

    if pts_df.empty:
        return df

    pts_df["cum_pts"] = pts_df.groupby(["season", "team"])["pts"].cumsum() - pts_df["pts"]

    pts_df["rank"] = pts_df.groupby(["season", "date"])["cum_pts"].rank(
        ascending=False, method="min"
    )

    for side in ["home", "away"]:
        team_col = f"{side}_team"
        merged = df[[team_col, "season", "date", "f_season_progress"]].merge(
            pts_df.rename(columns={"team": team_col}),
            on=[team_col, "season", "date"], how="left"
        )
        pos  = merged["rank"].fillna(s["n_teams"] / 2)
        prog = merged["f_season_progress"].fillna(0)

        df[f"f_{side}_promotion_pressure"] = (
            (pos <= s["promo_direct"]) & (prog > s["promo_early"])
        ).astype(float)
        df[f"f_{side}_playoff_zone"] = (
            (pos >= s["playoff_start"]) & (pos <= s["playoff_end"]) & (prog > s["playoff_early"])
        ).astype(float)
        df[f"f_{side}_midtable_stagnation"] = (
            (pos > s["playoff_end"]) & (pos < s["relegation_start"]) & (prog > s["midtable_early"])
        ).astype(float)

    df["f_promotion_clash"] = (
        ((df["f_home_promotion_pressure"] + df["f_home_playoff_zone"]) > 0) &
        ((df["f_away_promotion_pressure"] + df["f_away_playoff_zone"]) > 0)
    ).astype(float)

    df["f_relegation_vs_promotion"] = (
        (
            (df["f_home_relegation_pressure"] > 0) &
            ((df["f_away_promotion_pressure"] + df["f_away_playoff_zone"]) > 0)
        ) | (
            (df["f_away_relegation_pressure"] > 0) &
            ((df["f_home_promotion_pressure"] + df["f_home_playoff_zone"]) > 0)
        )
    ).astype(float)

    return df


def get_contextual_feature_columns(df: Optional[pd.DataFrame] = None) -> list[str]:
    cols = [
        "f_matchday",
        "f_season_stage",
        "f_home_relegation_pressure",
        "f_away_relegation_pressure",
        "f_home_title_pressure",
        "f_away_title_pressure",
        "f_home_nothing_at_stake",
        "f_high_stakes_match",
        "f_days_since_fifa_window",
        "f_post_fifa_fatigue",
        "f_weekday_kickoff",
        "f_midweek_match",
        "f_recent_extratime_home",
        "f_recent_extratime_away",
        # LaLiga2 promotion/playoff (0.0 en LaLiga — no penaliza)
        "f_home_promotion_pressure",
        "f_away_promotion_pressure",
        "f_home_playoff_zone",
        "f_away_playoff_zone",
        "f_home_midtable_stagnation",
        "f_away_midtable_stagnation",
        "f_promotion_clash",
        "f_relegation_vs_promotion",
        # v0.5.22: nuevas features para zonas malas
        "f_draw_bias_continuous",   # sesgo continuo de draw por zona de cuota
        "f_rest_asymmetry",         # descanso normalizado (LaLiga [2.0-2.5))
        "f_outlier_team_home",      # PSG/Bayern/ManCity como local
        "f_outlier_team_away",      # PSG/Bayern/ManCity como visitante
        "f_outlier_match",          # partido con outlier extremo
        # v0.5.32: fatiga europea y contexto de temporada (#34, #31)
        "f_european_game_home",        # proxy turnaround 2-5d (UCL/UEL)
        "f_european_game_away",
        "f_european_fatigue_delta",    # asimetría fatiga europea
        "f_season_high_relegation",    # partido con presión de descenso
        "f_season_high_title",         # partido con presión de título
        "f_season_low_stakes",         # partido intrascendente
    ]
    if df is not None:
        cols = [c for c in cols if c in df.columns]
    return cols
