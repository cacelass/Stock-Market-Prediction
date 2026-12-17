# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
ElasticNet feature selection con validacion temporal (TimeSeriesSplit).

Objetivo: identificar el subconjeto optimo de features que maximiza el
rendimiento OOS (Brier Score) minimizando la dimensionalidad.

Metodo:
  1. TimeSeriesSplit (5 folds) sobre datos ordenados por fecha
  2. ElasticNet (L1+L2) con alpha tuneado por GridSearch temporal
  3. Features con coeficiente != 0 se consideran seleccionadas
  4. Comparacion: baseline (todas las features) vs seleccionadas

Uso:
    from inversion.features.elasticnet_selector import (
        ElasticNetSelector, run_elasticnet_audit
    )

    # Modo rapido (demo)
    selected = run_elasticnet_audit("laliga", quick=True)

    # Modo completo (produccion)
    selector = ElasticNetSelector("laliga", n_splits=5)
    selected_features = selector.fit_transform(X, y)
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional, Any
import numpy as np
import pandas as pd
from sklearn.linear_model import ElasticNet, LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

DEFAULT_ALPHA = 0.1          # Regularizacion base elasticnet
L1_RATIO = 0.5              # Mix L1/L2 (0.5 = 50% L1, 50% L2)
N_SPLITS = 5                 # Folds temporales
MIN_FEATURES = 15            # Minimo de features seleccionadas
MAX_FEATURES = 80            # Maximo de features seleccionadas
QUICK_THRESHOLD = 1000       # Usar quick mode si n_samples > este valor


# ---------------------------------------------------------------------------
# Carga de datos
# ---------------------------------------------------------------------------

def load_features_for_selection(
    league: str = "laliga",
    min_samples: int = 500,
) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """
    Carga features de un parquet o combina CSVs raw.

    Returns:
        X: DataFrame de features
        y: Series de target (0=Draw, 1=Home, 2=Away)
        feature_cols: lista de columnas de features
    """
    from inversion.utils.paths import DATA_PROCESSED

    pq = DATA_PROCESSED / f"matches_{league}_features.parquet"

    if pq.exists():
        logger.info("Cargando %s", pq)
        df = pd.read_parquet(pq)
    else:
        # Fallback: combinar CSVs raw
        from inversion.features.build_features import build_features
        raw_files = sorted(Path("data/raw").glob(f"{league}_*_fdco.csv"))
        if not raw_files:
            raise FileNotFoundError(f"No se encontraron datos para {league}")

        logger.info("Combinando %d CSVs para %s", len(raw_files), league)
        dfs = [pd.read_csv(f, low_memory=False) for f in raw_files[:5]]
        combined = pd.concat(dfs, ignore_index=True)
        combined = build_features(combined, include_h2h=False)
        df = combined

    # Identificar columnas de features
    f_cols = [c for c in df.columns if c.startswith("f_") and c not in ("f_dominance_asymmetry",)]

    # Target: result (H=1, D=0, A=2)
    if "result" not in df.columns:
        raise ValueError("Se necesita columna 'result' (H/D/A) para entrenar")

    y = df["result"].map({"D": 0, "H": 1, "A": 2})

    # Eliminar filas con target NaN
    valid = y.notna()
    X = df.loc[valid, f_cols].copy()
    y = y.loc[valid]

    # Imputar NaN con mediana (LightGBM lo hace nativamente)
    from inversion.features.feature_selector import impute_features

    # Primero eliminar columnas 100% NaN
    null_rates = X.isnull().mean()
    cols_to_keep = null_rates[null_rates < 1.0].index.tolist()
    if len(cols_to_keep) < len(X.columns):
        logger.info("Eliminando %d columnas 100%% NaN", len(X.columns) - len(cols_to_keep))
        X = X[cols_to_keep]
        # Remover de f_cols las eliminadas
        f_cols = [c for c in f_cols if c in cols_to_keep]

    X = impute_features(X, X.columns.tolist(), strategy="median")

    # Segunda pasada: eliminar columnas que quedaron con NaN despues de imputar
    still_nan = X.isnull().any()
    if still_nan.any():
        logger.warning("%d columnas siguen con NaN despues de imputar: %s",
                       still_nan.sum(), still_nan[still_nan].index.tolist()[:10])
        X = X.dropna(axis=1)
        f_cols = [c for c in f_cols if c in X.columns]

    # Ordenar por fecha si disponible
    if "date" in df.columns:
        idx = df.loc[valid, "date"].sort_values().index
        X = X.loc[idx]
        y = y.loc[idx]

    if len(X) < min_samples:
        logger.warning(
            "Solo %d samples para %s (min=%d). Puede haber sobreajuste.",
            len(X), league, min_samples
        )

    logger.info("Features: %d | Samples: %d | Classes: %s",
                len(f_cols), len(X), dict(y.value_counts()))

    return X, y, f_cols


# ---------------------------------------------------------------------------
# Selector ElasticNet con TimeSeriesSplit
# ---------------------------------------------------------------------------

class ElasticNetSelector:
    """
    Seleccion de features con ElasticNet y validacion temporal.

    Cada fold entrena ElasticNet con TimeSeriesSplit y las features
    seleccionadas son las que tienen coeficiente no nulo en TODOS los folds.

    Parameters:
        league: nombre de la liga para logging
        n_splits: numero de folds temporales (default 5)
        alpha: fuerza de regularizacion (default 0.1)
        l1_ratio: mezcla L1/L2 (0.5 = equal)
        min_features: minimo de features a seleccionar
        max_features: maximo de features a seleccionar
    """

    def __init__(
        self,
        league: str = "laliga",
        n_splits: int = N_SPLITS,
        alpha: float = DEFAULT_ALPHA,
        l1_ratio: float = L1_RATIO,
        min_features: int = MIN_FEATURES,
        max_features: int = MAX_FEATURES,
    ):
        self.league = league
        self.n_splits = n_splits
        self.alpha = alpha
        self.l1_ratio = l1_ratio
        self.min_features = min_features
        self.max_features = max_features

        self.selected_features_: Optional[list[str]] = None
        self.coefs_: Optional[dict[str, np.ndarray]] = None
        self.selection_counts_: Optional[dict[str, int]] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "ElasticNetSelector":
        """
        Entrena ElasticNet con TimeSeriesSplit y selecciona features.

        Una feature se selecciona si tiene coeficiente != 0 en >= 80%
        de los folds (consistencia temporal).
        """
        logger.info(
            "ElasticNet selector: %d samples, %d features, %d folds",
            len(X), len(X.columns), self.n_splits
        )

        # TimeSeriesSplit para evitar leakage temporal
        tscv = TimeSeriesSplit(n_splits=self.n_splits)

        # Escalado + ElasticNet por fold
        scaler = StandardScaler()
        coefs_per_fold: dict[str, list[float]] = {}

        for i, (train_idx, val_idx) in enumerate(tscv.split(X)):
            X_train = X.iloc[train_idx]
            y_train = y.iloc[train_idx]

            # Escalar
            X_train_scaled = scaler.fit_transform(X_train)

            # Entrenar ElasticNet
            model = ElasticNet(
                alpha=self.alpha,
                l1_ratio=self.l1_ratio,
                max_iter=5000,
                random_state=42,
                selection="random",  # Mas estable con datos grandes
            )
            model.fit(X_train_scaled, y_train)

            # Guardar coeficientes
            for j, col in enumerate(X.columns):
                if col not in coefs_per_fold:
                    coefs_per_fold[col] = []
                coefs_per_fold[col].append(float(model.coef_[j]))

            logger.info(
                "Fold %d/%d: train=%d, val=%d, non_zero=%d",
                i + 1, self.n_splits, len(train_idx), len(val_idx),
                np.count_nonzero(model.coef_)
            )

        # Analizar seleccion por fold
        self.coefs_ = {col: np.array(coefs) for col, coefs in coefs_per_fold.items()}

        # Count how many folds each feature was selected in
        self.selection_counts_ = {
            col: sum(1 for c in coefs if abs(c) > 1e-4)
            for col, coefs in coefs_per_fold.items()
        }

        # Seleccionar features consistentes (>= 60% de folds)
        threshold = max(1, self.n_splits * 0.6)  # >= 60% de folds
        selected = [
            col for col, count in self.selection_counts_.items()
            if count >= threshold
        ]

        # Ajustar si hay pocas o muchas features
        if len(selected) < self.min_features:
            # Seleccionar las que mas folds pasaron
            sorted_by_count = sorted(
                self.selection_counts_.items(), key=lambda x: -x[1]
            )
            selected = [col for col, _ in sorted_by_count[:self.min_features]]
            logger.warning(
                "Solo %d features con >=60%% folds. Ampliado a %d.",
                len(selected), self.min_features
            )

        if len(selected) > self.max_features:
            # Mantener solo las que pasaron mas folds
            selected = sorted(
                selected, key=lambda col: -self.selection_counts_[col]
            )[:self.max_features]
            logger.warning(
                "%d features > max (%d). Reducido a %d.",
                len(selected), self.max_features, self.max_features
            )

        self.selected_features_ = selected
        logger.info(
            "ElasticNet selecciono %d features (de %d) con threshold=%.0f%%",
            len(selected), len(X.columns), threshold * 100 / self.n_splits
        )

        return self

    def fit_transform(self, X: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
        """Fit y retorna solo las features seleccionadas."""
        self.fit(X, y)
        return X[self.selected_features_]  # type: ignore

    def get_support(self, indices: bool = False) -> list[str] | list[int]:
        """Retorna indices o nombres de features seleccionadas."""
        if indices:
            all_cols = list(self.coefs_.keys()) if self.coefs_ else []
            return [all_cols.index(f) for f in self.selected_features_]  # type: ignore
        return self.selected_features_ or []  # type: ignore


# ---------------------------------------------------------------------------
# Evaluacion: ElasticNet vs Baseline
# ---------------------------------------------------------------------------

def evaluate_selection(
    X_all: pd.DataFrame,
    y: pd.Series,
    selected_features: list[str],
    league: str = "laliga",
) -> dict[str, Any]:
    """
    Compara rendimiento: todas las features vs elasticnet seleccionadas.

    Usa TimeSeriesSplit y LogisticRegression (clase libre del modelo)
    para evaluar la capacidad predictiva de cada subconjeto.
    """
    from sklearn.model_selection import TimeSeriesSplit
    from sklearn.metrics import accuracy_score, brier_score_loss

    logger.info("Evaluando seleccion para %s...", league)

    tscv = TimeSeriesSplit(n_splits=5)

    results = {
        "all_features": {"accuracy": [], "brier": []},
        "selected_features": {"accuracy": [], "brier": []},
    }

    for fold, (train_idx, val_idx) in enumerate(tscv.split(X_all)):
        # Training
        X_train_all, X_val_all = X_all.iloc[train_idx], X_all.iloc[val_idx]
        X_train_sel = X_all.iloc[train_idx][selected_features]
        X_val_sel = X_all.iloc[val_idx][selected_features]
        y_train = y.iloc[train_idx]
        y_val = y.iloc[val_idx]

        # Escalar
        scaler_all = StandardScaler()
        scaler_sel = StandardScaler()

        X_train_all_s = scaler_all.fit_transform(X_train_all)
        X_val_all_s = scaler_all.transform(X_val_all)
        X_train_sel_s = scaler_sel.fit_transform(X_train_sel)
        X_val_sel_s = scaler_sel.transform(X_val_sel)

        # Entrenar LogisticRegression
        model_all = LogisticRegression(
            max_iter=1000, random_state=42,
        )
        model_sel = LogisticRegression(
            max_iter=1000, random_state=42,
        )

        model_all.fit(X_train_all_s, y_train)
        model_sel.fit(X_train_sel_s, y_train)

        # Evaluar
        pred_all = model_all.predict(X_val_all_s)
        pred_sel = model_sel.predict(X_val_sel_s)

        acc_all = accuracy_score(y_val, pred_all)
        acc_sel = accuracy_score(y_val, pred_sel)

        # Brier score (probabilidades)
        prob_all = model_all.predict_proba(X_val_all_s)
        prob_sel = model_sel.predict_proba(X_val_sel_s)

        # Binariyar para Brier (H vs no-H)
        y_bin = (y_val == 1).astype(int)
        brier_all = brier_score_loss(y_bin, prob_all[:, 1])
        brier_sel = brier_score_loss(y_bin, prob_sel[:, 1])

        results["all_features"]["accuracy"].append(acc_all)
        results["all_features"]["brier"].append(brier_all)
        results["selected_features"]["accuracy"].append(acc_sel)
        results["selected_features"]["brier"].append(brier_sel)

        logger.info(
            "Fold %d: acc_all=%.4f acc_sel=%.4f | brier_all=%.4f brier_sel=%.4f",
            fold + 1, acc_all, acc_sel, brier_all, brier_sel
        )

    # Resumen
    summary = {
        "n_features_all": len(X_all.columns),
        "n_features_selected": len(selected_features),
        "all_features": {
            "mean_accuracy": np.mean(results["all_features"]["accuracy"]),
            "mean_brier": np.mean(results["all_features"]["brier"]),
        },
        "selected_features": {
            "mean_accuracy": np.mean(results["selected_features"]["accuracy"]),
            "mean_brier": np.mean(results["selected_features"]["brier"]),
        },
    }

    # Mejora relativa
    acc_improve = (
        summary["selected_features"]["mean_accuracy"]
        - summary["all_features"]["mean_accuracy"]
    )
    brier_improve = (
        summary["all_features"]["mean_brier"]
        - summary["selected_features"]["mean_brier"]
    )

    summary["accuracy_improvement"] = float(acc_improve)
    summary["brier_improvement"] = float(brier_improve)

    logger.info(
        "\nRESUMEN:\n"
        "  All features:     acc=%.4f  brier=%.4f\n"
        "  Selected (%d):    acc=%.4f  brier=%.4f\n"
        "  Delta acc:        %+0.4f\n"
        "  Delta brier:      %+0.4f\n",
        summary["all_features"]["mean_accuracy"],
        summary["all_features"]["mean_brier"],
        len(selected_features),
        summary["selected_features"]["mean_accuracy"],
        summary["selected_features"]["mean_brier"],
        acc_improve,
        brier_improve,
    )

    return summary


# ---------------------------------------------------------------------------
# Funcion de alto nivel
# ---------------------------------------------------------------------------

def run_elasticnet_audit(
    league: str = "laliga",
    quick: bool = False,
    save_report: bool = True,
) -> list[str]:
    """
    Ejecuta audit completo de ElasticNet feature selection.

    Args:
        league: liga a analizar
        quick: si True, usa menos datos para testing rapido
        save_report: si True, guarda reporte en reports/

    Returns:
        Lista de features seleccionadas
    """
    start_time = time.time()

    # Cargar datos
    X, y, feature_cols = load_features_for_selection(league)

    # Quick mode: subsample si es necesario
    if quick and len(X) > QUICK_THRESHOLD:
        logger.info("Quick mode: subsampling a %d muestras", QUICK_THRESHOLD)
        np.random.seed(42)
        idx = np.random.choice(len(X), QUICK_THRESHOLD, replace=False)
        X = X.iloc[idx]
        y = y.iloc[idx]

    # Entrenar selector
    selector = ElasticNetSelector(league, n_splits=5)
    selector.fit(X, y)
    selected_features = selector.selected_features_

    # Evaluar
    evaluation = evaluate_selection(X, y, selected_features, league)

    # Guardar reporte
    if save_report:
        reports_dir = Path("reports")
        reports_dir.mkdir(parents=True, exist_ok=True)

        report = {
            "league": league,
            "timestamp": pd.Timestamp.now().isoformat(),
            "n_samples": len(X),
            "n_features_all": len(feature_cols),
            "n_features_selected": len(selected_features),
            "selected_features": selected_features,
            "selection_counts": selector.selection_counts_,  # type: ignore
            "evaluation": evaluation,
            "elapsed_seconds": round(time.time() - start_time, 2),
        }

        out_path = reports_dir / f"elasticnet_selection_{league}.json"
        with open(out_path, "w") as f:
            json.dump(report, f, indent=2, default=str)

        logger.info("Reporte guardado: %s", out_path)

    # Console summary
    logger.info("\n" + "=" * 60)
    logger.info("  ELASTICNET FEATURE SELECTION - %s", league)
    logger.info("=" * 60)
    logger.info("  Samples:          %d", len(X))
    logger.info("  Features (all):   %d", len(feature_cols))
    logger.info("  Features (sel):   %d", len(selected_features))
    logger.info("  Elapsed:          %.1fs", time.time() - start_time)
    logger.info("-" * 60)
    logger.info("  ALL features:     acc=%.4f  brier=%.4f",
                evaluation["all_features"]["mean_accuracy"],
                evaluation["all_features"]["mean_brier"])
    logger.info("  SELECTED features: acc=%.4f  brier=%.4f",
                evaluation["selected_features"]["mean_accuracy"],
                evaluation["selected_features"]["mean_brier"])
    logger.info("-" * 60)
    logger.info("  Delta accuracy:   %+0.4f", evaluation["accuracy_improvement"])
    logger.info("  Delta Brier:      %+0.4f", evaluation["brier_improvement"])

    if evaluation["brier_improvement"] > 0.001:
        logger.info("  => SELECTED improves Brier by %.4f", evaluation["brier_improvement"])
    elif evaluation["brier_improvement"] < -0.001:
        logger.info("  => ALL features better by %.4f", -evaluation["brier_improvement"])
    else:
        logger.info("  => NEAR-IDENTICAL (within noise)")
    logger.info("=" * 60)

    return selected_features


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(description="ElasticNet Feature Selection")
    parser.add_argument(
        "league", nargs="?", default="laliga",
        help="Liga a analizar (default: laliga)"
    )
    parser.add_argument(
        "--quick", action="store_true",
        help="Modo rapido con subsampling"
    )
    parser.add_argument(
        "--no-report", action="store_true",
        help="No guardar reporte JSON"
    )

    args = parser.parse_args()

    selected = run_elasticnet_audit(
        args.league,
        quick=args.quick,
        save_report=not args.no_report,
    )

    print(f"\nSelected {len(selected)} features:")
    for f in selected:
        print(f"  - {f}")


if __name__ == "__main__":
    main()
