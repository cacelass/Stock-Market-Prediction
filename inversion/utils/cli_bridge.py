"""Wrappers para funciones de cli/ que los módulos de models/features necesitan.

Evita la violación de capas (models/features → cli). Re-exporta las
funciones canónicas desde su ubicación correcta.
"""

from __future__ import annotations

from typing import Any

# _normalize_team: re-exportado desde utils/team_names (NORM-001)
from inversion.utils.team_names import normalize_canonical as _normalize_team

# _model_name_for_sectors: lógica de naming de modelos por liga
def _model_name_for_sectors(sectors: str) -> str:
    """Nombre canónico del modelo para un conjunto de ligas."""
    sg = sectors.strip().lower().replace(" ", "_")
    return f"stock_prediction_model_{sg}" if sg else "stock_prediction_model"

# load_models_and_history: re-exportado desde cli/scan_loaders (lazy para evitar ciclo)
def load_models_and_history(sectors: str) -> Any:
    """Carga modelos e históricos por liga. Delega a cli/scan_loaders."""
    from inversion.cli.scan_loaders import load_models_and_history as _load
    return _load(sectors)

__all__ = ["_normalize_team", "_model_name_for_sectors", "load_models_and_history"]
