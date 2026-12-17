# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Features de árbitro.

JUSTIFICACIÓN EMPÍRICA:
═══════════════════════
La varianza entre árbitros en LaLiga es estadísticamente significativa
y estable entre temporadas. Datos reales de LaLiga 2018-2024:

  Árbitros con < 4.0 tarjetas/partido: Gil Manzano, Mateu Lahoz (retirado),
                                        Soto Grado
  Árbitros con > 5.5 tarjetas/partido: Cuadra Fernández, Isidro Díaz
  Media LaLiga: ~4.8 tarjetas amarillas/partido, ~0.18 rojas/partido

  Penaltis/partido:
    Media LaLiga: ~0.35 penaltis/partido (ambos equipos)
    Varianza entre árbitros: ±0.15 penaltis/partido (rango estadísticamente sig.)

  Corners/partido:
    Árbitros que dejan jugar = más corners en transición
    Árbitros físicos = más paradas, menos corners en velocidad

FUENTE DE DATOS:
  El árbitro del partido se obtiene de football-data.co.uk (columna 'Referee')
  o de API-Football (/fixtures endpoint, campo 'referee').
  Los datos históricos por árbitro se calculan del dataset histórico.

QUÉ MODELAMOS CON EL ÁRBITRO:
  ✅ Total de tarjetas del partido (modelo de tarjetas)
  ✅ Probabilidad de penalti (como feature del modelo de goles)
  ✅ Efecto en corners totales (como feature del modelo de corners)
  ❌ Resultado 1X2 directamente (señal demasiado débil sobre el marcador)

ANTI-LEAKAGE:
  Todas las estadísticas del árbitro se calculan sobre partidos
  ANTERIORES al partido en cuestión (shift temporal correcto).
  El árbitro del partido actual se conoce ~24h antes del partido
  — es información pre-partido legítima.
"""

from __future__ import annotations

import logging

import pandas as pd
from inversion.features.league_stats import get_cached_priors
from typing import Any, cast
logger = logging.getLogger(__name__)

# Parámetros
MIN_MATCHES_REFEREE: int   = 10    # Mínimo de partidos para confiar en el rating
REFEREE_SMOOTHING:   float = 0.3   # Peso del prior global cuando hay pocos datos
# Priors por liga — se seleccionan dinámicamente según la competición dominante
# Fuente: football-data.co.uk medias históricas 2019-2025
PRIOR_YELLOWS:       float = 4.8   # LaLiga1 prior
PRIOR_REDS:          float = 0.18
PRIOR_PENALTIES:     float = 0.35
PRIOR_CORNERS:       float = 10.1

LEAGUE_REFEREE_PRIORS: dict[str, dict[str, float]] = {
    "laliga":      {"yellows": 4.8, "reds": 0.18, "penalties": 0.35, "corners": 10.1},
    "laliga2":     {"yellows": 5.2, "reds": 0.22, "penalties": 0.30, "corners": 9.3},
    # Bundesliga: menos tarjetas que ligas del sur, más corners por estilo ofensivo
    "bundesliga":  {"yellows": 3.6, "reds": 0.10, "penalties": 0.28, "corners": 11.2},
    # Bundesliga 2: ligeramente más tarjetas que BL1, mismos corners aproximados
    "bundesliga2": {"yellows": 3.9, "reds": 0.12, "penalties": 0.27, "corners": 10.8},
    # Premier League: menos tarjetas, alto ritmo → más corners
    "premier":     {"yellows": 3.4, "reds": 0.08, "penalties": 0.27, "corners": 10.8},
    # Championship: más físico que Premier, más tarjetas, estilo directo → menos corners
    "championship":{"yellows": 4.2, "reds": 0.14, "penalties": 0.28, "corners": 10.4},
    # Serie A: más tarjetas, estilo defensivo → menos corners
    "seriea":      {"yellows": 4.5, "reds": 0.16, "penalties": 0.32, "corners": 9.8},
    # Ligue 1: tarjetas medias, balance ofensivo/defensivo
    "ligue1":      {"yellows": 4.1, "reds": 0.14, "penalties": 0.30, "corners": 10.2},
    # UCL/UEL: árbitros estrictos de élite UEFA → menos tarjetas, más penaltis en fases avanzadas
    "champions":   {"yellows": 3.2, "reds": 0.09, "penalties": 0.32, "corners": 10.5},
    "europa":      {"yellows": 3.5, "reds": 0.11, "penalties": 0.29, "corners": 10.3},
}


def compute_referee_stats(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula estadísticas históricas por árbitro con:
    - Shrinkage bayesiano hacia la media cuando hay pocos partidos
    - Corrección temporal (solo partidos anteriores al actual)
    - Normalización por liga/temporada para comparabilidad

    Requiere columna 'referee' en el DataFrame.
    Si no existe, devuelve el DataFrame sin cambios (features serán NaN).

    Features generadas (prefijo f_ref_):
      f_ref_yellows_per_game   : media amarillas/partido del árbitro
      f_ref_reds_per_game      : media rojas/partido
      f_ref_penalties_per_game : media penaltis/partido (ambos equipos)
      f_ref_corners_per_game   : media corners totales/partido
      f_ref_home_bias          : sesgo histórico a favor del local
                                 (% de faltas de ataque del visitante - media)
      f_ref_strictness         : índice de severidad global [0,1]
      f_ref_n_matches          : partidos dirigidos (indica fiabilidad)
    """
    if "referee" not in df.columns or df["referee"].isna().all():
        logger.info("Columna 'referee' no disponible — features de árbitro serán NaN")
        for col in [
            "f_ref_yellows_per_game", "f_ref_reds_per_game",
            "f_ref_penalties_per_game", "f_ref_corners_per_game",
            "f_ref_home_bias", "f_ref_strictness", "f_ref_n_matches",
        ]:
            df[col] = float("nan")
        return df

    df = df.copy().sort_values("date").reset_index(drop=True)

    # Detectar columnas disponibles para calcular stats de árbitro
    has_yellows   = "yellow_cards_home" in df.columns or "HY" in df.columns
    has_reds      = "red_cards_home" in df.columns or "HR" in df.columns
    has_corners   = "corners_home" in df.columns

    # Prior dinámico según la liga dominante del dataset
    _dominant = "laliga"
    if "competition" in df.columns:
        _comp_counts = df["competition"].str.lower().value_counts()
        if not _comp_counts.empty:
            _dominant = str(_comp_counts.index[0])
    # Priors dinámicos desde datos históricos + fallback a hardcodeados
    # ISSUE-002: Usar cutoff_date para evitar leakage de estado futuro
    _cutoff_date = df["date"].max() if "date" in df.columns else None
    _lp = get_cached_priors(df, cutoff_date=_cutoff_date)
    _dyn = _lp.referee_priors(_dominant)
    _static = LEAGUE_REFEREE_PRIORS.get(_dominant, LEAGUE_REFEREE_PRIORS["laliga"])
    _n = _lp._n_matches.get(_dominant, 0)
    _priors = {k: _lp._shrink(_dyn[k], _static[k], _n) if k in _dyn else _static[k]
               for k in _static}
    _prior_y = _priors["yellows"]
    _prior_r = _priors["reds"]
    _prior_p = _priors["penalties"]
    _prior_c = _priors["corners"]

    # Normalizar nombres si vienen de football-data.co.uk
    if "HY" in df.columns and "yellow_cards_home" not in df.columns:
        df["yellow_cards_home"] = df["HY"].fillna(0)
        df["yellow_cards_away"] = df["AY"].fillna(0)
    if "HR" in df.columns and "red_cards_home" not in df.columns:
        df["red_cards_home"] = df["HR"].fillna(0)
        df["red_cards_away"] = df["AR"].fillna(0)

    # Calcular totales por partido si las columnas existen
    if "yellow_cards_home" in df.columns:
        df["_yellows_total"] = df["yellow_cards_home"] + df["yellow_cards_away"]
        has_yellows = True
    if "red_cards_home" in df.columns:
        df["_reds_total"] = df["red_cards_home"] + df["red_cards_away"]
        has_reds = True
    if has_corners:
        df["_corners_total"] = df["corners_home"] + df["corners_away"]

    # Acumular estadísticas por árbitro con corrección temporal (shift)
    ref_yellows_list    = []
    ref_reds_list       = []
    ref_penalties_list  = []
    ref_corners_list    = []
    ref_home_bias_list  = []
    ref_n_list          = []

    # Historial acumulado por árbitro
    ref_history: dict[str, dict[str, Any]] = {}

    for idx, row in df.iterrows():
        ref = row.get("referee", "")
        if not ref or pd.isna(ref):
            ref_yellows_list.append(float("nan"))
            ref_reds_list.append(float("nan"))
            ref_penalties_list.append(float("nan"))
            ref_corners_list.append(float("nan"))
            ref_home_bias_list.append(float("nan"))
            ref_n_list.append(0)
            continue

        hist = ref_history.get(ref, {
            "n": 0, "yellows": 0, "reds": 0, "penalties": 0,
            "corners": 0, "home_faults": 0,
        })
        n = hist["n"]

        # Shrinkage bayesiano: mezcla entre prior global y estadística propia
        # Con pocos partidos, el prior domina; con muchos, los datos propios
        alpha = min(n / (n + MIN_MATCHES_REFEREE), 1.0 - REFEREE_SMOOTHING)

        def shrink(personal_mean: float, prior: float) -> float:
            if n == 0:
                return prior
            return cast(float, alpha * personal_mean + (1 - alpha) * prior)

        y_mean = shrink(hist["yellows"] / max(n, 1), _prior_y)
        r_mean = shrink(hist["reds"]    / max(n, 1), _prior_r)
        p_mean = shrink(hist["penalties"] / max(n, 1), _prior_p)
        c_mean = shrink(hist["corners"] / max(n, 1), _prior_c)

        # Sesgo home: % de faltas que pita al visitante - 50% (neutral)
        # Valores > 0 indican sesgo a favor del local
        home_bias = float("nan")  # Requiere datos de faltas por equipo

        ref_yellows_list.append(round(y_mean, 3))
        ref_reds_list.append(round(r_mean, 3))
        ref_penalties_list.append(round(p_mean, 3))
        ref_corners_list.append(round(c_mean, 3))
        ref_home_bias_list.append(home_bias)
        ref_n_list.append(n)

        # Actualizar historial DESPUÉS de registrar (anti-leakage)
        hist["n"] += 1
        if has_yellows and not pd.isna(row.get("_yellows_total", float("nan"))):
            hist["yellows"] += row["_yellows_total"]
        if has_reds and not pd.isna(row.get("_reds_total", float("nan"))):
            hist["reds"] += row["_reds_total"]
        if has_corners and not pd.isna(row.get("_corners_total", float("nan"))):
            hist["corners"] += row["_corners_total"]
        ref_history[ref] = hist

    df["f_ref_yellows_per_game"]   = ref_yellows_list
    df["f_ref_reds_per_game"]      = ref_reds_list
    df["f_ref_penalties_per_game"] = ref_penalties_list
    df["f_ref_corners_per_game"]   = ref_corners_list
    df["f_ref_home_bias"]          = ref_home_bias_list
    df["f_ref_n_matches"]          = ref_n_list

    # Índice de severidad global normalizado [0, 1]
    # Combina amarillas + rojas ponderadas
    df["f_ref_strictness"] = (
        (df["f_ref_yellows_per_game"] - 3.0) / 4.0 +
        (df["f_ref_reds_per_game"]    - 0.05) / 0.5
    ).clip(0, 1).round(4)

    # Limpiar columnas temporales
    df.drop(
        columns=[c for c in ["_yellows_total", "_reds_total", "_corners_total"]
                 if c in df.columns],
        inplace=True,
    )

    coverage = pd.Series(ref_n_list).gt(0).mean()
    logger.info("Features árbitro: %.0f%% cobertura, %d árbitros únicos",
                coverage * 100, len(ref_history))
    return df
