"""Load ensemble models and return averaged predictions.

CLI usage:
    .venv/bin/python inversion/models/predict_ensemble.py --ticker AAPL

If a model file doesn't exist, it is skipped gracefully.

Audit W4: by default the ensemble averages with EQUAL weights
(``weight_shrinkage=1.0``). The saved ``ensemble_config_<T>.json`` weights
were measured WORSE than equal averaging in Pass 3 (mean dAUC -0.033;
AMZN/META much worse), so they are only applied when a caller explicitly
opts in with ``weight_shrinkage < 1.0``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
    weight_shrinkage: float = 1.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Load ensemble models and return (predictions, probabilities).

    Parameters
    ----------
    df : DataFrame with features
    ticker : Ticker symbol
    models : List of model names to use (default: all available — rf_tech, hgb, rf_sent)
    weight_shrinkage : float in [0, 1], default 1.0 — AUDIT W4, DEFAULT CHANGED.
        Saved config weights are shrunk toward equal weights over the models
        actually available: ``w' = (1 - s) * w_norm + s * (1 / n_available)``,
        renormalized. ``s=0.0`` reproduces the legacy pure-config behaviour;
        ``s=1.0`` is a plain equal average. The DEFAULT is ``1.0`` (equal
        weights, config ignored) because Pass 3 measured the saved config
        weights WORSE than equal averaging (mean dAUC -0.033, AMZN -0.095,
        META -0.054; ``docs/research/model_improvement_report.md``), so config
        weights require an explicit opt-in (``weight_shrinkage < 1.0``) and
        nested revalidation before being trusted again. A missing/invalid
        config falls back to equal weights for every ``s`` — that path is
        unaffected by shrinkage. Values outside [0, 1] or non-finite raise
        ``ValueError``.

    Returns
    -------
    (predictions, probabilities) where probabilities are averaged across
    available models. ``probabilities[0]`` is the mean P(up) across models.
    """
    if isinstance(weight_shrinkage, bool) or isinstance(weight_shrinkage, (str, bytes)):
        raise ValueError(f"weight_shrinkage must be a number in [0, 1], got {weight_shrinkage!r}")
    try:
        shrinkage = float(weight_shrinkage)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            f"weight_shrinkage must be a number in [0, 1], got {weight_shrinkage!r}"
        ) from None
    if not np.isfinite(shrinkage) or not 0.0 <= shrinkage <= 1.0:
        raise ValueError(f"weight_shrinkage must be in [0, 1] and finite, got {weight_shrinkage!r}")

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
    loaded: Dict[str, Any] = {}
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

    # Audit W4: shrink saved config weights toward equal weights over the
    # AVAILABLE models (default s=1.0 -> equal weights; s=0.0 -> legacy
    # config weights). Normalized effective weights are computed exactly as
    # the legacy loop did (config weight, defaulting to 1.0), so s=0.0
    # reproduces the pre-W4 result and the missing-config fallback (all 1.0,
    # normalized to equal) is unchanged for every s.
    names = list(model_probas.keys())
    raw_weights = _load_ensemble_weights(ticker, names)
    legacy = {name: float(raw_weights.get(name, 1.0)) for name in names}
    legacy_total = sum(legacy.values())
    if legacy_total > 0:
        w_norm = {name: legacy[name] / legacy_total for name in names}
    else:  # defensive: _load_ensemble_weights only returns positive weights
        w_norm = {name: 1.0 / len(names) for name in names}
    equal_w = 1.0 / len(names)
    shrunk = {
        name: (1.0 - shrinkage) * w_norm[name] + shrinkage * equal_w for name in names
    }
    shrunk_total = sum(shrunk.values())
    if shrunk_total > 0:
        shrunk = {name: w / shrunk_total for name, w in shrunk.items()}
        avg_proba = sum(shrunk[name] * p for name, p in model_probas.items())
    else:  # defensive, unreachable for a convex combination of distributions
        avg_proba = float(np.mean(list(model_probas.values())))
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
    parser.add_argument(
        "--weight-shrinkage",
        type=float,
        default=1.0,
        help=(
            "Shrinkage of saved config weights toward equal weights in [0, 1] "
            "(audit W4; default 1.0 = equal weights, 0.0 = pure config weights)"
        ),
    )
    args = parser.parse_args(argv)

    ticker = args.ticker.upper()
    try:
        df = _load_ticker_data(ticker)
    except FileNotFoundError as exc:
        print(f"\u274c {exc}")
        return 1

    try:
        preds, probas = predict_ensemble(df, ticker=ticker, weight_shrinkage=args.weight_shrinkage)
    except ValueError as exc:
        print(f"\u274c {exc}")
        return 2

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
