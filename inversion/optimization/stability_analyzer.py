"""Estabilidad de hiperparámetros y regiones prometedoras (OPT-001)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np

from inversion.optimization.convergence_monitor import TrialRecord, encode_params


def _spearman(x: np.ndarray, y: np.ndarray) -> float:
    from scipy.stats import spearmanr

    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    rho = spearmanr(x, y).statistic
    return float(rho) if np.isfinite(rho) else 0.0


def analyze_stability(
    records: Sequence[TrialRecord],
    space: Mapping[str, Mapping[str, Any]],
    *,
    top_frac: float = 0.20,
    min_top: int = 3,
) -> dict[str, Any]:
    """Analiza si las mejores configuraciones forman una región estable.

    Devuelve dispersión por parámetro (normalizada), importancia (|Spearman|),
    distancia media entre los top-k y un ``stability_score`` 0–1 (1 = región
    muy compacta). No asume normalidad ni que el mejor trial sea representativo.
    """
    rows = [r for r in records if np.isfinite(r.value)]
    if len(rows) < 3 or not space:
        return {
            "n": len(rows), "stability_score": None,
            "dispersion": {}, "importance": {}, "top_k": 0,
            "best_gap": None,
        }
    rows = sorted(rows, key=lambda r: r.value)
    k = max(min_top, int(np.ceil(len(rows) * top_frac)))
    k = min(k, len(rows))
    top = rows[:k]

    x_all = np.vstack([encode_params(r.params, space) for r in rows])
    y_all = np.asarray([r.value for r in rows], dtype=float)
    x_top = np.vstack([encode_params(r.params, space) for r in top])

    names = [key for key in space if not str(key).startswith("_")]

    # Dispersión de los top-k en cada dimensión codificada.
    dispersion: dict[str, float] = {}
    idx = 0
    for key, spec in space.items():
        if str(key).startswith("_"):
            continue
        kind = str(spec.get("type", "float"))
        if kind in ("int", "float"):
            dispersion[key] = round(float(np.std(x_top[:, idx], ddof=0)), 6)
            idx += 1
        else:
            n_choices = len(list(spec.get("choices") or []))
            dispersion[key] = round(float(np.mean(np.std(
                x_top[:, idx:idx + n_choices], axis=0, ddof=0
            ))) if n_choices else 0.0, 6)
            idx += n_choices
    mean_dispersion = float(np.mean(list(dispersion.values()))) if dispersion else 0.0
    stability_score = float(np.clip(1.0 - mean_dispersion, 0.0, 1.0))

    # Importancia: |Spearman| de cada dimensión codificada con el valor.
    importance: dict[str, float] = {}
    idx = 0
    for key, spec in space.items():
        if str(key).startswith("_"):
            continue
        kind = str(spec.get("type", "float"))
        if kind in ("int", "float"):
            importance[key] = round(abs(_spearman(x_all[:, idx], y_all)), 6)
            idx += 1
        else:
            n_choices = len(list(spec.get("choices") or []))
            if n_choices:
                importance[key] = round(max(
                    abs(_spearman(x_all[:, idx + j], y_all)) for j in range(n_choices)
                ), 6)
            idx += n_choices

    # Distancia media entre los top-k (región compacta = pequeña).
    if len(x_top) > 1:
        dists = [
            float(np.linalg.norm(x_top[i] - x_top[j]))
            for i in range(len(x_top)) for j in range(i + 1, len(x_top))
        ]
        mean_dist = float(np.mean(dists))
    else:
        mean_dist = 0.0

    best, second = rows[0].value, rows[1].value
    best_gap = float(second - best) if len(rows) > 1 else 0.0

    return {
        "n": len(rows),
        "top_k": k,
        "stability_score": round(stability_score, 4),
        "mean_top_distance": round(mean_dist, 6),
        "dispersion": dispersion,
        "importance": importance,
        "best_gap": round(best_gap, 6),
        "parameter_names": names,
    }
