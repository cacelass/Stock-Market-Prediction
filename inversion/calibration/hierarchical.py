"""Calibración jerárquica con nested walk-forward.

La calibración jerárquica prueba calibradores a diferentes niveles de
granularidad:

  * **Global**: todos los datos juntos.
  * **sector**: separado por liga (columna ``sector_col``).
  * **Season**: separado por liga + temporada.

El nested walk-forward tiene un bucle exterior (walk-forward por temporada,
usando ``season_folds`` de ``inversion.calibration.compare_goal_models``) y un
bucle interior (selección del mejor calibrador en el fold de test, probando todos los
calibradores en todos los niveles jerárquicos).

Los intervalos de confianza se calculan con bootstrap (100 repeticiones) sobre
los folds. La selección es "reproducible" si el mismo calibrador/jerarquía
gana en ≥70 % de los folds.

Estado
------
DEPRECATED: depende de módulos retirados. ``inversion.models.benchmark_metrics``
(import top-level de ``classwise_ece_1x2``/``logloss_1x2``) e
``inversion.calibration.compare_goal_models`` (``season_folds`` y
``outcome_index``, imports perezosos) ya no existen en el árbol. El módulo
importa igualmente (el import top-level está guardado); los helpers puros
(calibradores, dataclasses, ``_fit_at_level``, ``_predict_at_level``) siguen
funcionando, y ``nested_walk_forward``/``evaluate_calibration`` lanzan
``RuntimeError`` con un mensaje explícito al llamarse.

API:

    >>> from inversion.calibration.hierarchical import nested_walk_forward
    >>> result = nested_walk_forward(df)
    >>> print(result.calibrator, result.hierarchy)

    >>> from inversion.calibration.hierarchical import evaluate_calibration
    >>> eval_result = evaluate_calibration(df, calibrator="platt", hierarchy="sector")
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable, Optional, Any, Protocol
import numpy as np
import pandas as pd

from inversion.calibration.calibrate import (
    PlattCalibrator,
    SegmentedIsotonicCalibrator,
    brier_score,
    expected_calibration_error,
)

# DEPRECATED: depende de 'inversion.models.benchmark_metrics', retirado del
# árbol. El import está guardado para que el módulo siga importándose; solo lo
# usa evaluate_calibration(), que falla con RuntimeError si falta.
_BENCHMARK_METRICS_IMPORT_ERROR: ImportError | None
try:
    from inversion.models.benchmark_metrics import (
        classwise_ece_1x2,
        logloss_1x2,
    )

    _BENCHMARK_METRICS_IMPORT_ERROR = None
except ImportError as _exc:  # pragma: no cover - el módulo ya no existe en el árbol
    _BENCHMARK_METRICS_IMPORT_ERROR = _exc

try:
    from sklearn.isotonic import IsotonicRegression

    class IsotonicCalibrator:
        """Wrapper mínimo para IsotonicRegression de sklearn."""

        def __init__(self) -> None:
            self._iso: Optional[IsotonicRegression] = None

        def fit(self, p_raw: np.ndarray, y_true: np.ndarray) -> "IsotonicCalibrator":
            self._iso = IsotonicRegression(out_of_bounds="clip")
            self._iso.fit(p_raw, y_true)
            return self

        def predict(self, p_raw: np.ndarray) -> np.ndarray:
            if self._iso is None:
                raise RuntimeError("IsotonicCalibrator: llamar a fit() primero.")
            pred: np.ndarray = self._iso.predict(p_raw)
            return pred

except ImportError:  # pragma: no cover

    class IsotonicCalibrator:  # type: ignore[no-redef]  # fallback sin sklearn
        def __init__(self) -> None:
            pass

        def fit(self, p_raw: np.ndarray, y_true: np.ndarray) -> "IsotonicCalibrator":
            return self

        def predict(self, p_raw: np.ndarray) -> np.ndarray:
            return p_raw.copy()


# ── Calibradores y jerarquías ──────────────────────────────────────────────────

CalibratorLike = PlattCalibrator | IsotonicCalibrator | SegmentedIsotonicCalibrator

CALIBRATORS: dict[str, Callable[[], CalibratorLike]] = {
    "platt": lambda: PlattCalibrator(),
    "isotonic": lambda: IsotonicCalibrator(),
    "segmented": lambda: SegmentedIsotonicCalibrator(min_samples=30),
}

HIERARCHY_LEVELS: list[str] = ["global", "sector", "season"]


# ── Dataclasses ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class CalibrationResult:
    """Resultado de un calibrador en un fold."""

    calibrator: str
    hierarchy: str
    brier: float
    logloss: float
    ece: float
    n: int


@dataclass(frozen=True)
class HierarchySelection:
    """Resultado de la selección de calibración jerárquica."""

    calibrator: str
    hierarchy: str
    win_rate: float
    brier_mean: float
    brier_ci_lo: float
    brier_ci_hi: float
    reproducibility: str
    n_folds: int
    all_results: list[dict[str, Any]]


@dataclass(frozen=True)
class FoldCalibration:
    """Calibración completa para un fold: raw vs calibrada."""

    test_season: str
    raw_brier: float
    best_calibrator: str
    best_hierarchy: str
    best_brier: float
    delta_brier: float  # raw - best (positivo = mejora)


# ── Helpers de ajuste por nivel ────────────────────────────────────────────────

def _make_group_key(groups: Any, group_col: Any) -> str:
    """Convierte un grupo de groupby en string."""
    if isinstance(groups, tuple):
        return "_".join(str(g) for g in groups)
    return str(groups)


def _group_mask(df: pd.DataFrame, group_col: str | list[Any], key: str) -> pd.Series:
    """Devuelve un mask booleano para las filas que coinciden con `key`."""
    if isinstance(group_col, list):
        return (df[group_col[0]].astype(str) + "_" + df[group_col[1]].astype(str)) == key
    return df[group_col].astype(str) == key


def _fit_at_level(
    calibrator: CalibratorLike,
    train_probs: np.ndarray,
    train_y: np.ndarray,
    hierarchy_level: str,
    df: pd.DataFrame,
) -> tuple[np.ndarray, str]:
    """Ajusta un calibrador en el nivel jerárquico indicado.

    - **global**: calibra con TODOS los datos de ``train``.
    - **sector**: si ``df`` tiene columna ``sector_col``, calibra por liga.
    - **season**: calibra por liga + season.

    Devuelve ``(probs_calibradas, group_tag)`` donde ``group_tag`` es la
    etiqueta del primer grupo encontrado (para ``predict_at_level``).
    """
    train_probs = np.asarray(train_probs, dtype=float)
    train_y = np.asarray(train_y, dtype=float)

    if hierarchy_level == "global":
        calibrator.fit(train_probs, train_y)
        return calibrator.predict(train_probs), "global"

    # sector / season: ajustar por grupos
    if hierarchy_level == "sector":
        group_col: list[Any] | str = "sector_col"
    else:
        group_col = ["sector_col", "season"]

    if isinstance(group_col, str) and group_col not in df.columns:
        calibrator.fit(train_probs, train_y)
        return calibrator.predict(train_probs), "global"

    # Ajustar un calibrador por grupo y devolver predicciones por grupo
    group_tags: dict[str, CalibratorLike] = {}
    first_key: Optional[str] = None

    for groups, grp_df in df.groupby(group_col):
        key = _make_group_key(groups, group_col)
        cp_cal = type(calibrator)()

        # Índices de este grupo dentro del DataFrame
        grp_idx = grp_df.index.to_numpy()
        row_mask = df.index.isin(grp_idx)
        local_indices = np.where(row_mask)[0]

        if len(local_indices) > 0:
            cp_cal.fit(train_probs[local_indices], train_y[local_indices])
            group_tags[key] = cp_cal
            if first_key is None:
                first_key = key

    # Predicción para cada fila según su grupo
    preds = np.empty(len(train_probs), dtype=float)
    for key, cal in group_tags.items():
        mask = _group_mask(df, group_col, key)
        if mask.any():
            preds[mask] = cal.predict(train_probs[mask])

    # Fallback: filas sin grupo → calibrador global
    if (preds == 0).any() and first_key is not None:
        global_cal = type(calibrator)()
        global_cal.fit(train_probs, train_y)
        zero_mask = preds == 0
        preds[zero_mask] = global_cal.predict(train_probs[zero_mask])

    return preds, first_key or "global"


def _predict_at_level(
    calibrator: CalibratorLike,
    test_probs: np.ndarray,
    hierarchy_level: str,
    test_df: pd.DataFrame,
    group_tags: dict[str, CalibratorLike],
    group_tag: str,
) -> np.ndarray:
    """Predice con el calibrador ajustado en el nivel jerárquico.

    Para **global** usa ``calibrator.predict`` directamente.
    Para **sector/season** busca el calibrador del grupo correspondiente a cada
    fila de ``test_df``.
    """
    test_probs = np.asarray(test_probs, dtype=float)

    if hierarchy_level == "global":
        return calibrator.predict(test_probs)

    if hierarchy_level == "sector":
        group_col: list[Any] | str = "sector_col"
    else:
        group_col = ["sector_col", "season"]

    preds = np.empty(len(test_probs), dtype=float)
    default_cal = group_tags.get(group_tag) if group_tags else None

    for key, cal in group_tags.items():
        try:
            mask = _group_mask(test_df, group_col, key)
            if mask.any():
                preds[mask] = cal.predict(test_probs[mask])
        except (KeyError, TypeError):
            pass

    # Fallback para filas sin grupo conocido
    if np.any(preds == 0) and default_cal is not None:
        preds[preds == 0] = default_cal.predict(test_probs[preds == 0])

    return preds


# ── Función principal: nested walk-forward ─────────────────────────────────────

def nested_walk_forward(
    df: pd.DataFrame,
    *,
    min_train_seasons: int = 3,
    n_bootstrap: int = 100,
) -> HierarchySelection:
    """Nested walk-forward para evaluar calibración jerárquica.

    Outer loop: walk-forward por temporada (misma función ``season_folds`` de
    ``inversion.calibration.compare_goal_models``, módulo ya retirado).

    Inner loop: para cada fold, probar todos los calibradores en todos los
    niveles jerárquicos, seleccionar el mejor por Brier en el fold de test.

    Los intervalos de confianza se calculan con bootstrap sobre los folds.

    Args:
        df: DataFrame con columnas ``season``, ``sector_col``,
            ``prob_home``, ``prob_draw``, ``prob_away``, ``goals_home``,
            ``goals_away``.
        min_train_seasons: mínimo de temporadas para el train walk-forward.
        n_bootstrap: repeticiones de bootstrap para IC95.

    Returns:
        ``HierarchySelection`` con el calibrador/jerarquía ganador.

    Raises:
        RuntimeError: si falta el módulo retirado
            ``inversion.calibration.compare_goal_models``
            (``season_folds``/``outcome_index``).
    """
    try:
        from inversion.calibration.compare_goal_models import outcome_index, season_folds
    except ImportError as exc:
        raise RuntimeError(
            "nested_walk_forward está DEPRECATED y requiere el módulo retirado "
            "'inversion.calibration.compare_goal_models' (season_folds/outcome_index) "
            f"(import falló: {exc})."
        ) from exc

    folds = season_folds(df, min_train_seasons=min_train_seasons)
    if len(folds) == 0:
        return HierarchySelection(
            calibrator="platt",
            hierarchy="global",
            win_rate=0.0,
            brier_mean=float("nan"),
            brier_ci_lo=float("nan"),
            brier_ci_hi=float("nan"),
            reproducibility="low",
            n_folds=0,
            all_results=[],
        )

    # Para cada fold, evaluar todas las combinaciones calibrador×jerarquía
    # fold_results[i][cal_name][hierarchy] = brier
    fold_results: list[dict[str, dict[str, float]]] = []

    for fold in folds:
        train = fold.train
        test = fold.test

        # Calibrar prob_home contra binary outcome (home=1, other=0)
        train_probs = train["prob_home"].to_numpy(dtype=float)
        test_probs = test["prob_home"].to_numpy(dtype=float)
        train_y = (outcome_index(train) == 0).astype(float)
        test_y = (outcome_index(test) == 0).astype(float)

        cal_name_results: dict[str, dict[str, float]] = {}

        for cal_name, cal_factory in CALIBRATORS.items():
            hier_briers: dict[str, float] = {}

            for hierarchy in HIERARCHY_LEVELS:
                cal = cal_factory()
                cal_preds, group_tag = _fit_at_level(
                    cal, train_probs, train_y, hierarchy, train
                )

                if hierarchy == "global":
                    test_calibrated = cal.predict(test_probs)
                else:
                    # Reconstruir group_tags para predict
                    group_tags: dict[str, CalibratorLike] = {}
                    if hierarchy == "sector":
                        group_col: list[Any] | str = "sector_col"
                    else:
                        group_col = ["sector_col", "season"]

                    for groups, grp_df in train.groupby(group_col):
                        key = _make_group_key(groups, group_col)
                        cp_cal = type(cal)()
                        grp_idx = grp_df.index.to_numpy()
                        row_mask = train.index.isin(grp_idx)
                        local_indices = np.where(row_mask)[0]
                        if len(local_indices) > 0:
                            cp_cal.fit(train_probs[local_indices], train_y[local_indices])
                            group_tags[key] = cp_cal

                    test_calibrated = _predict_at_level(
                        cal, test_probs, hierarchy, test, group_tags, group_tag
                    )

                brier = float(brier_score(test_y, test_calibrated))
                hier_briers[hierarchy] = brier

            cal_name_results[cal_name] = hier_briers

        fold_results.append(cal_name_results)

    # --- Determinar ganador: combinación que más folds ganó ---
    total_folds = len(fold_results)

    # Contar cuántas veces ganó cada combinación específica
    combo_wins: dict[str, int] = {}
    combo_briers: dict[str, list[float]] = {}

    for cal_name in CALIBRATORS:
        for hierarchy in HIERARCHY_LEVELS:
            combo_briers[f"{cal_name}__{hierarchy}"] = []

    for fold_best in fold_results:
        # Encontrar la mejor combinación de este fold
        best_comb = None
        best_brier = float("inf")
        for cal_name, hier_dict in fold_best.items():
            for hierarchy, brier in hier_dict.items():
                if brier < best_brier:
                    best_brier = brier
                    best_comb = f"{cal_name}__{hierarchy}"

        if best_comb:
            combo_wins[best_comb] = combo_wins.get(best_comb, 0) + 1
            combo_briers[best_comb].append(best_brier)

    # Ganador = mayor win_rate, desempate: menor Brier promedio
    def _win_rate(combo: str) -> tuple[float, float]:
        return (
            combo_wins.get(combo, 0) / total_folds,
            float(-np.mean(combo_briers[combo])) if combo_briers[combo] else 0.0,
        )

    best_combo = max(combo_wins.keys(), key=_win_rate)
    best_cal, best_hierarchy = best_combo.split("__", 1)

    win_rate = combo_wins[best_combo] / total_folds

    # Brier promedio de la combinación ganadora
    brier_mean = float(np.mean(combo_briers[best_combo]))

    # Bootstrap IC95
    rng = random.Random(42)
    bootstrap_briers: list[float] = []
    for _ in range(n_bootstrap):
        resampled = [
            fold_best[best_cal][best_hierarchy]
            for fold_best in rng.choices(fold_results, k=total_folds)
        ]
        bootstrap_briers.append(float(np.mean(resampled)))

    bootstrap_briers.sort()
    ci_lo = float(bootstrap_briers[int(0.025 * n_bootstrap)])
    ci_hi = float(bootstrap_briers[int(0.975 * n_bootstrap)])

    # Reproducibilidad
    if win_rate >= 0.7:
        reproducibility = "high"
    elif win_rate >= 0.5:
        reproducibility = "medium"
    else:
        reproducibility = "low"

    # Construir all_results
    all_results: list[dict[str, Any]] = []
    for fold_best in fold_results:
        fold_dict: dict[str, Any] = {}
        for cal_name, hier_dict in fold_best.items():
            for hierarchy, brier in hier_dict.items():
                key = f"{cal_name}__{hierarchy}"
                fold_dict[key] = brier
        all_results.append(fold_dict)

    return HierarchySelection(
        calibrator=best_cal,
        hierarchy=best_hierarchy,
        win_rate=round(win_rate, 4),
        brier_mean=round(brier_mean, 6),
        brier_ci_lo=round(ci_lo, 6),
        brier_ci_hi=round(ci_hi, 6),
        reproducibility=reproducibility,
        n_folds=total_folds,
        all_results=all_results,
    )


# ── Evaluación de un calibrador específico ────────────────────────────────────

def evaluate_calibration(
    df: pd.DataFrame,
    *,
    calibrator: str = "platt",
    hierarchy: str = "global",
) -> dict[str, Any]:
    """Evalúa un calibrador específico en un nivel jerárquico dado.

    Usa walk-forward simple (no nested): prueba un solo calibrador en un nivel
    jerárquico.

    Args:
        df: DataFrame con las columnas necesarias (season, sector_col,
            prob_home, prob_draw, prob_away, goals_home, goals_away).
        calibrator: nombre en ``CALIBRATORS`` (platt, isotonic, segmented).
        hierarchy: nivel jerárquico (global, sector, season).

    Returns:
        Dict con ``brier``, ``logloss``, ``ece``, ``n_folds`` y ``folds``
        (lista de dicts con métricas por fold).

    Raises:
        RuntimeError: si faltan los módulos retirados
            ``inversion.calibration.compare_goal_models``
            (``season_folds``/``outcome_index``) o
            ``inversion.models.benchmark_metrics`` (``logloss_1x2``,
            ``classwise_ece_1x2``).
    """
    if _BENCHMARK_METRICS_IMPORT_ERROR is not None:
        raise RuntimeError(
            "evaluate_calibration está DEPRECATED y requiere el módulo retirado "
            "'inversion.models.benchmark_metrics' (logloss_1x2/classwise_ece_1x2) "
            f"(import falló: {_BENCHMARK_METRICS_IMPORT_ERROR})."
        )
    try:
        from inversion.calibration.compare_goal_models import outcome_index, season_folds
    except ImportError as exc:
        raise RuntimeError(
            "evaluate_calibration está DEPRECATED y requiere el módulo retirado "
            "'inversion.calibration.compare_goal_models' (season_folds/outcome_index) "
            f"(import falló: {exc})."
        ) from exc

    if calibrator not in CALIBRATORS:
        raise ValueError(
            f"calibrator desconocido: {calibrator}. Elegir de: {list(CALIBRATORS)}"
        )
    if hierarchy not in HIERARCHY_LEVELS:
        raise ValueError(
            f"hierarchy desconocida: {hierarchy}. Elegir de: {HIERARCHY_LEVELS}"
        )

    folds = season_folds(df, min_train_seasons=3)
    if len(folds) == 0:
        return {
            "brier": float("nan"),
            "logloss": float("nan"),
            "ece": float("nan"),
            "n_folds": 0,
            "folds": [],
        }

    cal = CALIBRATORS[calibrator]()
    fold_metrics: list[dict[str, float]] = []
    all_cal_probs: list[np.ndarray] = []
    all_test_y: list[np.ndarray] = []

    for fold in folds:
        train = fold.train
        test = fold.test

        # Calibrar prob_home contra binary outcome (home=1, other=0)
        train_probs = train["prob_home"].to_numpy(dtype=float)
        test_probs = test["prob_home"].to_numpy(dtype=float)
        train_y = (outcome_index(train) == 0).astype(float)
        test_y = (outcome_index(test) == 0).astype(float)

        if hierarchy == "global":
            cal.fit(train_probs, train_y)
            test_calibrated = cal.predict(test_probs)
        else:
            if hierarchy == "sector":
                group_col: list[Any] | str = "sector_col"
            else:
                group_col = ["sector_col", "season"]

            group_tags: dict[str, CalibratorLike] = {}
            for groups, grp_df in train.groupby(group_col):
                key = _make_group_key(groups, group_col)
                cp_cal = type(cal)()
                grp_idx = grp_df.index.to_numpy()
                row_mask = train.index.isin(grp_idx)
                local_indices = np.where(row_mask)[0]
                if len(local_indices) > 0:
                    cp_cal.fit(train_probs[local_indices], train_y[local_indices])
                    group_tags[key] = cp_cal

            first_key = list(group_tags.keys())[0] if group_tags else "global"
            test_calibrated = _predict_at_level(
                cal, test_probs, hierarchy, test, group_tags, first_key
            )

        brier = float(brier_score(test_y, test_calibrated))

        # Para logloss y ECE necesitamos probs 1X2:
        # [cal_home, (1-cal_home)/2, (1-cal_home)/2]
        probs_1x2 = np.column_stack([
            test_calibrated,
            (1 - test_calibrated) * 0.5,
            (1 - test_calibrated) * 0.5,
        ])
        logloss = float(logloss_1x2(probs_1x2, outcome_index(test)))
        ece = float(classwise_ece_1x2(probs_1x2, outcome_index(test)))

        fold_metrics.append({
            "test_season": fold.test_season,
            "brier": brier,
            "logloss": logloss,
            "ece": ece,
            "n": len(test_y),
        })

        all_cal_probs.append(test_calibrated)
        all_test_y.append(test_y)

    all_probs = np.concatenate(all_cal_probs)
    all_y = np.concatenate(all_test_y)

    # Aggregate metrics from pooled data
    probs_1x2_all = np.column_stack([
        all_probs,
        (1 - all_probs) * 0.5,
        (1 - all_probs) * 0.5,
    ])
    all_3class_y = outcome_index(pd.DataFrame({
        "goals_home": all_y,
        "goals_away": 1 - all_y,
    }))

    return {
        "brier": float(brier_score(all_y, all_probs)),
        "logloss": float(logloss_1x2(probs_1x2_all, all_3class_y)),
        "ece": float(classwise_ece_1x2(probs_1x2_all, all_3class_y)),
        "n_folds": len(folds),
        "folds": fold_metrics,
    }
