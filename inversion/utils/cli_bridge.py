"""Wrappers para funciones de cli/ que los módulos de models/features necesitan.

Evita la violación de capas (models/features → cli). Re-exporta las
funciones canónicas desde su ubicación correcta.
"""

from __future__ import annotations

# _normalize_team: re-exportado desde utils/team_names (NORM-001)
from inversion.utils.team_names import normalize_canonical as _normalize_team

# _model_name_for_leagues: lógica de naming de modelos por liga
def _model_name_for_leagues(leagues: str) -> str:
    """Nombre canónico del modelo para un conjunto de ligas."""
    lg = leagues.strip().lower().replace(" ", "_")
    return f"stock_prediction_model_{lg}" if lg else "stock_prediction_model"

# load_models_and_history: re-exportado desde cli/scan_loaders (lazy para evitar ciclo)
def load_models_and_history(leagues: str):
    """Carga modelos e históricos por liga. Delega a cli/scan_loaders."""
    from inversion.cli.scan_loaders import load_models_and_history as _load
    return _load(leagues)

__all__ = ["_normalize_team", "_model_name_for_leagues", "load_models_and_history"]
