"""Modelos de predicción.

Lazy imports to avoid circular-import failures during test collection.
"""

from typing import Any

__all__ = [
    "train_ensemble_ticker",
    "predict_ensemble",
    "select_best_model",
    "train_calibrated_rf",
    "train_elasticnet_ticker",
    "train_regime_models",
    "train_regression_ticker",
    "train_lgb_ticker",
]

_LAZY = {
    "train_ensemble_ticker": ("inversion.models.train_ensemble", "train_ensemble_ticker"),
    "predict_ensemble": ("inversion.models.predict_ensemble", "predict_ensemble"),
    "select_best_model": ("inversion.models.select_best", "select_best_model"),
    "train_calibrated_rf": ("inversion.models.train_model", "train_calibrated_rf"),
    "train_elasticnet_ticker": ("inversion.models.train_linear", "train_elasticnet_ticker"),
    "train_regime_models": ("inversion.models.regime_models", "train_regime_models"),
    "train_regression_ticker": ("inversion.models.train_regression", "train_regression_ticker"),
    "train_lgb_ticker": ("inversion.models.train_lightgbm", "train_lgb_ticker"),
}


def __getattr__(name: str) -> Any:
    if name in _LAZY:
        mod_name, attr = _LAZY[name]
        from importlib import import_module
        mod = import_module(mod_name)
        val = getattr(mod, attr)
        globals()[name] = val
        return val
    raise AttributeError(name)
