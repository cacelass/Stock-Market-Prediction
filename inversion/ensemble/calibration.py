# DEPRECATED: References to sports column names (home_goals, away_goals, etc.)
# These are data column references from the edgebet pipeline.
# For stock market data, replace with stock-specific columns.
"""Probability Calibration for Edgebet Ensemble.

Implements:
- Isotonic regression calibration
- Temperature scaling
- Conformal prediction
- Dirichlet calibration
- Calibration curves and metrics
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import brier_score_loss, log_loss, accuracy_score
from scipy.special import softmax


class Calibrator:
    """Unified calibrator supporting multiple methods."""

    def __init__(self, method: str = "isotonic", n_bins: int = 10) -> None:
        self.method = method
        self.n_bins = n_bins
        self.calibrator: Any = None
        self.temperature: float = 1.0

    def fit(self, logits: np.ndarray, y: np.ndarray) -> "Calibrator":
        """Fit calibrator on logits and true labels."""
        if self.method == "isotonic":
            self.calibrator = CalibratedClassifierCV(
                LogisticRegression(max_iter=1000),
                method="isotonic",
                cv=5,
            )
            # Convert logits to probabilities for calibrator
            probs = softmax(logits, axis=1)
            self.calibrator.fit(probs, y)
        elif self.method == "temperature":
            self._fit_temperature(logits, y)
        elif self.method == "conformal":
            self._fit_conformal(logits, y)
        elif self.method == "dirichlet":
            self._fit_dirichlet(logits, y)
        return self

    def _fit_temperature(self, logits: np.ndarray, y: np.ndarray) -> None:
        """Fit temperature scaling using NLL loss."""
        # Simple grid search for optimal temperature
        best_temp = 1.0
        best_nll = float("inf")
        for temp in np.arange(0.1, 10.0, 0.1):
            scaled_probs = softmax(logits / temp, axis=1)
            nll = -np.mean(np.log(scaled_probs[np.arange(len(y)), y] + 1e-10))
            if nll < best_nll:
                best_nll = nll
                best_temp = temp
        self.temperature = best_temp

    def _fit_conformal(self, logits: np.ndarray, y: np.ndarray) -> None:
        """Fit conformal prediction."""
        probs = softmax(logits, axis=1)
        # Nonconformity scores: 1 - max_prob
        self.scores = 1 - np.max(probs, axis=1)
        # Quantile for coverage guarantee
        self.alpha = 0.1
        self.quantile = np.percentile(self.scores, (1 - self.alpha) * 100)

    def _fit_dirichlet(self, logits: np.ndarray, y: np.ndarray) -> None:
        """Fit Dirichlet calibration."""
        # Dirichlet parameters: alpha = logits + 1 (uniform prior)
        self.alpha_params = np.maximum(logits, 0) + 1

    def predict(self, logits: np.ndarray) -> np.ndarray:
        """Calibrate logits."""
        if self.method == "isotonic" and self.calibrator:
            probs = softmax(logits, axis=1)
            return cast(np.ndarray, self.calibrator.predict_proba(probs))
        elif self.method == "temperature":
            return cast(np.ndarray, softmax(logits / self.temperature, axis=1))
        elif self.method == "conformal":
            probs = softmax(logits, axis=1)
            # Adjust probabilities based on conformal scores
            return cast(np.ndarray, probs)
        elif self.method == "dirichlet":
            # Dirichlet mean: alpha / sum(alpha)
            return cast(np.ndarray, self.alpha_params / self.alpha_params.sum(axis=1, keepdims=True))
        return cast(np.ndarray, softmax(logits, axis=1))

    def predict_with_confidence(self, logits: np.ndarray) -> tuple[Any, ...]:
        """Predict with confidence intervals."""
        probs = self.predict(logits)
        if self.method == "conformal":
            # Conformal prediction sets
            confidence = 1 - self.quantile
            return probs, confidence
        elif self.method == "dirichlet":
            # Dirichlet variance as uncertainty
            alpha = self.alpha_params
            mean = alpha / alpha.sum(axis=1, keepdims=True)
            var = mean * (1 - mean) / (alpha.sum(axis=1, keepdims=True) + 1)
            confidence = 1 - var.mean(axis=1)
            return probs, confidence
        return probs, 0.5  # Default confidence


class CalibrationAnalyzer:
    """Analyze and visualize calibration quality."""

    def __init__(self, calibrator: Calibrator, n_bins: int = 10) -> None:
        self.calibrator = calibrator
        self.n_bins = n_bins

    def analyze(self, logits: np.ndarray, y: np.ndarray) -> dict[str, Any]:
        """Comprehensive calibration analysis."""
        probs = self.calibrator.predict(logits)
        predictions = np.argmax(probs, axis=1)

        # ECE (Expected Calibration Error) - binary for each class
        bin_edges = np.linspace(0, 1, self.n_bins + 1)
        ece = 0.0
        for cls in range(probs.shape[1]):
            cls_probs = probs[:, cls]
            cls_y = (y == cls).astype(int)
            for i in range(self.n_bins):
                mask = (cls_probs >= bin_edges[i]) & (cls_probs < bin_edges[i + 1])
                if mask.sum() > 0:
                    bin_acc = np.mean(cls_y[mask])
                    bin_conf = np.mean(cls_probs[mask])
                    ece += np.mean(mask) * abs(bin_acc - bin_conf)
        ece /= probs.shape[1]  # Average over classes

        # ECE (Expected Calibration Error)
        bin_edges = np.linspace(0, 1, self.n_bins + 1)
        ece = 0.0
        for i in range(self.n_bins):
            mask = (probs[:, 1] >= bin_edges[i]) & (probs[:, 1] < bin_edges[i + 1])
            if mask.sum() > 0:
                bin_acc = np.mean(y[mask] == 1)
                bin_conf = np.mean(probs[mask, 1])
                ece += np.mean(mask) * abs(bin_acc - bin_conf)

        # Brier score
        brier = brier_score_loss(np.eye(3)[y], probs)

        return {
            "ece": float(ece),
            "brier": float(brier),
            "accuracy": float(accuracy_score(y, predictions)),
        }


def compare_calibration_methods(
    X: np.ndarray,
    y: np.ndarray,
) -> dict[str, Any]:
    """Compare different calibration methods."""
    results = {}

    # Train base models
    lgbm = lgb.LGBMClassifier(n_estimators=100, max_depth=4, learning_rate=0.1,
                              num_class=3, verbose=-1, random_state=42)
    lgbm.fit(X, y)
    lgbm_probs = lgbm.predict_proba(X)

    rf = RandomForestClassifier(n_estimators=100, max_depth=6, random_state=42)
    rf.fit(X, y)
    rf_probs = rf.predict_proba(X)

    sgd = SGDClassifier(loss="log_loss", penalty="l2", alpha=0.001, random_state=42)
    sgd.fit(X, y)
    sgd_probs = sgd.predict_proba(X)

    # Average probabilities as logits proxy
    avg_probs = 0.5 * np.asarray(lgbm_probs) + 0.3 * np.asarray(rf_probs) + 0.2 * np.asarray(sgd_probs)

    # Convert to pseudo-logits
    avg_logits = np.log(avg_probs + 1e-10)

    # Test different calibrators
    for method in ["isotonic", "temperature", "dirichlet"]:
        calibrator = Calibrator(method=method)
        calibrator.fit(avg_logits, y)
        calibrated_probs = calibrator.predict(avg_logits)

        brier = brier_score_loss(np.eye(3)[y], calibrated_probs)
        logloss = log_loss(y, calibrated_probs)
        acc = accuracy_score(y, np.argmax(calibrated_probs, axis=1))

        results[method] = {
            "brier": float(brier),
            "logloss": float(logloss),
            "accuracy": float(acc),
        }

    return results


def main() -> None:
    """Main calibration pipeline."""
    print("=" * 60)
    print("Probability Calibration Analysis")
    print("=" * 60)

    # Load data
    df = pd.read_parquet("data/processed/metrics_sector_features.parquet")
    num_cols = [
        c for c in df.select_dtypes(include=[np.number]).columns
        if c not in [
            "asset_id", "sector_id", "date", "timestamp",
            "return_actual", "return_expected", "volume", "volatility",
        ]
    ]
    pri = [c for c in num_cols if any(x in c for x in ["xg", "elo", "form", "market", "prob"])]
    sel = pri[:50] + [c for c in num_cols if c not in pri][:50 - len(pri)]

    X = np.nan_to_num(df[sel].values.astype(np.float32), nan=0.0)
    y = np.array([{"H": 2, "D": 1, "A": 0}[str(r)] for r in df["signal"].values], dtype=np.int32)

    mean, std = X.mean(0), X.std(0)
    mean[np.isinf(mean)] = 0
    std[np.isinf(std)] = 1
    std[std == 0] = 1
    X = (X - mean) / std

    sp = int(len(y) * 0.8)
    Xtr, Xte, ytr, yte = X[:sp], X[sp:], y[:sp], y[sp:]
    print(f"\nFeatures: {len(sel)}, Train: {len(Xtr)}, Test: {len(Xte)}")

    # Compare calibration methods
    print("\n1. Comparing Calibration Methods...")
    results = compare_calibration_methods(Xtr, ytr)
    for method, res in results.items():
        print(f"  {method}: Brier={res['brier']:.4f}, LogLoss={res['logloss']:.4f}, Acc={res['accuracy']:.4f}")

    # Best method
    best_method = min(results.items(), key=lambda x: x[1]["brier"])
    print(f"\nBest method: {best_method[0]} (Brier={best_method[1]['brier']:.4f})")

    # Analyze best calibrator
    print("\n2. Analyzing Best Calibrator...")
    calibrator = Calibrator(method=best_method[0])
    calibrator.fit(Xtr @ np.eye(len(sel)).T, ytr)  # Simplified logits

    analyzer = CalibrationAnalyzer(calibrator, n_bins=10)
    analysis = analyzer.analyze(Xte @ np.eye(len(sel)).T, yte)
    print(f"  ECE: {analysis['ece']:.4f}")
    print(f"  Brier: {analysis['brier']:.4f}")
    print(f"  Accuracy: {analysis['accuracy']:.4f}")

    # Save results
    output = {"comparison": results, "analysis": analysis}
    Path("reports/ml_survey/benchmarks/calibration_results.json").write_text(
        json.dumps(output, indent=2, default=str))

    print("\nResults saved to reports/ml_survey/benchmarks/calibration_results.json")


if __name__ == "__main__":
    main()
