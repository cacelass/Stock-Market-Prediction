"""explain_shap.py — Informes SHAP del modelo multi-ticker (TMPL-003).

Genera reports/figures/shap_<TICKER>.png con el summary plot del modelo
entrenado (rf_<T>.pkl). Ejecutar con:
    make shap
o:
    .venv/bin/python inversion/models/explain_shap.py
"""

import matplotlib

matplotlib.use("Agg")

from collections.abc import Mapping, Sequence
from itertools import combinations
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from inversion.models.train_model import available_feature_cols
from inversion.utils import paths

FIGURES_DIR = paths.PROJECT_DIR / "reports" / "figures"


def shap_summary(ticker: str, max_display: int = 15) -> str:
    """Genera el summary plot SHAP del modelo del ticker y devuelve la ruta PNG."""
    import shap

    ticker = ticker.upper()
    model_path = paths.MODELS_DIR / f"rf_{ticker}.pkl"
    if not model_path.exists():
        raise FileNotFoundError(f"No hay modelo para '{ticker}': {model_path}. Ejecuta make train.")

    df = pd.read_csv(paths.INTERIM_DATA_DIR / f"features_{ticker}_ml_ready.csv")
    feature_cols = available_feature_cols(df)
    X = df[feature_cols].dropna()
    # Muestra acotada: SHAP en RF es exacto con TreeExplainer pero lento en 3.7k filas.
    sample = X.sample(n=min(300, len(X)), random_state=42)
    sample = sample.reset_index(drop=True)

    model = joblib.load(model_path)
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(sample)

    # Clasificación binaria: shap_values es [valores_clase0, valores_clase1].
    values = shap_values[1] if isinstance(shap_values, list) else shap_values

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    out = FIGURES_DIR / f"shap_{ticker}.png"
    plt.figure(figsize=(12, 8))
    shap.summary_plot(values, sample, max_display=max_display, show=False)
    plt.tight_layout()
    plt.savefig(out, dpi=150, bbox_inches="tight")
    plt.close()
    return str(out)


def shap_all() -> list[str]:
    """Genera el informe SHAP de todos los tickers con modelo entrenado."""
    written = []
    for model_path in sorted(paths.MODELS_DIR.glob("rf_*_base.pkl")):
        ticker = model_path.name.replace("rf_", "").replace("_base.pkl", "")
        try:
            written.append(shap_summary(ticker))
            print(f"   ✔ shap_{ticker}.png")
        except Exception as exc:  # noqa: BLE001 — continúa con el resto
            print(f"   ✘ {ticker}: {exc}")
    return written


def _average_ranks(values: np.ndarray) -> np.ndarray:
    """Rangos ascendentes con media en empates (base para Spearman)."""
    order = np.argsort(values, kind="stable")
    ranks = np.empty(len(values), dtype=float)
    sorted_values = values[order]
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and sorted_values[end] == sorted_values[start]:
            end += 1
        ranks[order[start:end]] = (start + 1 + end) / 2.0
        start = end
    return ranks


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman entre dos vectores mean|SHAP| (Pearson sobre rangos medios).

    Vectores constantes: 1.0 si ambos lo son (perfiles idénticos), 0.0 si solo
    uno lo es (la correlación de rangos no está definida con varianza cero).
    """
    ranks_a = _average_ranks(a)
    ranks_b = _average_ranks(b)
    centered_a = ranks_a - ranks_a.mean()
    centered_b = ranks_b - ranks_b.mean()
    denom = float(np.sqrt(np.dot(centered_a, centered_a) * np.dot(centered_b, centered_b)))
    if denom == 0.0:
        return 1.0 if np.all(a == a[0]) and np.all(b == b[0]) else 0.0
    return float(np.dot(centered_a, centered_b) / denom)


def _as_shap_matrix(value: Any, spec_name: str) -> tuple[np.ndarray, list[str] | None]:
    """Normaliza una matriz SHAP de una especificación a (array 2D, columnas|None)."""
    columns: list[str] | None = None
    try:
        if isinstance(value, pd.DataFrame):
            columns = [str(c) for c in value.columns]
            matrix = value.to_numpy(dtype=float)
        else:
            matrix = np.asarray(value, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"La especificación '{spec_name}' no es una matriz numérica 2D: {exc}") from exc
    if matrix.ndim != 2:
        raise ValueError(f"La especificación '{spec_name}' debe ser 2D (n_samples, n_features); recibido ndim={matrix.ndim}.")
    if matrix.shape[0] == 0 or matrix.shape[1] == 0:
        raise ValueError(f"La especificación '{spec_name}' está vacía: shape={matrix.shape}.")
    if not np.all(np.isfinite(matrix)):
        raise ValueError(f"La especificación '{spec_name}' contiene valores no finitos (NaN/inf).")
    return matrix, columns


def shap_specification_robustness(
    shap_matrices: Mapping[str, Any] | Sequence[Any],
    feature_names: Sequence[str] | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """Diagnóstico de robustez a la especificación de las atribuciones SHAP.

    Adaptación acotada de la advertencia de sensibilidad a la especificación de
    Rao & Rojas (arXiv:2509.05922, PAPER-0612): NO es un estimador DML/average
    partial effect ni un nowcaster de capitulación intradía, y **no sustenta
    afirmaciones causales** (la no-confounding no es defendible con features
    diarias endógenas de precios). Es solo un diagnóstico de estabilidad: mide
    si el ranking de features por mean|SHAP| se mantiene entre especificaciones
    razonables (p. ej. distinto modelo/seed/sample de explicación). Sin uso
    para trading sin validación walk-forward posterior del pipeline completo.

    Entrada preferida: matrices SHAP ya calculadas por especificación
    (``{"spec_a": array (n_samples, n_features), ...}`` o secuencia de arrays,
    renombrados ``spec_0``, ``spec_1``...). En clasificación binaria, pasa el
    array de la clase positiva (``shap_values[1]``), como hace ``shap_summary``.
    Todas las matrices deben compartir la misma forma (mismos datos explicados)
    y, si son DataFrames sin ``feature_names``, las mismas columnas.

    Devuelve, por especificación: ``mean_abs_shap`` y ``rankings`` (descendente,
    desempate lexicográfico por nombre); y entre pares: ``spearman`` sobre los
    rankings de mean|SHAP| y ``top_k_overlap`` (|intersección|/k efectivo).
    ``stability_score`` ∈ [0, 1] = 0.5·((mean_spearman+1)/2) + 0.5·mean_top_k_overlap.
    Con una sola especificación no hay pares: correlaciones medias = 1.0 por
    vacuidad (documentado, no evidencia de estabilidad cruzada).
    """
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError(f"top_k debe ser un entero >= 1; recibido {top_k!r}.")

    if isinstance(shap_matrices, Mapping):
        items: list[tuple[str, Any]] = [(str(name), value) for name, value in shap_matrices.items()]
    elif isinstance(shap_matrices, Sequence) and not isinstance(shap_matrices, (str, bytes)):
        items = [(f"spec_{i}", value) for i, value in enumerate(shap_matrices)]
    else:
        raise ValueError("shap_matrices debe ser un Mapping spec->matriz o una secuencia de matrices.")
    if not items:
        raise ValueError("Se requiere al menos una especificación con su matriz SHAP (entrada vacía).")
    if any(not name for name, _ in items):
        raise ValueError("Los nombres de especificación no pueden estar vacíos.")

    matrices: dict[str, np.ndarray] = {}
    df_columns: list[str] | None = None
    reference_shape: tuple[int, ...] | None = None
    for spec_name, value in items:
        matrix, columns = _as_shap_matrix(value, spec_name)
        if reference_shape is None:
            reference_shape = matrix.shape
        elif matrix.shape != reference_shape:
            raise ValueError(
                f"Forma SHAP discordante en '{spec_name}': {matrix.shape} frente a {reference_shape} (todas las especificaciones deben explicar los mismos datos)."
            )
        if columns is not None:
            if df_columns is None:
                df_columns = columns
            elif columns != df_columns:
                raise ValueError(f"Columnas discordantes en '{spec_name}': {columns} frente a {df_columns}.")
        matrices[spec_name] = matrix

    n_samples, n_features = matrices[items[0][0]].shape
    if feature_names is not None:
        names = [str(name) for name in feature_names]
    elif df_columns is not None:
        names = df_columns
    else:
        names = [f"feature_{i}" for i in range(n_features)]
    if len(names) != n_features:
        raise ValueError(f"feature_names tiene {len(names)} nombres para {n_features} features.")
    if len(set(names)) != n_features:
        raise ValueError(f"feature_names duplicados: {names}.")

    k_eff = min(top_k, n_features)
    mean_abs_shap: dict[str, list[float]] = {}
    rankings: dict[str, list[str]] = {}
    mean_abs_vectors: dict[str, np.ndarray] = {}
    top_k_sets: dict[str, set[str]] = {}
    for spec_name, matrix in matrices.items():
        mean_abs = np.mean(np.abs(matrix), axis=0)
        mean_abs_vectors[spec_name] = mean_abs
        mean_abs_shap[spec_name] = [float(v) for v in mean_abs]
        order = sorted(range(n_features), key=lambda i: (-float(mean_abs[i]), names[i]))
        rankings[spec_name] = [names[i] for i in order]
        top_k_sets[spec_name] = set(rankings[spec_name][:k_eff])

    spec_names = [name for name, _ in items]
    spearman: dict[str, float] = {}
    top_k_overlap: dict[str, float] = {}
    for name_a, name_b in combinations(spec_names, 2):
        pair = f"{name_a}|{name_b}"
        spearman[pair] = _spearman(mean_abs_vectors[name_a], mean_abs_vectors[name_b])
        top_k_overlap[pair] = len(top_k_sets[name_a] & top_k_sets[name_b]) / k_eff

    if spearman:
        mean_spearman = float(np.mean(list(spearman.values())))
        min_spearman = float(np.min(list(spearman.values())))
        mean_overlap = float(np.mean(list(top_k_overlap.values())))
        stability_score = 0.5 * ((mean_spearman + 1.0) / 2.0) + 0.5 * mean_overlap
    else:  # una sola especificación: sin pares que comparar
        mean_spearman = min_spearman = mean_overlap = stability_score = 1.0

    return {
        "feature_names": names,
        "spec_names": spec_names,
        "n_specs": len(spec_names),
        "n_samples": int(n_samples),
        "top_k": k_eff,
        "mean_abs_shap": mean_abs_shap,
        "rankings": rankings,
        "spearman": spearman,
        "mean_spearman": mean_spearman,
        "min_spearman": min_spearman,
        "top_k_overlap": top_k_overlap,
        "mean_top_k_overlap": mean_overlap,
        "stability_score": float(stability_score),
        "note": ("diagnostic only: attribution-stability across specifications; no causal claims; no trading use without downstream walk-forward validation"),
    }


def shap_specification_robustness_from_models(
    models: Mapping[str, Any] | Sequence[Any],
    X: pd.DataFrame | Any,
    feature_names: Sequence[str] | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """Wrapper modelo+datos sobre ``shap_specification_robustness`` (TreeExplainer).

    Modelos compatibles con ``shap.TreeExplainer`` (p. ej. los RandomForest de
    ``train_model``), como en ``shap_summary``: import perezoso de ``shap`` y,
    en binaria, atribuciones de la clase positiva (lista ``[1]`` o eje final
    ``[..., 1]``). Si ``X`` es un DataFrame se usa ``dropna()`` (mismo criterio
    que ``shap_summary``) y sus columnas como nombres por defecto. Mismas
    cautelas que la función pura: diagnóstico de estabilidad, sin afirmaciones
    causales ni uso directo para trading.
    """
    if isinstance(models, Mapping):
        items: list[tuple[str, Any]] = [(str(name), model) for name, model in models.items()]
    elif isinstance(models, Sequence) and not isinstance(models, (str, bytes)):
        items = [(f"spec_{i}", model) for i, model in enumerate(models)]
    else:
        raise ValueError("models debe ser un Mapping spec->modelo o una secuencia de modelos fitted.")
    if not items:
        raise ValueError("Se requiere al menos un modelo (entrada vacía).")

    import shap

    if isinstance(X, pd.DataFrame):
        if feature_names is None:
            feature_names = [str(c) for c in X.columns]
        X_values: Any = X.dropna().to_numpy(dtype=float)
    else:
        X_values = np.asarray(X, dtype=float)

    shap_matrices: dict[str, np.ndarray] = {}
    for spec_name, model in items:
        explainer = shap.TreeExplainer(model)
        values = explainer.shap_values(X_values)
        if isinstance(values, list):
            matrix = np.asarray(values[1] if len(values) > 1 else values[0], dtype=float)
        else:
            array = np.asarray(values, dtype=float)
            matrix = array[..., 1] if array.ndim == 3 and array.shape[-1] > 1 else array[..., 0] if array.ndim == 3 else array
        if matrix.ndim != 2:
            raise ValueError(f"SHAP de '{spec_name}' no es 2D tras extraer la clase positiva: shape={matrix.shape}.")
        shap_matrices[spec_name] = matrix

    return shap_specification_robustness(shap_matrices, feature_names=feature_names, top_k=top_k)


if __name__ == "__main__":
    shap_all()
