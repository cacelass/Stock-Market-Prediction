# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""Features de lesiones para el pipeline de scan.

Usa los datos de `data/external/injuries_fpl.json` (descargados por
`edgebet.data.scrape_availability_fpl`) para construir features de disponibilidad
de plantilla por equipo.

Features generadas:
  - f_injuries_home: número de jugadores no disponibles del equipo local
  - f_injuries_away: número de jugadores no disponibles del equipo visitante
  - f_injury_diff: diferencia (home - away)
  - f_injury_ratio_home: fracción de plantilla no disponible (home)
  - f_injury_ratio_away: fracción de plantilla no disponible (away)

Estas features son solo para el scan en vivo (datos actuales). Para
backtesting, se necesitarían datos históricos de lesiones.

Estado
------
DEPRECATED: ``inversion.data.scrape_availability_fpl`` (y
``inversion.data.scrape_fpl_all``, que usa ``add_fpl_features``) ya no existen
en el árbol. Las funciones que construyen features siguen funcionando si se
les pasa el dato ya cargado (``injuries`` / ``fpl_data``); si no, lanzan
``RuntimeError`` con un mensaje explícito en vez de romper el import del
módulo. La vía viva es ``inversion.features.market_features``.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, cast

# DEPRECATED: depende de 'inversion.data.scrape_availability_fpl', retirado
# del árbol. El import está guardado para que el módulo siga importándose.
_AVAILABILITY_IMPORT_ERROR: ImportError | None
try:
    from inversion.data.scrape_availability_fpl import get_team_injury_count, load_injuries

    _AVAILABILITY_IMPORT_ERROR = None
except ImportError as _exc:  # pragma: no cover - el módulo ya no existe en el árbol
    _AVAILABILITY_IMPORT_ERROR = _exc

logger = logging.getLogger(__name__)

# Tamaño típico de plantilla PL (25 jugadores registrados)
TYPICAL_SQUAD_SIZE = 25


def add_availability_features(df: Any, injuries: dict[str, Any] | None = None) -> Any:
    """Añade features de lesiones a un DataFrame de partidos.

    Args:
        df: DataFrame con columnas 'home_team' y 'away_team'.
        injuries: datos de lesiones (si None, carga desde disco).

    Returns:
        DataFrame con columnas de lesiones añadidas.

    Raises:
        RuntimeError: si ``injuries`` es None y falta el módulo retirado
            ``inversion.data.scrape_availability_fpl``.
    """
    if injuries is None:
        if _AVAILABILITY_IMPORT_ERROR is not None:
            raise RuntimeError(
                "availability_features está DEPRECATED y requiere el módulo retirado "
                "'inversion.data.scrape_availability_fpl' "
                f"(import falló: {_AVAILABILITY_IMPORT_ERROR}). Pasa `injuries` "
                "explícito o usa inversion.features.market_features."
            )
        injuries = load_injuries()
    if injuries is None:
        logger.warning("No hay datos de lesiones disponibles. Features a 0.")
        df = df.copy()
        df["f_injuries_home"] = 0
        df["f_injuries_away"] = 0
        df["f_injury_diff"] = 0
        df["f_injury_ratio_home"] = 0.0
        df["f_injury_ratio_away"] = 0.0
        return df

    teams = injuries.get("teams", {})
    df = df.copy()

    def _count(team_name: str) -> int:
        return cast(int, teams.get(team_name, {}).get("n_total_unavailable", 0))

    df["f_injuries_home"] = df["home_team"].map(_count).fillna(0).astype(int)
    df["f_injuries_away"] = df["away_team"].map(_count).fillna(0).astype(int)
    df["f_injury_diff"] = df["f_injuries_home"] - df["f_injuries_away"]
    df["f_injury_ratio_home"] = (df["f_injuries_home"] / TYPICAL_SQUAD_SIZE).round(4)
    df["f_injury_ratio_away"] = (df["f_injuries_away"] / TYPICAL_SQUAD_SIZE).round(4)

    return df


def get_injury_feature_columns() -> list[str]:
    """Devuelve la lista de columnas de lesiones."""
    return [
        "f_injuries_home",
        "f_injuries_away",
        "f_injury_diff",
        "f_injury_ratio_home",
        "f_injury_ratio_away",
    ]


def add_fpl_features(df: Any, fpl_data: dict[str, Any] | None = None) -> Any:
    """Añade features de FPL (fuerza de equipo, forma) a un DataFrame.

    Args:
        df: DataFrame con columnas 'home_team' y 'away_team'.
        fpl_data: datos de FPL (si None, carga desde disco).

    Returns:
        DataFrame con columnas FPL añadidas.

    Raises:
        RuntimeError: si ``fpl_data`` es None y falta el módulo retirado
            ``inversion.data.scrape_fpl_all``.
    """
    if fpl_data is None:
        try:
            from inversion.data.scrape_fpl_all import load_fpl_data
        except ImportError as exc:
            raise RuntimeError(
                "add_fpl_features está DEPRECATED: 'inversion.data.scrape_fpl_all' "
                f"ya no existe (import falló: {exc}). Pasa `fpl_data` explícito o "
                "usa inversion.features.market_features."
            ) from exc
        fpl_data = load_fpl_data()
    if fpl_data is None:
        logger.warning("No hay datos FPL. Features a 0.")
        df = df.copy()
        for col in ["f_fpl_str_home", "f_fpl_str_away", "f_fpl_form_home", "f_fpl_form_away"]:
            df[col] = 0.0
        return df

    teams = fpl_data.get("teams", {})
    form = fpl_data.get("player_form", {})

    df = df.copy()

    def _str(team, key):
        return teams.get(team, {}).get(key, 0)

    def _form(team, key):
        return form.get(team, {}).get(key, 0.0)

    df["f_fpl_str_home"] = df["home_team"].map(lambda t: _str(t, "strength_overall_home")).fillna(0).astype(int)
    df["f_fpl_str_away"] = df["away_team"].map(lambda t: _str(t, "strength_overall_away")).fillna(0).astype(int)
    df["f_fpl_form_home"] = df["home_team"].map(lambda t: _form(t, "avg_form")).fillna(0.0)
    df["f_fpl_form_away"] = df["away_team"].map(lambda t: _form(t, "avg_points_per_game")).fillna(0.0)

    return df
