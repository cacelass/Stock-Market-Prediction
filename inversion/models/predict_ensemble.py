"""Load ensemble models and return averaged predictions.

CLI usage:
    .venv/bin/python inversion/models/predict_ensemble.py --ticker AAPL

If a model file doesn't exist, it is skipped gracefully.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd

from inversion.features.build_features import add_derived_features
from inversion.models.constants import SENTIMENT_COLS
from inversion.models.train_model import available_feature_cols
from inversion.utils import paths


def predict_ensemble(
    df: pd.DataFrame,
    ticker: str,
    models: Optional[List[str]] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Load ensemble models and return (predictions, probabilities).

    Parameters
    ----------
    df : DataFrame with features
    ticker : Ticker symbol
    models : List of model names to use (default: all available — rf_tech, hgb, rf_sent)

    Returns
    -------
    (predictions, probabilities) where probabilities are averaged across
    available models. ``probabilities[0]`` is the mean P(up) across models.
    """
    ticker = ticker.upper()
    if models is None:
        models = ["rf_tech", "hgb", "rf_sent"]

    scaler_tech_path = paths.MODELS_DIR / f"scaler_{ticker}.pkl"
    scaler_sent_path = paths.MODELS_DIR / f"scaler_sent_{ticker}.pkl"

    model_paths = {
        "rf_tech": paths.MODELS_DIR / f"ensemble_rf_{ticker}.pkl",
        "hgb": paths.MODELS_DIR / f"ensemble_hgb_{ticker}.pkl",
        "rf_sent": paths.MODELS_DIR / f"ensemble_rf_sent_{ticker}.pkl",
    }

    # Load requested models (skip if missing)
    loaded: Dict[str, object] = {}
    for name in models:
        mpath = model_paths.get(name)
        if mpath is None or not mpath.exists():
            continue
        loaded[name] = joblib.load(mpath)

    if not loaded:
        # No ensemble models found — fallback to single RF
        try:
            from inversion.models.predict_model import predict_future

            cls, _pb, ps, _close = predict_future(df, ticker)
            if cls is not None and ps is not None:
                return np.array([cls]), np.array([ps])
        except Exception:
            pass
        return np.array([]), np.array([])

    # Build features if needed
    df_feat = df.copy()
    if any(c not in df_feat.columns for c in available_feature_cols(df_feat)):
        df_feat = add_derived_features(df.copy())

    feature_cols = available_feature_cols(df_feat)
    valid = df_feat.dropna(subset=feature_cols)
    if valid.empty:
        return np.array([]), np.array([])
    last = valid.iloc[[-1]][feature_cols]

    if not scaler_tech_path.exists():
        return np.array([]), np.array([])
    scaler_tech = joblib.load(scaler_tech_path)
    last_scaled = scaler_tech.transform(last)

    # Compute P(up) per model using its own scaler/features
    model_probas: Dict[str, float] = {}
    for name, model in loaded.items():
        try:
            if name == "rf_sent":
                # RF-sentiment is trained on sentiment-only features.
                sent_cols = [c for c in SENTIMENT_COLS if c in last.columns]
                if not sent_cols or not scaler_sent_path.exists():
                    continue
                scaler_sent = joblib.load(scaler_sent_path)
                X_model = scaler_sent.transform(last[sent_cols])
            else:
                X_model = last_scaled

            proba_up = float(model.predict_proba(X_model)[0, 1])
            model_probas[name] = proba_up
        except Exception:
            continue

    if not model_probas:
        return np.array([]), np.array([])

    # Adaptive Ensemble (AE, Yang & Lucas 2110.11156): use saved optimized
    # weights from ensemble_config when available; fall back to equal average.
    weights = _load_ensemble_weights(ticker, list(model_probas.keys()))
    weighted_sum = 0.0
    weight_total = 0.0
    for name, p in model_probas.items():
        w = float(weights.get(name, 1.0))
        weighted_sum += w * p
        weight_total += w
    avg_proba = weighted_sum / weight_total if weight_total > 0 else float(np.mean(list(model_probas.values())))
    predictions = np.array([1 if avg_proba >= 0.5 else 0])
    return predictions, np.array([avg_proba])


def _load_ensemble_weights(ticker: str, available: List[str]) -> Dict[str, float]:
    """Load optimized ensemble weights from config; equal weights on fallback.

    Supports config formats:
    - {"weights": {"rf_tech": 0.5, ...}} (dict)
    - {"weights": [0.5, 0.3, 0.2]} with model labels inferred from available
    Missing/invalid configs fall back to uniform weights.
    """
    config_path = paths.MODELS_DIR / f"ensemble_config_{ticker.upper()}.json"
    if not config_path.exists():
        return {name: 1.0 for name in available}
    try:
        config = json.loads(config_path.read_text())
    except Exception:
        return {name: 1.0 for name in available}

    raw = config.get("weights")
    if isinstance(raw, dict):
        weights = {k: float(v) for k, v in raw.items() if k in available}
    elif isinstance(raw, list) and raw:
        # If list length matches available, assume same order; else ignore.
        if len(raw) == len(available):
            weights = {name: float(w) for name, w in zip(available, raw)}
        else:
            weights = {}
    else:
        weights = {}

    # Keep only positive weights for models we actually have
    weights = {k: v for k, v in weights.items() if k in available and np.isfinite(v) and v > 0}
    if not weights:
        return {name: 1.0 for name in available}

    # Renormalize over available models
    total = sum(weights.values())
    if total <= 0:
        return {name: 1.0 for name in available}
    return {k: v / total for k, v in weights.items()}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Predicci\u00f3n con ensemble de modelos.")
    parser.add_argument("--ticker", default="NVDA", help="Activo del cat\u00e1logo")
    args = parser.parse_args(argv)

    ticker = args.ticker.upper()
    try:
        df = _load_ticker_data(ticker)
    except FileNotFoundError as exc:
        print(f"\u274c {exc}")
        return 1

    preds, probas = predict_ensemble(df, ticker=ticker)

    if len(preds) == 0:
        print(f"\u274c No se encontraron modelos de ensemble para '{ticker}'.")
        print("   Ejecuta primero: .venv/bin/python inversion/models/train_ensemble.py")
        return 1

    direccion = "SUBE" if preds[0] == 1 else "BAJA"
    print(f"\u25b6 Predicci\u00f3n ensemble para {ticker}: {direccion}")
    print(f"   Probabilidad de subida: {probas[0]:.2%}")
    return 0


def _load_ticker_data(ticker: str) -> pd.DataFrame:
    ticker = ticker.upper()
    candidate = paths.INTERIM_DATA_DIR / f"features_{ticker}_ml_ready.csv"
    if candidate.exists():
        return pd.read_csv(candidate)
    for base in (paths.RAW_DATA_DIR, paths.PROCESSED_DATA_DIR):
        candidate = base / f"{ticker}_ml_ready.csv"
        if candidate.exists():
            return pd.read_csv(candidate)
    raise FileNotFoundError(
        f"No hay datos para '{ticker}' en data/raw/, data/processed/ ni data/interim/. "
        f"Ejecuta primero el pipeline de datos."
    )


if __name__ == "__main__":
    sys.exit(main())
