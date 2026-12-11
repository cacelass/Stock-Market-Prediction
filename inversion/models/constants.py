"""Shared constants extracted from train_model.py to break circular imports.

Import chain that was circular:
  api/main → models/__init__ → train_ensemble → features/__init__ →
  aggressive_selection → models/train_model → ensemble/__init__ →
  rf_lgb_ensemble → train_lightgbm → models/train_model (CIRCULAR)

train_lightgbm and rf_lgb_ensemble now import from here instead of
from train_model.py, breaking the cycle.
"""

from __future__ import annotations

import pandas as pd

# Feature columns used by the model — must match predict_model.py
# Source of truth for the stock ML feature contract.
# - "Common" features are produced by inversion.features.build_features.add_derived_features().
# - Macro/sentiment features may be absent depending on the dataset (e.g. GOOGL
#   interim includes macro; other tickers may not). available_feature_cols()
#   selects by presence, so missing optional columns are skipped safely.
FEATURE_COLS: list[str] = [
    "return",
    "volatility",
    "volatility_21",
    "rsi",
    "momentum_10",
    "momentum_21",
    "momentum_63",
    "ma_50",
    "ma_200",
    "hl_range",
    "oc_range",
    "log_volume",
    "vwap_ratio",
    "lag_1",
    "lag_5",
    "lag_20",
    "day_of_week",
    "month",
    "week_of_year",
    "quarter",
    "bb_upper",
    "bb_lower",
    "bb_position",
    "bb_width",
    "atr_14",
    "atr_ratio",
    "obv",
    "obv_change",
    "volume_ratio",
    "rsi_change",
    "rsi_ma",
    "vol_5",
    "vol_63",
    "vol_ratio",
    "rolling_max",
    "drawdown",
    # Macro / cross-asset (optional: present only in some interim datasets)
    "vix_level",
    "vix_ma20",
    "vix_change",
    "sector_xlk",
    "sector_xlf",
    "sector_xle",
    "treasury_yield",
    "treasury_change",
    "usd_index",
    "usd_change",
]

SENTIMENT_COLS: list[str] = ["sentiment_score", "sentiment_ma5", "sentiment_vol"]


def available_feature_cols(df: pd.DataFrame) -> list[str]:
    """Return FEATURE_COLS present in df plus sentiment if all sentiment cols exist.

    Single source of truth for selecting columns.
    """
    cols = [c for c in FEATURE_COLS if c in df.columns]
    if all(c in df.columns for c in SENTIMENT_COLS):
        cols += SENTIMENT_COLS
    return cols


__all__ = ["FEATURE_COLS", "SENTIMENT_COLS", "available_feature_cols"]
