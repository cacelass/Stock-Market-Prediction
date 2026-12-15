"""Tests for audit W4: weight shrinkage toward equal in predict_ensemble.

Evidence (docs/research/model_improvement_report.md, Pass 3): applying the
saved ensemble_config weights was WORSE than equal averaging (mean
dAUC -0.033, AMZN -0.095, META -0.054). Audit W4
(docs/research/improvements_audit_dec2026.md) therefore requires equal
weights by default, with shrunk config weights only as an explicit opt-in.

Contract under test:
- weight_shrinkage=0.0 -> legacy pure config weights
- weight_shrinkage=1.0 -> exact equal average over available models
- weight_shrinkage=0.5 -> midpoint w' = 0.5*w_norm + 0.5*(1/n), renormalized
- DEFAULT (no argument) -> 1.0, i.e. equal weights (audit W4 step 1)
- shrinkage outside [0, 1] or non-finite -> ValueError
- missing/invalid config -> equal fallback for every shrinkage value
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# Load predict_ensemble without triggering inversion.models.__init__ (same
# pattern as tests/test_adapt_papers_pass3.py). Tests monkeypatch attributes
# on this exact module object, whose globals the local function uses.
_ROOT = Path(__file__).resolve().parents[1]
if "inversion.models" not in sys.modules:
    _pkg = types.ModuleType("inversion.models")
    _pkg.__path__ = [str(_ROOT / "inversion" / "models")]
    sys.modules["inversion.models"] = _pkg
_mod_path = _ROOT / "inversion" / "models" / "predict_ensemble.py"
_spec = importlib.util.spec_from_file_location("inversion.models.predict_ensemble", _mod_path)
_mod = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("inversion.models.predict_ensemble", _mod)
_spec.loader.exec_module(_mod)

# rf_tech says P(up)=0.9, hgb says 0.1, rf_sent says 0.5 (see _setup).
_PROBAS = {"rf_tech": 0.9, "hgb": 0.1, "rf_sent": 0.5}
# Config weights favour hgb heavily; normalized over {rf_tech, hgb} -> (0.1, 0.9).
_CONFIG_WEIGHTS = {"rf_tech": 0.1, "hgb": 0.9}


class _PModel:
    def __init__(self, p):
        self.p = p

    def predict_proba(self, X):
        return np.tile([1 - self.p, self.p], (len(X), 1))


class _FakeScaler:
    def transform(self, X):
        return X.values if hasattr(X, "values") else np.asarray(X)


def _setup(monkeypatch, tmp_path, config=_CONFIG_WEIGHTS, extra_files=()):
    """Wire fake models/scaler/config into tmp_path; return the df to predict on."""
    probas = dict(_PROBAS)

    def fake_load(path):
        name = str(path)
        if "scaler" in name:
            return _FakeScaler()
        if "rf_sent" in name:
            return _PModel(probas["rf_sent"])
        if "hgb" in name:
            return _PModel(probas["hgb"])
        return _PModel(probas["rf_tech"])

    monkeypatch.setattr(_mod.joblib, "load", fake_load)
    monkeypatch.setattr(_mod.paths, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(_mod, "add_derived_features", lambda df: df)
    monkeypatch.setattr(_mod, "available_feature_cols", lambda _df: ["feat"])

    for name in [
        "ensemble_rf_AAPL.pkl",
        "ensemble_hgb_AAPL.pkl",
        "ensemble_rf_sent_AAPL.pkl",
        "scaler_AAPL.pkl",
        "scaler_sent_AAPL.pkl",
        *extra_files,
    ]:
        (tmp_path / name).write_bytes(b"x")

    if config is not None:
        text = config if isinstance(config, str) else json.dumps({"weights": config})
        (tmp_path / "ensemble_config_AAPL.json").write_text(text)

    return pd.DataFrame({"close": [100, 101, 102], "feat": [1.0, 2.0, 3.0]})


def test_shrinkage_zero_is_legacy_config_weights(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path)
    preds, probas = _mod.predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=0.0
    )
    # Legacy: 0.1*0.9 + 0.9*0.1 = 0.18
    assert probas[0] == pytest.approx(0.18, abs=1e-9)
    assert preds[0] == 0


def test_shrinkage_one_is_exact_equal_average(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path)
    preds, probas = _mod.predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=1.0
    )
    # Equal: (0.9 + 0.1) / 2 = 0.5
    assert probas[0] == pytest.approx(0.5, abs=1e-9)
    assert preds[0] == 1


def test_default_shrinkage_is_full_equal(monkeypatch, tmp_path):
    """Audit W4 default: no argument -> equal weights, config ignored."""
    df = _setup(monkeypatch, tmp_path)
    preds, probas = _mod.predict_ensemble(df, ticker="AAPL", models=["rf_tech", "hgb"])
    assert probas[0] == pytest.approx(0.5, abs=1e-9)
    assert preds[0] == 1


def test_shrinkage_half_is_hand_computed_midpoint(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path)
    preds, probas = _mod.predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=0.5
    )
    # w_norm=(0.1, 0.9); equal=(0.5, 0.5); w'=(0.3, 0.7)
    # proba = 0.3*0.9 + 0.7*0.1 = 0.34
    assert probas[0] == pytest.approx(0.34, abs=1e-9)
    assert preds[0] == 0


def test_shrinkage_applies_over_available_models_only(monkeypatch, tmp_path):
    """Config weight for an unavailable model must not enter w_norm's equal part."""
    df = _setup(
        monkeypatch,
        tmp_path,
        config={"rf_tech": 0.1, "hgb": 0.9, "rf_sent": 9.0},
    )
    preds, probas = _mod.predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=0.5
    )
    # Over the 2 available models this is the same midpoint as above: 0.34.
    # (Counting rf_sent in the equal term would give a different value.)
    assert probas[0] == pytest.approx(0.34, abs=1e-9)


def test_unnormalized_config_weights_are_renormalized(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path, config={"rf_tech": 1.0, "hgb": 9.0})
    preds, probas = _mod.predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=0.0
    )
    # Normalized (0.1, 0.9) -> legacy 0.18, not 1*0.9 + 9*0.1.
    assert probas[0] == pytest.approx(0.18, abs=1e-9)


def test_single_model_unaffected_by_shrinkage(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path)
    for s in (0.0, 0.5, 1.0):
        preds, probas = _mod.predict_ensemble(
            df, ticker="AAPL", models=["rf_tech"], weight_shrinkage=s
        )
        assert probas[0] == pytest.approx(0.9, abs=1e-9)
        assert preds[0] == 1


def test_missing_config_falls_back_to_equal_for_any_shrinkage(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path, config=None)
    for s in (0.0, 0.5, 1.0):
        preds, probas = _mod.predict_ensemble(
            df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=s
        )
        assert probas[0] == pytest.approx(0.5, abs=1e-9)


def test_invalid_config_falls_back_to_equal(monkeypatch, tmp_path):
    df = _setup(monkeypatch, tmp_path, config="{not valid json")
    preds, probas = _mod.predict_ensemble(
        df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=0.0
    )
    assert probas[0] == pytest.approx(0.5, abs=1e-9)


@pytest.mark.parametrize(
    "bad", [-0.1, 1.1, 2.0, float("nan"), float("inf"), float("-inf"), "0.5", None, True]
)
def test_invalid_shrinkage_raises_value_error(monkeypatch, tmp_path, bad):
    df = _setup(monkeypatch, tmp_path)
    with pytest.raises(ValueError):
        _mod.predict_ensemble(
            df, ticker="AAPL", models=["rf_tech", "hgb"], weight_shrinkage=bad
        )
