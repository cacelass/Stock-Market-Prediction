"""Feature engineering module.

Fallback to Rust crates if available, otherwise uses Python implementation.

Rust crates installed:
  - build_features: rolling_mean, ewma, compute_streaks
  - clv: bootstrap_ci, sign_flip_test, clv_significance
  - opponent: rolling_weighted_mean, fit_strength_mle, adjust_oa
  - momentum: ewma_grouped, rolling_grouped, compute_full_streaks
  - backtest_engine: backtest_summary
"""
from __future__ import annotations
from typing import Any
_RUST_AVAILABLE = False
_rust_modules: dict[str, Any] = {}

# Try to import all Rust build_features (hot-path optimization)
for _mod_name in ("build_features", "clv", "opponent", "momentum", "backtest_engine"):
    try:
        _mod = __import__(_mod_name)
        _rust_modules[_mod_name] = _mod
        _RUST_AVAILABLE = True
    except ImportError:
        pass

__all__ = ["_RUST_AVAILABLE", "_rust_modules"]
for _name in _rust_modules:
    globals()[_name] = _rust_modules[_name]
