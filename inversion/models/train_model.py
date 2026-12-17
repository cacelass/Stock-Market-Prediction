from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit

from inversion.features.build_features import fit_and_save_scaler
from inversion.utils import paths

# Features usadas por el modelo — deben coincidir con predict_model.py
# Importadas desde constants.py para romper import circular
# (ver inversion/models/constants.py)
from inversion.models.constants import FEATURE_COLS, SENTIMENT_COLS, available_feature_cols as _available_feature_cols


def available_feature_cols(df: pd.DataFrame) -> list[str]:
    """FEATURE_COLS presentes en el dataset + sentimiento si existe.

    Única fuente de verdad para seleccionar columnas: los datasets pueden traer
    subconjuntos (tests sintéticos, datos antiguos) y un modelo solo consume
    exactamente las columnas con las que fue entrenado. Todos los módulos que
    cargan features (predict, backtest, tuning, drift, shap, api) deben pasar
    por aquí en vez de copiar el filtro.
    """
    return _available_feature_cols(df)


def train_rf_model(
    X_train: Any,
    y_train: Any,
    filename: str | None = None,
    random_state: int = 42,
    params: dict[str, Any] | None = None,
) -> RandomForestClassifier:
    """
    Entrena un RandomForestClassifier y lo guarda en disco.

    Args:
        X_train      : Features de entrenamiento (array o DataFrame).
        y_train      : Target binario (0 = baja, 1 = sube).
        filename     : Nombre de archivo para el modelo (opcional).
        random_state : Semilla para reproducibilidad.
        params       : Hiperparámetros de Optuna (TMPL-003). Si es None, usa
                       los defaults del pipeline (max_depth=5, min_samples_leaf=50).

    Returns:
        Modelo entrenado.
    """
    print(f"      ...Configurando RandomForestClassifier (semilla={random_state})")

    default_params = {
        "n_estimators": 200,
        "max_depth": 5,  # profundidad baja: el mercado tiene poca señal
        "min_samples_leaf": 50,  # no divide con pocos ejemplos → generaliza más
        "max_features": "sqrt",
    }
    hp = {**default_params, **(params or {})}
    if params:
        print(f"      ...usando hiperparámetros de Optuna: {params}")

    model = RandomForestClassifier(
        n_estimators=int(hp["n_estimators"]),
        max_depth=int(hp["max_depth"]),
        min_samples_leaf=int(hp["min_samples_leaf"]),
        max_features=hp["max_features"],
        class_weight="balanced",  # compensa desbalance de clases
        random_state=random_state,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)

    save_path = paths.MODEL_FILE if filename is None else paths.MODELS_DIR / filename
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, save_path)

    return model


def train_calibrated_rf(
    X_train: Any,
    y_train: Any,
    X_val: Any,
    y_val: Any,
    filename: str | None = None,
    random_state: int = 42,
    params: dict[str, Any] | None = None,
) -> CalibratedClassifierCV:
    """Train a RandomForest with isotonic probability calibration.

    Calibration uses temporal folds (``TimeSeriesSplit``) over the
    training block followed, in chronological order, by the validation
    block, so every calibration fold is fitted only on rows that precede
    its test segment. This improves probability estimates without
    changing the decision boundary of the base model.

    Parameters
    ----------
    X_train, y_train : training data (earlier segment)
    X_val, y_val : validation data chronologically after ``X_train``
        (used for calibration; appended after the training block —
        previously this block was passed but ignored)
    filename : optional save path
    random_state : seed
    params : hyperparameters for the base RF (defaults to same as train_rf)

    Returns
    -------
    CalibratedClassifierCV wrapping a RandomForestClassifier
    """
    default_params = {
        "n_estimators": 200,
        "max_depth": 5,
        "min_samples_leaf": 50,
        "max_features": "sqrt",
    }
    hp = {**default_params, **(params or {})}

    base_rf = RandomForestClassifier(
        n_estimators=int(hp["n_estimators"]),
        max_depth=int(hp["max_depth"]),
        min_samples_leaf=int(hp["min_samples_leaf"]),
        max_features=hp["max_features"],
        class_weight="balanced",
        random_state=random_state,
        n_jobs=-1,
    )

    # Temporal calibration: the validation block follows the training
    # block in time (train_ticker(calibrated=True) carves it as the last
    # 20% of the train block), so both are concatenated in that order and
    # calibrated with expanding-window temporal folds. The previous
    # cv=5 used shuffled/stratified folds — future rows leaking into
    # past calibration folds — and ignored X_val/y_val entirely.
    if X_val is None or len(X_val) == 0:
        X_all, y_all = X_train, y_train
    elif isinstance(X_train, pd.DataFrame) and isinstance(X_val, pd.DataFrame):
        X_all = pd.concat([X_train, X_val], ignore_index=True)
        y_all = (
            pd.concat([y_train, y_val], ignore_index=True)
            if isinstance(y_train, pd.Series) and isinstance(y_val, pd.Series)
            else np.concatenate([np.asarray(y_train), np.asarray(y_val)])
        )
    else:
        X_all = np.vstack([np.asarray(X_train), np.asarray(X_val)])
        y_all = np.concatenate([np.asarray(y_train), np.asarray(y_val)])

    # Keep the old 5-fold ensemble size when the data sustain it: a
    # TimeSeriesSplit partitions the series into n_splits + 1 contiguous
    # segments, so require >= 2 rows per segment and reduce n_splits
    # (down to 2) for smaller datasets. Below 6 combined rows even
    # TimeSeriesSplit(2) is not viable — documented fallback: cv=2.
    n_samples = len(y_all)
    n_splits = 5
    while n_splits > 2 and n_samples < 2 * (n_splits + 1):
        n_splits -= 1
    cv: Any = TimeSeriesSplit(n_splits=n_splits) if n_samples >= 2 * (2 + 1) else 2

    calibrated = CalibratedClassifierCV(base_rf, method="isotonic", cv=cv)
    calibrated.fit(X_all, y_all)

    save_path = paths.MODEL_FILE if filename is None else paths.MODELS_DIR / filename
    save_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(calibrated, save_path)

    return calibrated


def evaluate_model(model: Any, X_test: Any, y_test: Any) -> dict[str, Any]:
    """
    Evalúa el modelo con métricas de clasificación.

    Returns:
        dict con accuracy, auc y el classification_report completo.
    """
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    acc = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_proba)
    report = classification_report(y_test, y_pred, target_names=["Baja (0)", "Sube (1)"], zero_division=0)

    return {"accuracy": acc, "auc": auc, "report": report}


def train_ticker(
    ticker: str,
    csv_path: Path,
    random_state: int = 42,
    with_sentiment: bool = True,
    model_suffix: str = "",
    calibrated: bool = False,
) -> dict[str, Any]:
    """Entrena el modelo de un ticker con split temporal honesto y seed fija.

    Primer 80% (orden cronológico) entrena, último 20% evalúa. Sin shuffle,
    sin fuga del futuro. Guarda models/rf_<T><suffix>.pkl (+ scaler_<T><suffix>.pkl)
    y devuelve las métricas. Si with_sentiment=True y el dataset trae columnas
    sentiment_*, se incluyen como features (MODEL-002). model_suffix permite
    guardar el baseline aparte (suffix="_base"). Si calibrated=True, usa
    CalibratedClassifierCV para mejores estimaciones de probabilidad.
    """
    df = pd.read_csv(csv_path, parse_dates=["timestamp"])
    feature_cols = available_feature_cols(df)
    if not with_sentiment:
        feature_cols = [c for c in feature_cols if c not in SENTIMENT_COLS]
    df = df.dropna(subset=[*feature_cols, "target"]).sort_values("timestamp")

    split = int(len(df) * 0.8)
    train, test = df.iloc[:split], df.iloc[split:]

    X_train, y_train = train[feature_cols], train["target"]
    X_test, y_test = test[feature_cols], test["target"]

    scaler = fit_and_save_scaler(X_train, filename=f"scaler_{ticker}{model_suffix}.pkl")
    X_train_s = scaler.transform(X_train)
    X_test_s = scaler.transform(X_test)

    # Import perezoso: evita el ciclo train_model ↔ tuning (tune_model usa FEATURE_COLS).
    from inversion.tuning.tune_model import load_best_params

    if calibrated:
        # Use a portion of training for calibration
        calib_size = int(len(X_train) * 0.8)
        X_tr, y_tr = X_train_s[:calib_size], y_train.iloc[:calib_size]
        X_cal, y_cal = X_train_s[calib_size:], y_train.iloc[calib_size:]

        model = train_calibrated_rf(
            X_tr, y_tr, X_cal, y_cal,
            filename=f"rf_{ticker}{model_suffix}.pkl",
            random_state=random_state,
            params=load_best_params(ticker),
        )
    else:
        model = train_rf_model(
            X_train_s,
            y_train,
            filename=f"rf_{ticker}{model_suffix}.pkl",
            random_state=random_state,
            params=load_best_params(ticker),
        )
    metrics = evaluate_model(model, X_test_s, y_test)
    train_acc = accuracy_score(y_train, model.predict(X_train_s))
    metrics.update(
        {
            "ticker": ticker,
            "n_train": int(len(X_train)),
            "n_test": int(len(X_test)),
            "train_accuracy": float(train_acc),
            "with_sentiment": with_sentiment,
            "calibrated": calibrated,
        }
    )
    return metrics


def train_ensemble_ticker(ticker: str, csv_path: Path, random_state: int = 42) -> dict[str, Any]:
    """Entrena el ensemble de 3 modelos y guarda m\u00e9tricas individuales + conjunto.

    Entrena RF-tech, HGB-tech y RF-sentiment sobre el mismo split, guarda
    ensemble_rf_<T>.pkl, ensemble_hgb_<T>.pkl, ensemble_rf_sent_<T>.pkl,
    scaler_<T>.pkl y ensemble_config_<T>.json.

    Returns
    -------
    dict con ticker, n_train, n_test, y metrics (per-model + ensemble).
    """
    df = pd.read_csv(csv_path, parse_dates=["timestamp"])
    feature_cols = available_feature_cols(df)
    df = df.dropna(subset=[*feature_cols, "target"]).sort_values("timestamp")

    split = int(len(df) * 0.8)
    train_df, test_df = df.iloc[:split], df.iloc[split:]

    X_train = train_df[feature_cols]
    y_train = train_df["target"]
    X_test = test_df[feature_cols]
    y_test = test_df["target"]

    scaler_tech = fit_and_save_scaler(X_train, filename=f"scaler_{ticker}.pkl")
    X_train_s = scaler_tech.transform(X_train)
    X_test_s = scaler_tech.transform(X_test)

    has_sentiment = any(c in df.columns for c in SENTIMENT_COLS)
    scaler_sent: Any = None
    sent_cols: list[str] = []
    if has_sentiment:
        sent_cols = [c for c in SENTIMENT_COLS if c in X_train.columns]
        if sent_cols:
            scaler_sent = fit_and_save_scaler(X_train[sent_cols], filename=f"scaler_sent_{ticker}.pkl")

    # Train models
    from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier

    rf_tech = RandomForestClassifier(
        n_estimators=200, max_depth=5, min_samples_leaf=50, max_features="sqrt",
        class_weight="balanced", random_state=random_state, n_jobs=-1,
    )
    rf_tech.fit(X_train_s, y_train.values)
    save_path_rf = paths.MODELS_DIR / f"ensemble_rf_{ticker}.pkl"
    save_path_rf.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(rf_tech, save_path_rf)

    hgb = HistGradientBoostingClassifier(
        max_iter=100, max_depth=5, learning_rate=0.1,
        random_state=random_state, class_weight="balanced",
    )
    hgb.fit(X_train_s, y_train.values)
    save_path_hgb = paths.MODELS_DIR / f"ensemble_hgb_{ticker}.pkl"
    joblib.dump(hgb, save_path_hgb)

    pr = rf_tech.predict_proba(X_test_s)[:, 1]
    ph = hgb.predict_proba(X_test_s)[:, 1]
    ens_proba_2 = (pr + ph) / 2.0
    ens_pred_2 = (ens_proba_2 >= 0.5).astype(int)
    try:
        ens_auc_2 = float(roc_auc_score(y_test.values, ens_proba_2))
    except Exception:
        ens_auc_2 = 0.0
    ens_acc_2 = float(accuracy_score(y_test.values, ens_pred_2))

    metrics: dict[str, Any] = {
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "rf_tech_auc": float(roc_auc_score(y_test.values, pr)),
        "rf_tech_accuracy": float(accuracy_score(y_test.values, rf_tech.predict(X_test_s))),
        "hgb_auc": float(roc_auc_score(y_test.values, ph)),
        "hgb_accuracy": float(accuracy_score(y_test.values, hgb.predict(X_test_s))),
        "ensemble_auc": ens_auc_2,
        "ensemble_accuracy": ens_acc_2,
    }

    rf_sent = None
    if has_sentiment and sent_cols:
        rf_sent = RandomForestClassifier(
            n_estimators=200, max_depth=5, min_samples_leaf=50, max_features="sqrt",
            class_weight="balanced", random_state=random_state, n_jobs=-1,
        )
        rf_sent.fit(scaler_sent.transform(X_train[sent_cols]), y_train.values)
        save_path_rfs = paths.MODELS_DIR / f"ensemble_rf_sent_{ticker}.pkl"
        joblib.dump(rf_sent, save_path_rfs)

        ps = rf_sent.predict_proba(scaler_sent.transform(X_test[sent_cols]))[:, 1]
        try:
            metrics["rf_sent_auc"] = float(roc_auc_score(y_test.values, ps))
        except Exception:
            metrics["rf_sent_auc"] = 0.0
        metrics["rf_sent_accuracy"] = float(accuracy_score(y_test.values, rf_sent.predict(scaler_sent.transform(X_test[sent_cols]))))

        ens_proba_3 = (pr + ph + ps) / 3.0
        ens_pred_3 = (ens_proba_3 >= 0.5).astype(int)
        try:
            metrics["ensemble_3model_auc"] = float(roc_auc_score(y_test.values, ens_proba_3))
        except Exception:
            metrics["ensemble_3model_auc"] = 0.0
        metrics["ensemble_3model_accuracy"] = float(accuracy_score(y_test.values, ens_pred_3))

    # Save ensemble config
    import json as _json
    config_path = paths.MODELS_DIR / f"ensemble_config_{ticker}.json"
    config: dict[str, Any] = {
        "ticker": ticker,
        "metrics": {k: v for k, v in metrics.items() if k not in ("n_train", "n_test")},
        "model_files": {
            "rf_tech": f"ensemble_rf_{ticker}.pkl",
            "hgb": f"ensemble_hgb_{ticker}.pkl",
        },
    }
    if rf_sent is not None:
        config["model_files"]["rf_sent"] = f"ensemble_rf_sent_{ticker}.pkl"
    with open(config_path, "w") as fh:
        _json.dump(config, fh, indent=2, default=str)

    print(
        f"   \u2714 {ticker}: ensemble_auc={metrics['ensemble_auc']:.3f} "
        f"ensemble_acc={metrics['ensemble_accuracy']:.3f}"
    )
    return metrics


def save_metrics(ticker: str, metrics: dict[str, Any]) -> Path:
    """Persiste las métricas en reports/resultados_<TICKER>.csv."""
    reports_dir = paths.PROJECT_DIR / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / f"resultados_{ticker}.csv"
    pd.DataFrame([{k: v for k, v in metrics.items() if k != "report"}]).to_csv(out, index=False)
    return out


def compare_sentiment(rows: list[dict[str, Any]]) -> Path:
    """Escribe reports/comparacion_sentimiento.csv con baseline vs con-sentimiento.

    El baseline se entrena SIN columnas de sentimiento y se guarda como
    rf_<T>_base.pkl para no pisar el modelo principal (MODEL-002).
    """
    reports_dir = paths.PROJECT_DIR / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    out = reports_dir / "comparacion_sentimiento.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    return out


def main() -> None:
    """Entrena el RandomForest para cada ticker con features y registra métricas.

    Reproducible: seed fija y mismo input → mismo output. Los modelos y las
    métricas viven en models/ y reports/. Cuando hay sentimiento disponible
    (SENT-003), entrena también el baseline sin sentimiento y deja un informe
    comparativo reports/comparacion_sentimiento.csv.
    """
    paths.INTERIM_DATA_DIR.mkdir(parents=True, exist_ok=True)
    ckpts = sorted(paths.INTERIM_DATA_DIR.glob("features_*.csv"))
    if not ckpts:
        print("No hay features en data/interim/. Ejecuta 'make features' primero.")
        return

    comparison: list[dict[str, Any]] = []
    for csv_path in ckpts:
        name = csv_path.name.removeprefix("features_").removesuffix(".csv")
        ticker = name.rsplit("_ml_ready", 1)[0].upper()

        df_probe = pd.read_csv(csv_path, nrows=5)
        has_sentiment = all(c in df_probe.columns for c in SENTIMENT_COLS)

        metrics = train_ticker(ticker, csv_path, with_sentiment=True)
        save_metrics(ticker, metrics)
        print(
            f"   ✔ {ticker}: accuracy={metrics['accuracy']:.3f} auc={metrics['auc']:.3f} "
            f"(n_train={metrics['n_train']}, n_test={metrics['n_test']}) → resultados_{ticker}.csv"
        )

        if has_sentiment:
            base = train_ticker(ticker, csv_path, with_sentiment=False, model_suffix="_base")
            comparison.append(
                {
                    "ticker": ticker,
                    "baseline_accuracy": base["accuracy"],
                    "baseline_auc": base["auc"],
                    "sentiment_accuracy": metrics["accuracy"],
                    "sentiment_auc": metrics["auc"],
                    "delta_accuracy": round(metrics["accuracy"] - base["accuracy"], 4),
                    "delta_auc": round(metrics["auc"] - base["auc"], 4),
                }
            )
            print(f"       ↳ baseline sin sentimiento: accuracy={base['accuracy']:.3f} auc={base['auc']:.3f}")

    if comparison:
        out = compare_sentiment(comparison)
        print(f"   ✔ Comparación baseline vs sentimiento → {out.name}")


if __name__ == "__main__":
    main()
