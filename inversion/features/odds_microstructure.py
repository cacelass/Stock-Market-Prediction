# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""edgebet/features/odds_microstructure.py

Features de microestructura de mercado pre-partido a partir de los snapshots
de cuotas que acumula el cron ``grab-odds-history`` en
``reports/odds_history/{league}.jsonl`` (ver ``edgebet/cli/agents.py``).

Cada línea del ``.jsonl`` es una foto del mercado para un partido:

    {"match_key": "...", "home": "...", "away": "...",
     "commence_time": "...Z", "captured_at": "...+00:00",
     "hours_to_kickoff": 8.82, "best_h/d/a": ..., "best_label": ...,
     "sharp_h/d/a": ..., "ah": null}

Este módulo convierte esa serie temporal en features tabulares de drift,
volatilidad y momentum para integrarlas en el pipeline de ``build_features``.

Advertencias de diseño
----------------------
(a) **Anti-leakage**: solo se usa información *pre-kickoff*. En
    :func:`compute_odds_microstructure` se descarta estrictamente cualquier
    snapshot con ``captured_at >= commence_time`` o ``hours_to_kickoff <= 0``.
    Un partido se describe, por tanto, exclusivamente con lo que el mercado ya
    sabía antes de empezar.

(b) **Ventana observada**: los datos históricos cubren aproximadamente de
    ``0.25h`` a ``168h`` (7 días) antes del kickoff. Un partido con menos
    snapshots (p. ej. 1) o con una ventana temporal distinta puede sesgar las
    features de movimiento (drift, volatilidad y ``max_move``), que requieren
    al menos dos observaciones y cuyo valor depende de cuándo se capturaron.

(c) **Cobertura**: las features son ``NaN`` donde no hay cobertura. El cruce
    con el dataset de partidos se hace por ``(date, home_norm, away_norm)``
    usando :func:`edgebet.cli.base._normalize_team`; los partidos que no casan
    quedan a ``NaN`` y no se inventa ningún valor por defecto.

Nota: la columna ``ah`` (Asian Handicap) puede ser ``null`` o un dict anidado.
**No se usa todavía** en este ticket (features de microestructura AH
*pending*); queda documentada aquí como pendiente para un ticket posterior.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from inversion.utils.paths import REPORTS_DIR
from typing import Any
logger = logging.getLogger(__name__)

ODDS_HISTORY_DIR: Path = REPORTS_DIR / "odds_history"

# Columnas que produce el recolector (una fila por snapshot).
RAW_COLUMNS = [
    "match_key", "home", "away", "commence_time", "captured_at",
    "hours_to_kickoff", "best_h", "best_d", "best_a", "best_label",
    "sharp_h", "sharp_d", "sharp_a", "ah", "league",
]

# Features de microestructura (una fila por partido tras el agregado).
FEATURE_COLUMNS = [
    "f_odsm_n_snaps",
    "f_odsm_hours_span",
    "f_odsm_hours_last",
    "f_odsm_best_h_last",
    "f_odsm_best_d_last",
    "f_odsm_best_a_last",
    "f_odsm_sharp_h_last",
    "f_odsm_sharp_d_last",
    "f_odsm_sharp_a_last",
    "f_odsm_best_h_drift",
    "f_odsm_best_d_drift",
    "f_odsm_best_a_drift",
    "f_odsm_best_h_vol",
    "f_odsm_sharp_best_gap_h",
    "f_odsm_sharp_best_gap_d",
    "f_odsm_sharp_best_gap_a",
    "f_odsm_n_moves_h",
    "f_odsm_max_move_h",
]

__all__ = [
    "ODDS_HISTORY_DIR",
    "RAW_COLUMNS",
    "FEATURE_COLUMNS",
    "load_odds_history",
    "compute_odds_microstructure",
    "add_odds_microstructure_features",
]


def load_odds_history(history_dir: Path | None = None) -> pd.DataFrame:
    """Lee todos los ``*.jsonl`` de ``history_dir`` en un único DataFrame.

    - El nombre del fichero sin extensión se añade como columna ``league``.
    - Las líneas vacías o malformadas se ignoran (``continue``).
    - ``commence_time`` y ``captured_at`` se parsean a ``datetime`` UTC.
    - Si el directorio no existe o no contiene ``*.jsonl``, devuelve un
      DataFrame vacío con :data:`RAW_COLUMNS`.
    """
    root = Path(history_dir) if history_dir is not None else ODDS_HISTORY_DIR

    if not root.exists():
        return pd.DataFrame(columns=RAW_COLUMNS)

    records: list[dict[str, Any]] = []
    for path in sorted(root.glob("*.jsonl")):
        league = path.stem
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            logger.warning("No se pudo leer %s", path)
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            rec["league"] = league
            records.append(rec)

    if not records:
        return pd.DataFrame(columns=RAW_COLUMNS)

    df = pd.DataFrame(records)
    for col in RAW_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan

    for col in ("commence_time", "captured_at"):
        df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")

    for col in ("hours_to_kickoff", "best_h", "best_d", "best_a",
                "sharp_h", "sharp_d", "sharp_a"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df[RAW_COLUMNS]


def _direction_changes(values: np.ndarray) -> int:
    """Nº de cambios de dirección (signo) en una serie, ignorando ceros."""
    if values.size < 2:
        return 0
    signs = np.sign(np.diff(values))
    signs = signs[signs != 0]
    if signs.size < 2:
        return 0
    return int(np.count_nonzero(signs[1:] != signs[:-1]))


def _max_step_move(values: np.ndarray) -> float:
    """``max |v[t]/v[t-1] - 1|`` entre observaciones consecutivas. NaN si <2."""
    if values.size < 2:
        return np.nan
    prev = values[:-1]
    cur = values[1:]
    valid = np.isfinite(prev) & np.isfinite(cur) & (prev != 0)
    if not valid.any():
        return np.nan
    ratios = cur[valid] / prev[valid]
    return float(np.max(np.abs(ratios - 1.0)))


def _drift(first: float, last: float) -> float:
    """``last/first - 1``. NaN si ``first`` no es válido o es 0."""
    if not np.isfinite(first) or first == 0 or not np.isfinite(last):
        return np.nan
    return float(last / first - 1.0)


def _sharp_best_gap(sharp_last: float, best_last: float) -> float:
    """``1/sharp - 1/best`` (gap de probabilidad implícita). NaN si falta alguno."""
    if not np.isfinite(sharp_last) or not np.isfinite(best_last):
        return np.nan
    if sharp_last == 0 or best_last == 0:
        return np.nan
    return float(1.0 / sharp_last - 1.0 / best_last)


def _group_features(g: pd.DataFrame) -> dict[str, Any]:
    """Agrega un partido (grupo de snapshots) a una fila de features."""
    g = g.sort_values("captured_at")
    n = len(g)

    best_h = g["best_h"].to_numpy(dtype=float)
    best_d = g["best_d"].to_numpy(dtype=float)
    best_a = g["best_a"].to_numpy(dtype=float)
    hours = g["hours_to_kickoff"].to_numpy(dtype=float)

    last = g.iloc[-1]

    hours_valid = hours[np.isfinite(hours)]
    hours_span = (
        float(np.max(hours_valid) - np.min(hours_valid))
        if hours_valid.size else np.nan
    )
    hours_last = float(np.min(hours_valid)) if hours_valid.size else np.nan

    best_h_last = float(best_h[-1]) if n else np.nan
    best_d_last = float(best_d[-1]) if n else np.nan
    best_a_last = float(best_a[-1]) if n else np.nan

    def _to_float(v: Any) -> float:
        try:
            return float(v)
        except (TypeError, ValueError):
            return np.nan

    sharp_h_last = _to_float(last.get("sharp_h"))
    sharp_d_last = _to_float(last.get("sharp_d"))
    sharp_a_last = _to_float(last.get("sharp_a"))

    vol_h = float(np.nanstd(best_h, ddof=0)) if n >= 2 else np.nan

    return {
        "f_odsm_n_snaps": int(n),
        "f_odsm_hours_span": hours_span,
        "f_odsm_hours_last": hours_last,
        "f_odsm_best_h_last": best_h_last,
        "f_odsm_best_d_last": best_d_last,
        "f_odsm_best_a_last": best_a_last,
        "f_odsm_sharp_h_last": sharp_h_last,
        "f_odsm_sharp_d_last": sharp_d_last,
        "f_odsm_sharp_a_last": sharp_a_last,
        "f_odsm_best_h_drift": _drift(best_h[0], best_h[-1]) if n >= 2 else np.nan,
        "f_odsm_best_d_drift": _drift(best_d[0], best_d[-1]) if n >= 2 else np.nan,
        "f_odsm_best_a_drift": _drift(best_a[0], best_a[-1]) if n >= 2 else np.nan,
        "f_odsm_best_h_vol": vol_h,
        "f_odsm_sharp_best_gap_h": _sharp_best_gap(sharp_h_last, best_h_last),
        "f_odsm_sharp_best_gap_d": _sharp_best_gap(sharp_d_last, best_d_last),
        "f_odsm_sharp_best_gap_a": _sharp_best_gap(sharp_a_last, best_a_last),
        "f_odsm_n_moves_h": _direction_changes(best_h),
        "f_odsm_max_move_h": _max_step_move(best_h),
    }


def compute_odds_microstructure(hist: pd.DataFrame) -> pd.DataFrame:
    """Agrega snapshots por partido en features de microestructura.

    Ordena cada partido por ``captured_at`` y **filtra estrictamente** las
    observaciones con ``captured_at >= commence_time`` o
    ``hours_to_kickoff <= 0`` (anti-leakage). Devuelve una fila por partido con
    las claves ``(date, home_norm, away_norm)`` y :data:`FEATURE_COLUMNS`.
    """
    out_cols = ["date", "home_norm", "away_norm"] + FEATURE_COLUMNS
    if hist is None or hist.empty:
        return pd.DataFrame(columns=out_cols)

    # Import local para evitar ciclo de importación edgebet.features <-> edgebet.cli.
    from inversion.utils.cli_bridge import _normalize_team

    df = hist.copy()
    df["commence_time"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["captured_at"] = pd.to_datetime(df["captured_at"], utc=True, errors="coerce")

    # Anti-leakage estricto: solo pre-kickoff.
    valid = (
        df["commence_time"].notna()
        & df["captured_at"].notna()
        & (df["captured_at"] < df["commence_time"])
        & (pd.to_numeric(df["hours_to_kickoff"], errors="coerce") > 0)
    )
    df = df[valid]
    if df.empty:
        return pd.DataFrame(columns=out_cols)

    records: list[dict[str, Any]] = []
    for match_key, g in df.groupby("match_key", sort=False):
        g = g.sort_values("captured_at")
        row = {
            "date": pd.Timestamp(g["commence_time"].iloc[0]).strftime("%Y-%m-%d"),
            "home_norm": _normalize_team(g["home"].iloc[0]),
            "away_norm": _normalize_team(g["away"].iloc[0]),
        }
        row.update(_group_features(g))
        records.append(row)

    feats = pd.DataFrame(records, columns=out_cols)
    # Una sola fila por clave de cruce (evita duplicar filas en el join).
    feats = feats.drop_duplicates(subset=["date", "home_norm", "away_norm"], keep="first")
    return feats.reset_index(drop=True)


def add_odds_microstructure_features(
    df: pd.DataFrame, history_dir: Path | None = None
) -> pd.DataFrame:
    """Añade las features ``f_odsm_*`` al DataFrame de partidos.

    Carga y agrega ``reports/odds_history/*.jsonl`` y hace ``left join`` por
    ``(date, home_norm, away_norm)``, normalizando ``home_team`` / ``away_team``
    con :func:`edgebet.cli.base._normalize_team`. No cambia el número de filas
    ni el orden del ``df`` de entrada. Si no hay datos (o faltan columnas de
    cruce), añade todas las :data:`FEATURE_COLUMNS` a ``NaN`` y devuelve el df
    sin fallar.
    """
    out = df.copy()

    def _all_nan() -> pd.DataFrame:
        for col in FEATURE_COLUMNS:
            out[col] = np.nan
        return out

    key_cols = ("date", "home_team", "away_team")
    if not all(c in out.columns for c in key_cols):
        logger.warning(
            "add_odds_microstructure_features: faltan columnas de cruce %s "
            "-- features f_odsm_* a NaN.", [c for c in key_cols if c not in out.columns],
        )
        return _all_nan()

    hist = load_odds_history(history_dir)
    feats = compute_odds_microstructure(hist)
    if feats.empty:
        return _all_nan()

    from inversion.utils.cli_bridge import _normalize_team

    keys = pd.DataFrame({
        "date": pd.to_datetime(out["date"], errors="coerce").dt.strftime("%Y-%m-%d"),
        "home_norm": out["home_team"].map(_normalize_team),
        "away_norm": out["away_team"].map(_normalize_team),
    }, index=out.index)

    merged = keys.merge(
        feats, on=["date", "home_norm", "away_norm"], how="left", sort=False,
    )
    # El merge preserva el orden de `keys`; con claves únicas de `feats` la
    # longitud no cambia.
    for col in FEATURE_COLUMNS:
        out[col] = merged[col].to_numpy() if col in merged.columns else np.nan
    return out
