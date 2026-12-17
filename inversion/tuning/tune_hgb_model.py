"""
tuning/tune_hgb_model.py — Optimización de hiperparámetros para HistGradientBoosting (HGB) con Optuna.

Ejecutar con:
    .venv/bin/python inversion/tuning/tune_hgb_model.py

Qué hace:
    1. Por cada ticker con features, ejecuta Optuna para HistGradientBoostingClassifier.
    2. Busca en el espacio: max_iter, max_depth, learning_rate, min_samples_leaf, l2_regularization.
    3. Objetivo: media de AUC sobre walk-forward expanding-window (mismo protocolo que RF).
    4. Guarda best_params en models/artifacts/best_params_hgb_<TICKER>.json.
"""

from __future__ import annotations

import json
import warnings
from typing import Any

import pandas as pd

from inversion.data.make_dataset import TARGET_HORIZON_DAYS
from inversion.models.train_model import available_feature_cols
from inversion.utils import paths

warnings.filterwarnings("ignore")

# Optuna es un extra OPCIONAL ([project.optional-dependencies] optuna): el
# import va guardado para que el módulo se pueda importar sin él. Las funciones
# de tuning lanzan RuntimeError con la instrucción de instalación.
_OPTUNA_IMPORT_ERROR: ImportError | None
try:
    import optuna

    _OPTUNA_IMPORT_ERROR = None
except ImportError as _exc:  # pragma: no cover - depende del entorno
    _OPTUNA_IMPORT_ERROR = _exc
else:
    optuna.logging.set_verbosity(optuna.logging.WARNING)


def _require_optuna() -> None:
    """Falla con la instrucción de instalación si falta el extra opcional ``optuna``."""
    if _OPTUNA_IMPORT_ERROR is not None:
        raise RuntimeError(
            "tune_hgb_model requiere Optuna, un extra opcional del proyecto "
            f"(import falló: {_OPTUNA_IMPORT_ERROR}). Instálalo con: uv sync --extra optuna"
        )

OPTUNA_TRIALS = 30
RANDOM_STATE = 42

# Walk-forward settings (misma política que tune_model.py)
WF_FOLDS = 3
WF_START_FRAC = 0.60
WF_MIN_TRAIN = 100
WF_MIN_TEST = 15
# Purga entre train y validación: el target usa close[t+5] (TARGET_HORIZON_DAYS).
WF_PURGE = TARGET_HORIZON_DAYS


def _load_ticker_full(ticker: str) -> tuple[pd.DataFrame, pd.Series]:
    """Carga features_<T> completas (X, y) con las columnas disponibles."""
    csv = paths.INTERIM_DATA_DIR / f"features_{ticker}_ml_ready.csv"
    if not csv.exists():
        raise FileNotFoundError(f"No hay features para '{ticker}': {csv}. Ejecuta make features.")
    df = pd.read_csv(csv).dropna(subset=["target"]).reset_index(drop=True)
    feature_cols = available_feature_cols(df)
    df = df.dropna(subset=feature_cols)
    return df[feature_cols], df["target"]


def _walk_forward_folds(
    n: int,
    n_folds: int = WF_FOLDS,
    start_frac: float = WF_START_FRAC,
    min_train: int = WF_MIN_TRAIN,
    min_test: int = WF_MIN_TEST,
    purge: int = WF_PURGE,
) -> list[tuple[int, int]]:
    """Fronteras (train_end, test_end) de folds expanding-window.

    La validación de cada fold es [train_end + purge, test_end): `purge` filas
    de hueco para que ninguna etiqueta de train mire dentro de validación.
    """
    start = int(n * start_frac)
    fold_size = max((n - start) // n_folds, 1)
    folds = []
    for k in range(n_folds):
        train_end = start + k * fold_size
        test_end = start + (k + 1) * fold_size if k < n_folds - 1 else n
        if train_end >= min_train and (test_end - train_end - purge) >= min_test:
            folds.append((train_end, test_end))
    return folds


def tune_hgb_ticker(ticker: str, n_trials: int = OPTUNA_TRIALS, n_folds: int = WF_FOLDS) -> dict[str, Any]:
    """Optimiza los hiperparámetros de HGB para un ticker y guarda best_params_hgb_<T>.json.

    Espacio de búsqueda:
      - max_iter:        [10, 500]
      - max_depth:       [1, 10]
      - learning_rate:   [0.01, 0.5]
      - min_samples_leaf:[1, 100]
      - l2_regularization:[0.01, 10]

    Objetivo: walk-forward mean AUC (mismo protocolo que RF tuning).

    Raises:
        RuntimeError: si falta el extra opcional ``optuna``.
    """
    _require_optuna()
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.metrics import roc_auc_score

    X, y = _load_ticker_full(ticker)
    folds = _walk_forward_folds(len(X), n_folds=n_folds)
    if not folds:
        raise ValueError(f"'{ticker}': dataset demasiado corto ({len(X)} filas) para walk-forward.")

    def objective(trial: optuna.Trial) -> float:
        model_tpl = dict(
            max_iter=trial.suggest_int("max_iter", 10, 500, step=10),
            max_depth=trial.suggest_int("max_depth", 1, 10),
            learning_rate=trial.suggest_float("learning_rate", 0.01, 0.5, log=True),
            min_samples_leaf=trial.suggest_int("min_samples_leaf", 1, 100),
            l2_regularization=trial.suggest_float("l2_regularization", 0.01, 10, log=True),
            random_state=RANDOM_STATE,
            class_weight="balanced",
            max_leaf_nodes=None,  # None permite max_depth como limitante
        )
        scores = []
        for train_end, test_end in folds:
            test_start = train_end + WF_PURGE
            model = HistGradientBoostingClassifier(**model_tpl)
            model.fit(X.iloc[:train_end], y.iloc[:train_end])
            proba = model.predict_proba(X.iloc[test_start:test_end])[:, 1]
            scores.append(roc_auc_score(y.iloc[test_start:test_end], proba))
        return float(sum(scores) / len(scores))

    study = optuna.create_study(
        direction="maximize",
        sampler=optuna.samplers.TPESampler(seed=RANDOM_STATE),
    )
    study.optimize(objective, n_trials=n_trials)

    best = study.best_params
    path = paths.ARTIFACTS_DIR / f"best_params_hgb_{ticker}.json"
    path.write_text(
        json.dumps(
            {"ticker": ticker, "best_value": round(study.best_value, 4), "objective": "wf_mean_auc", "params": best},
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"   ✔ {ticker} HGB: wf_auc={study.best_value:.4f} params={best} → {path.name}")
    return best


def tune_all_hgb(n_trials: int = OPTUNA_TRIALS) -> None:
    """Optimiza HGB para todos los tickers con features y escribe tuning_hgb_results.csv."""
    _require_optuna()
    rows = []
    for csv_path in sorted(paths.INTERIM_DATA_DIR.glob("features_*_ml_ready.csv")):
        ticker = csv_path.name.split("_")[1]
        try:
            best = tune_hgb_ticker(ticker, n_trials=n_trials)
            rows.append({"ticker": ticker, **best})
        except Exception as exc:
            print(f"   ✘ {ticker}: {exc}")

    if rows:
        df = pd.DataFrame(rows)
        out = paths.REPORTS_DIR / "tuning_hgb_results.csv"
        df.to_csv(out, index=False)
        print(f"\n  Resumen HGB → {out}")
        print(df.to_string(index=False))


def load_best_hgb_params(ticker: str) -> dict[str, Any] | None:
    """Carga los mejores params de HGB para un ticker, o None si no existen."""
    path = paths.ARTIFACTS_DIR / f"best_params_hgb_{ticker}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    params = data.get("params")
    return dict(params) if isinstance(params, dict) else None


if __name__ == "__main__":
    tune_all_hgb()
