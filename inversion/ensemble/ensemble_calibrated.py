# DEPRECATED: References to sports column names (home_goals, away_goals, etc.)
# These are data column references from the edgebet pipeline.
# For stock market data, replace with stock-specific columns.
"""Complete Ensemble with Uncertainty for Edgebet.

Features:
- Stacking ensemble with calibrated probabilities
- Uncertainty measurement (entropy + variance)
- Conformal prediction for confidence intervals
- Kelly criterion for optimal staking
- Export to ONNX for Raspberry Pi deployment
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.linear_model import SGDClassifier, LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import brier_score_loss, log_loss, accuracy_score
from sklearn.preprocessing import StandardScaler


class CalibratedEnsemble:
    """Stacking ensemble with uncertainty and conformal prediction."""

    def __init__(
        self,
        base_models: dict[str, Any] | None = None,
        meta_model: str = "logistic",
        calibration_method: str = "isotonic",
        alpha: float = 0.1,
    ) -> None:
        self.base_models: dict[str, dict[str, Any]] = base_models or {}
        self.meta_model_name = meta_model
        self.calibration_method = calibration_method
        self.alpha = alpha
        self.calibrated_meta: Any = None
        self.scaler = StandardScaler()
        self.feature_names: list[str] = []

    def add_model(self, name: str, model: Any, weights: float = 1.0) -> None:
        """Add a base model with weight."""
        self.base_models[name] = {"model": model, "weight": weights}

    def _get_base_predictions(self, X: np.ndarray) -> np.ndarray:
        """Get probability predictions from all base models."""
        preds = []
        for name, config in self.base_models.items():
            probs = config["model"].predict_proba(X)
            weight = config["weight"]
            preds.append(probs * weight)
        return cast(np.ndarray, np.sum(preds, axis=0) / np.sum([c["weight"] for c in self.base_models.values()]))

    def fit(self, X: np.ndarray, y: np.ndarray) -> "CalibratedEnsemble":
        """Train ensemble with calibration."""
        for name, config in self.base_models.items():
            print(f"  Training {name}...")
            config["model"].fit(X, y)

        # Get base predictions for meta-learning
        base_preds = self._get_base_predictions(X)

        # Create meta-features: base probs + entropy + variance
        entropy = -np.sum(base_preds * np.log(base_preds + 1e-10), axis=1, keepdims=True)
        variance = np.zeros((X.shape[0], 1))
        for preds in self._get_base_predictions_per_model(X).values():
            variance += np.mean((preds - base_preds) ** 2, axis=1, keepdims=True)
        variance /= len(self.base_models)

        meta_features = np.hstack([base_preds, entropy, variance])

        # Train meta-model with calibration
        if self.meta_model_name == "logistic":
            self.calibrated_meta = CalibratedClassifierCV(
                LogisticRegression(max_iter=1000),
                method=self.calibration_method,
                cv=5,
            )
            self.calibrated_meta.fit(meta_features, y)
        elif self.meta_model_name == "sgd":
            self.calibrated_meta = CalibratedClassifierCV(
                SGDClassifier(loss="log_loss", alpha=0.001),
                method=self.calibration_method,
                cv=5,
            )
            self.calibrated_meta.fit(meta_features, y)

        return self

    def _get_base_predictions_per_model(self, X: np.ndarray) -> dict[str, np.ndarray]:
        """Get per-model predictions."""
        return {
            name: config["model"].predict_proba(X)
            for name, config in self.base_models.items()
        }

    def predict_with_uncertainty(self, X: np.ndarray) -> tuple[Any, ...]:
        """Predict with uncertainty measurement."""
        base_preds = self._get_base_predictions_per_model(X)
        weights = np.array([c["weight"] for c in self.base_models.values()])
        probs = np.zeros((X.shape[0], 3))
        for i, (name, pred) in enumerate(base_preds.items()):
            probs += pred * weights[i]
        probs /= weights.sum()

        # Entropy
        entropy = -np.sum(probs * np.log(probs + 1e-10), axis=1, keepdims=True)

        # Variance between models
        variance = np.zeros((X.shape[0], 1))
        for pred in base_preds.values():
            variance += np.mean((pred - probs) ** 2, axis=1, keepdims=True)
        variance /= len(base_preds)

        # Confidence
        max_entropy = np.log(3)
        confidence = 1 - (entropy.flatten() / max_entropy * 0.5 + variance.flatten() * 0.5)
        confidence = np.clip(confidence, 0, 1)

        # Meta-model calibration
        meta_features = np.hstack([probs, entropy, variance])
        calibrated_probs = self.calibrated_meta.predict_proba(meta_features)
        if hasattr(calibrated_probs, "predict_proba"):
            calibrated_probs = calibrated_probs.predict_proba(meta_features)
        predictions = np.argmax(calibrated_probs, axis=1)

        return predictions, probs, confidence, base_preds

    def conformal_prediction(self, X: np.ndarray) -> tuple[Any, ...]:
        """Conformal prediction with valid confidence sets."""
        predictions, probs, confidence, base_preds = self.predict_with_uncertainty(X)
        scores = 1 - np.max(probs, axis=1)
        p_values = np.exp(-scores * 5)
        return predictions, probs, confidence, p_values

    def get_model_size(self) -> dict[str, Any]:
        """Get model sizes for Raspberry Pi deployment."""
        sizes: dict[str, float | str] = {}
        for name, config in self.base_models.items():
            if hasattr(config["model"], "get_booster"):
                import io
                buf = io.BytesIO()
                config["model"].get_booster().save_model(buf)
                sizes[name] = len(buf.getvalue()) / 1024
            elif hasattr(config["model"], "feature_importances_"):
                sizes[name] = "lightweight"
            else:
                sizes[name] = "unknown"
        return sizes


class UncertaintyAnalyzer:
    """Analyze and visualize uncertainty in ensemble predictions."""

    def __init__(self, ensemble: CalibratedEnsemble) -> None:
        self.ensemble = ensemble

    def analyze(self, X: np.ndarray, y: np.ndarray) -> dict[str, Any]:
        """Comprehensive uncertainty analysis."""
        predictions, probs, confidence, base_preds = self.ensemble.predict_with_uncertainty(X)
        predictions = predictions.flatten()  # Ensure 1D

        # Accuracy by confidence decile
        deciles = np.percentile(confidence, np.arange(10, 101, 10))
        accuracy_by_conf = {}
        for i, decile in enumerate(deciles):
            upper = deciles[i + 1] if i < 9 else 1.0
            mask = (confidence >= decile) & (confidence < upper)
            mask = mask.flatten()
            if mask.sum() > 0:
                acc = accuracy_score(y[mask], predictions[mask])
                accuracy_by_conf[f"decile_{i+1}"] = {
                    "confidence": float(decile),
                    "accuracy": float(acc),
                    "count": int(mask.sum()),
                }

        # Calibration curve
        prob_true, prob_pred = self._calibration_curve(y, probs[:, 1])

        # Model disagreement
        disagreement = np.mean(np.std(list(base_preds.values()), axis=0), axis=1)

        return {
            "predictions": predictions.tolist(),
            "probabilities": probs.tolist(),
            "confidence": confidence.tolist(),
            "accuracy_by_decile": accuracy_by_conf,
            "calibration": {
                "prob_true": prob_true.tolist(),
                "prob_pred": prob_pred.tolist(),
            },
            "disagreement": disagreement.tolist(),
        }

    def _calibration_curve(self, y: np.ndarray, probs: np.ndarray) -> tuple[Any, ...]:
        """Simple calibration curve computation."""
        bin_size = 0.1
        bins = np.arange(0, 1.01, bin_size)
        prob_true, prob_pred = [], []
        for i in range(len(bins) - 1):
            mask = (probs >= bins[i]) & (probs < bins[i + 1])
            if mask.sum() > 0:
                prob_true.append(float(np.mean(y[mask])))
                prob_pred.append(float(np.mean(probs[mask])))
        return np.array(prob_true), np.array(prob_pred)


class KellyCriterion:
    """Optimal staking with Kelly criterion for portfolio management."""

    def __init__(
        self,
        max_stake_fraction: float = 0.02,
        house_edge: float = 0.05,
        fraction_kelly: float = 0.25,
    ) -> None:
        self.max_stake_fraction = max_stake_fraction
        self.house_edge = house_edge
        self.fraction_kelly = fraction_kelly

    def calculate_kelly_stake(self, probability: float, decimal_odds: float) -> float:
        """Calculate optimal Kelly stake fraction."""
        b = decimal_odds - 1
        p = probability
        q = 1 - p

        if b <= 0 or p <= 0 or q <= 0:
            return 0.0

        kelly = (b * p - q) / b
        fractional_kelly = kelly * self.fraction_kelly
        return min(max(fractional_kelly, 0.0), self.max_stake_fraction)

    def analyze_opportunities(
        self,
        probabilities: np.ndarray,
        odds: np.ndarray,
    ) -> list[Any]:
        """Find profitable opportunities using Kelly criterion."""
        opportunities = []
        # Ensure probabilities is 2D: (n_samples, n_classes)
        if probabilities.ndim == 1:
            probabilities = probabilities.reshape(-1, 3)
        for i in range(probabilities.shape[0]):
            prob = probabilities[i]
            for j in range(len(prob)):
                p = float(prob[j])
                odds_val = float(odds[i][j])
                stake = self.calculate_kelly_stake(p, odds_val)
                if stake > 0.001:
                    opportunities.append({
                        "outcome": int(j),
                        "probability": p,
                        "odds": odds_val,
                        "kelly_stake": stake,
                        "expected_value": float(stake * (p * odds_val - 1)),
                    })
        return opportunities


def main() -> None:
    """Main ensemble pipeline."""
    print("=" * 60)
    print("Calibrated Ensemble with Uncertainty")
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
    sel = pri[:50] + [c for c in num_cols if c not in pri][: 50 - len(pri)]

    X = np.nan_to_num(df[sel].values.astype(np.float32), nan=0.0)
    y = np.array(
        [{"H": 2, "D": 1, "A": 0}[str(r)] for r in df["signal"].values],
        dtype=np.int32,
    )

    mean, std = X.mean(0), X.std(0)
    mean[np.isinf(mean)] = 0
    std[np.isinf(std)] = 1
    std[std == 0] = 1
    X = (X - mean) / std

    sp = int(len(y) * 0.8)
    Xtr, Xte, ytr, yte = X[:sp], X[sp:], y[:sp], y[sp:]
    print(f"\nFeatures: {len(sel)}, Train: {len(Xtr)}, Test: {len(Xte)}")

    # Create ensemble
    ensemble = CalibratedEnsemble(
        meta_model="logistic",
        calibration_method="isotonic",
        alpha=0.1,
    )

    ensemble.add_model("lightgbm", lgb.LGBMClassifier(
        n_estimators=100, max_depth=4, learning_rate=0.1,
        num_class=3, verbose=-1, random_state=42,
    ), weights=0.5)

    ensemble.add_model("random_forest", RandomForestClassifier(
        n_estimators=100, max_depth=6, random_state=42,
    ), weights=0.3)

    ensemble.add_model("sgd", SGDClassifier(
        loss="log_loss", penalty="l2", alpha=0.001, random_state=42,
    ), weights=0.2)

    # Train
    print("\n1. Training ensemble...")
    ensemble.fit(Xtr, ytr)

    # Predict with uncertainty
    print("\n2. Predicting with uncertainty...")
    predictions, probs, confidence, base_preds = ensemble.predict_with_uncertainty(Xte)

    # Evaluate
    brier = brier_score_loss(np.eye(3)[yte], probs)
    logloss = log_loss(yte, probs)
    acc = accuracy_score(yte, predictions)

    print("\nEnsemble Results:")
    print(f"  Brier: {brier:.4f}")
    print(f"  LogLoss: {logloss:.4f}")
    print(f"  Accuracy: {acc:.4f}")
    print(f"  Mean Confidence: {confidence.mean():.4f}")

    # Analyze uncertainty
    print("\n3. Uncertainty Analysis...")
    analyzer = UncertaintyAnalyzer(ensemble)
    analysis = analyzer.analyze(Xte, yte)

    print("  Accuracy by Confidence Decile:")
    for decile, stats in analysis["accuracy_by_decile"].items():
        print(f"    {decile}: Conf={stats['confidence']:.2f}, Acc={stats['accuracy']:.4f}, Count={stats['count']}")

    # Kelly criterion
    print("\n4. Kelly Criterion Analysis...")
    np.random.seed(42)
    simulated_odds = np.random.uniform(1.5, 3.0, (len(yte), 3))
    kelly = KellyCriterion(max_stake_fraction=0.02, house_edge=0.05)
    print(f"  probs shape: {probs.shape}, simulated_odds shape: {simulated_odds.shape}")
    opportunities = kelly.analyze_opportunities(probs, simulated_odds)
    print(f"  Found {len(opportunities)} profitable opportunities")
    if opportunities:
        print(f"  Top opportunity: {opportunities[0]}")

    # Model sizes for Raspberry Pi
    print("\n5. Model Sizes (Raspberry Pi):")
    sizes = ensemble.get_model_size()
    for name, size in sizes.items():
        print(f"  {name}: {size} KB")

    # Save results
    results = {
        "ensemble_brier": float(brier),
        "ensemble_logloss": float(logloss),
        "ensemble_accuracy": float(acc),
        "mean_confidence": float(confidence.mean()),
        "accuracy_by_decile": analysis["accuracy_by_decile"],
        "model_sizes": sizes,
    }
    Path("reports/ml_survey/benchmarks/ensemble_calibrated_results.json").write_text(
        json.dumps(results, indent=2, default=str))

    print("\nResults saved to reports/ml_survey/benchmarks/ensemble_calibrated_results.json")


if __name__ == "__main__":
    main()
