# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Modelo de set pieces — xG de balón parado separado del juego abierto.

POR QUÉ IMPORTA:
════════════════
Los goles de set piece representan ~33-38% del total en LaLiga
(fuente: Opta análisis 2019-2024). Su distribución es fundamentalmente
diferente al juego abierto:

  Juego abierto: depende de calidad individual, presión, construcción
  Set piece:     depende de especialistas, altura media, rutinas ensayadas,
                 calidad del lanzador, posicionamiento del portero

Un equipo puede tener un xG de juego abierto mediocre pero ser letal
a balón parado (Atlético de Madrid 2021-23: ~0.28 xG/partido de SP).
Otro puede tener grandes stats en juego abierto pero ser nulo en SP.

Mezclar ambas en un único target `goals_home` introduce ruido porque
las variables predictivas son completamente distintas.

QUÉ MODELAMOS:
  1. xG de set piece separado por tipo:
     - Córner: depende de corners concedidos/a favor, altura media de la plantilla
     - Falta directa: depende del lanzador (Messi, Ramos histórico)
     - Penalti: poco predecible pre-partido (depende del árbitro ya modelado)

  2. Features de set piece por equipo:
     - sp_xg_for_rolling: xG de SP a favor en los últimos 10 partidos
     - sp_xg_against_rolling: xG de SP en contra
     - sp_goals_pct: qué fracción de sus goles son de SP (estilo de juego)
     - corners_to_sp_conversion: eficiencia en corners (SP generados/corner)

FUENTES:
  - Understat: tiene tipo de situación por disparo (SetPiece, OpenPlay,
    FromCorner, DirectFreekick, Penalty)
  - football-data.co.uk: no tiene separación por tipo de jugada
  - Si no hay datos de SP: las features quedan NaN (LightGBM las ignora)

LIMITACIÓN HONESTA:
  Sin datos granulares de Understat por disparo (no solo por partido),
  no podemos calcular el xG de SP por partido histórico. Lo que sí podemos
  hacer es usar el ratio de goles de SP como proxy del estilo del equipo.
  Los datos granulares por disparo requieren scraping de
  understat.com/match/{id} partido a partido — costoso pero posible.
"""

from __future__ import annotations

import logging
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

# ── Estadísticas de set piece conocidas LaLiga 2019-2024 ─────────────────────
# Fuente: análisis Opta/StatsBomb publicados, datos de Understat
# Actualizar con datos reales del pipeline

# Porcentaje aproximado de goles de set piece por equipo en LaLiga
# (cuando no hay datos granulares disponibles — prior informado)
SP_GOALS_PCT_PRIOR: float = 0.34    # 34% media LaLiga
SP_XG_PER_CORNER_PRIOR: float = 0.045  # 4.5 xG por córner (media LaLiga)

# Equipos con reputación conocida de set piece (actualizar por temporada)
# Se usa como prior cuando hay pocos datos propios
KNOWN_SP_SPECIALISTS: dict[str, float] = {
    # > 0.3 = por encima de la media en SP, < 0.3 = por debajo
    "Atletico Madrid": 0.42,
    "Real Madrid":     0.35,
    "Sevilla":         0.38,
    "Athletic Club":   0.40,  # altura media alta
    "Ath Bilbao":      0.40,
    "Osasuna":         0.41,
    "Barcelona":       0.28,  # juego abierto dominante
    "Villarreal":      0.30,
    # Bundesliga 2 — equipos con altura media alta o tradición SP
    "Hamburger SV":    0.38,
    "Hamburg":         0.38,
    "Schalke 04":      0.37,
    "Schalke":         0.37,
    "FC Koln":         0.36,
    "Koln":            0.36,
    "1.FC Koln":       0.36,
    "FC Nurnberg":     0.35,
    "Nurnberg":        0.35,
    "Hannover 96":     0.34,
    "Hannover":        0.34,
    "Fortuna Dusseldorf": 0.33,
    "Fortuna Dusseldorf ": 0.33,
}


def add_set_piece_features(
    df: pd.DataFrame,
    match_shots_df: Optional[pd.DataFrame] = None,
) -> pd.DataFrame:
    """
    Añade features de set piece al DataFrame.

    Args:
        df:             DataFrame principal de partidos
        match_shots_df: DataFrame con datos granulares de disparos por partido
                        (de Understat o StatsBomb). Columnas esperadas:
                        match_id, team, situation (SetPiece/OpenPlay/etc.),
                        xG, result, home_away

                        Si es None, usa proxies calculados de las columnas
                        disponibles (corners, goles, ratios históricos).

    Features generadas:
      f_sp_xg_for_home / away    : xG de SP del equipo en los últimos 10p
      f_sp_xg_against_home / away: xGA de SP del equipo en los últimos 10p
      f_sp_xg_diff_home / away   : f_sp_xg_for - f_sp_xg_against
      f_sp_specialist_home / away: índice de especialización en SP [0,1]
      f_corners_xg_potential_h/a : corners_per_game × xG_por_corner
    """
    df = df.copy().sort_values("date").reset_index(drop=True)

    if match_shots_df is not None and not match_shots_df.empty:
        df = _add_sp_from_shots(df, match_shots_df)
    else:
        df = _add_sp_from_proxies(df)

    logger.info(
        "Set piece features: cobertura xG_SP=%.0f%% | proxy=%.0f%%",
        df["f_sp_xg_for_home"].notna().mean() * 100,
        df.get("f_corners_xg_potential_h", pd.Series()).notna().mean() * 100,
    )
    return df


def _add_sp_from_shots(df: pd.DataFrame, shots_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula xG de set piece desde datos granulares de disparos.
    shots_df debe tener: match_id, team, situation, xG, home_away
    """
    # Filtrar solo disparos de set piece
    sp_situations = {"SetPiece", "FromCorner", "DirectFreekick"}
    shots_sp = shots_df[shots_df["situation"].isin(sp_situations)].copy()

    # Agregar xG de SP por partido y equipo
    sp_agg = (
        shots_sp.groupby(["match_id", "team", "home_away"])["xG"]
        .sum()
        .reset_index()
        .rename(columns={"xG": "sp_xg"})
    )

    # Merge con df principal
    # Esta función requiere match_id en df — disponible si se usa API-Football
    if "match_id" not in df.columns:
        logger.warning("match_id no disponible — usando proxies para SP features")
        return _add_sp_from_proxies(df)

    df = df.merge(
        sp_agg[sp_agg["home_away"] == "h"].rename(columns={"sp_xg": "sp_xg_home_raw"}),
        on="match_id", how="left"
    )
    df = df.merge(
        sp_agg[sp_agg["home_away"] == "a"].rename(columns={"sp_xg": "sp_xg_away_raw"}),
        on="match_id", how="left"
    )

    # Rolling de xG de SP por equipo
    for side, sp_col, xg_conceded_col, team_col in [
        ("home", "sp_xg_home_raw", "sp_xg_away_raw", "home_team"),
        ("away", "sp_xg_away_raw", "sp_xg_home_raw", "away_team"),
    ]:
        df[f"f_sp_xg_for_{side}"] = (
            df.groupby(team_col)[sp_col]
            .transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        )
        df[f"f_sp_xg_against_{side}"] = (
            df.groupby(team_col)[xg_conceded_col]
            .transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        )
        df[f"f_sp_xg_diff_{side}"] = (
            df[f"f_sp_xg_for_{side}"] - df[f"f_sp_xg_against_{side}"]
        ).round(4)

    return _add_sp_specialist_index(df)


def _add_sp_from_proxies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Proxy de set piece cuando no hay datos granulares de disparos.

    Proxies usados:
    1. Corners rolling × xG_por_corner_prior = potencial ofensivo de SP
    2. Ratio histórico de SP goles del equipo (si están anotados)
    3. Prior de conocimiento del equipo (KNOWN_SP_SPECIALISTS)

    Esta es la versión de producción cuando Understat solo tiene totales
    de xG por partido (no por situación).
    """
    for col in ["f_sp_xg_for_home", "f_sp_xg_for_away",
                "f_sp_xg_against_home", "f_sp_xg_against_away",
                "f_sp_xg_diff_home", "f_sp_xg_diff_away"]:
        df[col] = float("nan")

    # Proxy 1: corners rolling × conversión esperada
    if "corners_home" in df.columns:
        for side, c_col in [("home", "corners_home"), ("away", "corners_away")]:
            team_col = f"{side}_team"
            df[f"f_corners_xg_potential_{side[0]}"] = (
                df.groupby(team_col)[c_col]
                .transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
                * SP_XG_PER_CORNER_PRIOR
            ).round(4)

    # Proxy 2: especialización conocida del equipo
    df = _add_sp_specialist_index(df)
    return df


def _add_sp_specialist_index(df: pd.DataFrame) -> pd.DataFrame:
    """
    Índice de especialización en set piece [0, 1].
    Combina el prior de conocimiento del equipo con datos históricos si disponibles.
    """
    for side in ["home", "away"]:
        team_col = f"{side}_team"
        df[f"f_sp_specialist_{side}"] = (
            df[team_col].map(KNOWN_SP_SPECIALISTS).fillna(SP_GOALS_PCT_PRIOR)
        )
    df["f_sp_specialist_delta"] = (
        df["f_sp_specialist_home"] - df["f_sp_specialist_away"]
    ).round(4)
    return df


def get_sp_feature_columns(df: Optional[pd.DataFrame] = None) -> list[str]:
    cols = [
        "f_sp_xg_for_home", "f_sp_xg_for_away",
        "f_sp_xg_against_home", "f_sp_xg_against_away",
        "f_sp_xg_diff_home", "f_sp_xg_diff_away",
        "f_sp_specialist_home", "f_sp_specialist_away",
        "f_sp_specialist_delta",
        "f_corners_xg_potential_h", "f_corners_xg_potential_a",
    ]
    if df is not None:
        cols = [c for c in cols if c in df.columns]
    return cols
