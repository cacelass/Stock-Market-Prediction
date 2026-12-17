# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""Filtro de features: elimina las 130 features de ruido identificadas por feature selection.

Basado en el análisis de importancia de LightGBM (reports/feature_selection_laliga2.json):
- 334 features totales
- 67 útiles (top 20% por importancia)
- 130 ruido (0 importancia)
- 137 intermedios

Uso:
    from inversion.features.feature_filter import get_useful_features, filter_features

    # Obtener lista de features útiles
    useful = get_useful_features("laliga2")

    # Filtrar un DataFrame
    df_filtered = filter_features(df, useful)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Any, cast
ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = ROOT / "reports"

# Cache de features útiles
_USEFUL_CACHE: dict[str, list[str]] = {}


def get_useful_features(league: str = "laliga2") -> list[str]:
    """Devuelve la lista de features útiles para una liga.

    Carga desde reports/feature_selection_{league}.json si existe.
    Si no, devuelve lista vacía (no filtrar).
    """
    if league in _USEFUL_CACHE:
        return _USEFUL_CACHE[league]

    sel_path = REPORTS_DIR / f"feature_selection_{league}.json"
    if sel_path.exists():
        try:
            sel = json.loads(sel_path.read_text())
            useful = sel.get("useful_features", [])
            _USEFUL_CACHE[league] = useful
            return cast(list[str], useful)
        except Exception:
            pass

    _USEFUL_CACHE[league] = []
    return []


def get_noise_features(league: str = "laliga2") -> list[str]:
    """Devuelve la lista de features de ruido para una liga."""
    sel_path = REPORTS_DIR / f"feature_selection_{league}.json"
    if sel_path.exists():
        try:
            sel = json.loads(sel_path.read_text())
            return cast(list[str], sel.get("noise_features", []))
        except Exception:
            pass
    return []


def filter_features(df, useful_features: Optional[list[str]] = None, league: str = "laliga2"):
    """Filtra un DataFrame para mantener solo las features útiles.

    Si useful_features es None, carga desde el reporte de selección.
    Si no hay reporte, devuelve el DataFrame sin cambios.
    """
    if useful_features is None:
        useful_features = get_useful_features(league)

    if not useful_features:
        return df

    # Mantener columnas no-feature + features útiles
    non_feature_cols = [c for c in df.columns if not c.startswith("f_")]
    cols_to_keep = non_feature_cols + [c for c in useful_features if c in df.columns]
    return df[cols_to_keep]


def get_feature_reduction_stats(league: str = "laliga2") -> dict[str, Any]:
    """Devuelve estadísticas de reducción de features."""
    sel_path = REPORTS_DIR / f"feature_selection_{league}.json"
    if sel_path.exists():
        try:
            sel = json.loads(sel_path.read_text())
            return {
                "total": sel.get("n_features", 0),
                "useful": sel.get("n_useful", 0),
                "noise": sel.get("n_noise", 0),
                "middle": sel.get("n_middle", 0),
                "reduction_pct": round((sel.get("n_noise", 0) / sel.get("n_features", 1)) * 100, 1),
            }
        except Exception:
            pass
    return {"total": 0, "useful": 0, "noise": 0, "middle": 0, "reduction_pct": 0.0}
