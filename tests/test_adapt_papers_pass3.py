"""Tests for adapt-papers pass 3 (models/training/calibration scope).

Covers:
- 2110.11156 DMS/AE: dynamic model selection + config-weighted ensemble prediction
- weighted_ensemble normalization fix (weight-sum, not model-count)
"""

from __future__ import annotations

import json
import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

from inversion.ensemble.weighted_ensemble import (
    compute_dynamic_weights,
    predict_weighted_ensemble,
    select_model_dms,
)

# Load predict_ensemble without triggering inversion.models.__init__ (which
# pulls optuna via tuning). We stub the package entry to avoid the eager import.
_ROOT = Path(__file__).resolve().parents[1]
if "inversion.models" not in sys.modules:
    pkg = types.ModuleType("inversion.models")
    pkg.__path__ = [str(_ROOT / "inversion" / "models")]
    sys.modules["inversion.models"] = pkg
_mod_path = _ROOT / "inversion" / "models" / "predict_ensemble.py"
_spec = importlib.util.spec_from_file_location("inversion.models.predict_ensemble", _mod_path)
_mod = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("inversion.models.predict_ensemble", _mod)
_spec.loader.exec_module(_mod)
predict_ensemble = _mod.predict_ensemble
pe = _mod


def _make_xy(n=120, seed=42):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, 6))
    y = ((X[:, 0] + X[:, 1] * 0.5) > 0).astype(int)
    return X, y


def test_select_model_dms_picks_best_recent():
    perf = pd.DataFrame(
        {
            "rf_tech": [0.50, 0.51, 0.52, 0.53, 0.54],
            "hgb": [0.60, 0.61, 0.62, 0.63, 0.64],
            "rf_sent": [0.45, 0.45, 0.46, 0.46, 0.47],
        }
    )
    out = select_model_dms(perf, window=5)
    assert out["selected"] == "hgb"
    assert out["ranking"][0] == "hgb"
    assert out["scores"]["hgb"] > out["scores"]["rf_tech"] > out["scores"]["rf_sent"]


def test_select_model_dms_recency_bias():
    # hgb was good long ago but bad recently; rf_tech is improving recently
    perf = pd.DataFrame(
        {
            "hgb": [0.90, 0.90, 0.40, 0.40, 0.40],
            "rf_tech": [0.50, 0.50, 0.70, 0.70, 0.70],
        }
    )
    out = select_model_dms(perf, window=5, alpha=0.5)
    assert out["selected"] == "rf_tech"


def test_select_model_dms_handles_nans_and_empty():
    perf = pd.DataFrame({"rf_tech": [np.nan, np.nan], "hgb": [0.55, 0.56]})
    out = select_model_dms(perf, window=5)
    assert out["selected"] == "hgb"
    assert out["scores"]["rf_tech"] == 0.5

    empty = select_model_dms(pd.DataFrame(), model_labels=["a", "b"])
    assert empty["selected"] == "a"
    assert empty["ranking"] == ["a", "b"]


def test_predict_weighted_ensemble_normalizes_by_weight_sum():
    from sklearn.dummy import DummyClassifier

    X, y = _make_xy(n=60, seed=1)
    # constant probas: class 1 prob = 0.8
    hi = DummyClassifier(strategy="constant", constant=1)
    hi.fit(X, y)
    # constant probas: class 1 prob = 0.2
    lo = DummyClassifier(strategy="constant", constant=0)
    lo.fit(X, y)

    models = {"hi": hi, "lo": lo}
    preds, probas = predict_weighted_ensemble(models, X, [0.75, 0.25], ["hi", "lo"])
    # Expected weighted average = 0.75*1.0 + 0.25*0.0 = 0.75 (not 0.75/2)
    assert np.allclose(probas, 0.75)
    assert all(p == 1 for p in preds)


def test_predict_ensemble_uses_config_weights(monkeypatch, tmp_path):
    """AE (2110.11156): saved optimized weights applied at prediction time.

    Audit W4 changed the default to equal weights (weight_shrinkage=1.0)
    because config weights measured worse than equal in Pass 3; pure config
    weights are now opt-in via weight_shrinkage=0.0, exercised here.
    """
    import inversion.models.predict_ensemble as pe

    class PModel:
        def __init__(self, p):
            self.p = p

        def predict_proba(self, X):
            n = len(X)
            return np.tile([1 - self.p, self.p], (n, 1))

    class FakeScaler:
        def transform(self, X):
            return X.values if hasattr(X, "values") else np.asarray(X)

    def fake_load(path):
        name = str(path)
        if "scaler" in name:
            return FakeScaler()
        if "rf_sent" in name:
            return PModel(0.5)
        if "hgb" in name:
            return PModel(0.1)
        return PModel(0.9)

    monkeypatch.setattr(pe.joblib, "load", fake_load)
    monkeypatch.setattr(pe.paths, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(pe, "add_derived_features", lambda df: df)

    # Create dummy model/scaler files so predict_ensemble finds them
    for name in ["ensemble_rf_AAPL.pkl", "ensemble_hgb_AAPL.pkl", "scaler_AAPL.pkl"]:
        (tmp_path / name).write_bytes(b"x")

    # Config favors hgb heavily
    (tmp_path / "ensemble_config_AAPL.json").write_text(
        json.dumps({"weights": {"rf_tech": 0.1, "hgb": 0.9}})
    )

    df = pd.DataFrame({"close": [100, 101, 102], "feat": [1.0, 2.0, 3.0]})
    monkeypatch.setattr(pe, "available_feature_cols", lambda _df: ["feat"])

    preds, probas = predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=0.0
    )
    # Pure config weights (opt-in shrinkage=0.0): 0.1*0.9 + 0.9*0.1 = 0.18.
    # The default (no shrinkage argument) is now the equal average (0.5).
    assert len(preds) == 1
    assert np.isclose(probas[0], 0.18, atol=1e-6)
    assert preds[0] == 0


def test_predict_ensemble_falls_back_to_equal_without_weights(monkeypatch, tmp_path):
    import inversion.models.predict_ensemble as pe

    class PModel:
        def __init__(self, p):
            self.p = p

        def predict_proba(self, X):
            n = len(X)
            return np.tile([1 - self.p, self.p], (n, 1))

    class FakeScaler:
        def transform(self, X):
            return X.values if hasattr(X, "values") else np.asarray(X)

    def fake_load(path):
        name = str(path)
        if "scaler" in name:
            return FakeScaler()
        if "rf_sent" in name:
            return PModel(0.5)
        if "hgb" in name:
            return PModel(0.1)
        return PModel(0.9)

    monkeypatch.setattr(pe.joblib, "load", fake_load)
    monkeypatch.setattr(pe.paths, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(pe, "add_derived_features", lambda df: df)
    for name in ["ensemble_rf_AAPL.pkl", "ensemble_hgb_AAPL.pkl", "scaler_AAPL.pkl"]:
        (tmp_path / name).write_bytes(b"x")
    # No config file -> equal average

    df = pd.DataFrame({"close": [100, 101, 102], "feat": [1.0, 2.0, 3.0]})
    monkeypatch.setattr(pe, "available_feature_cols", lambda _df: ["feat"])

    preds, probas = predict_ensemble(df, ticker="AAPL", models=["rf_tech", "hgb"])
    assert np.isclose(probas[0], 0.5, atol=1e-6)
    assert preds[0] == 1
