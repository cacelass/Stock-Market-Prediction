"""
edgebet/features/market_features.py
Smart money detection via market microstructure.

Sources (fdco CSVs → renamed by _clean_fdco):
  Opening:   B365H/D/A, BWH/D/A, VCH/D/A, WHH/D/A
  Pinnacle:  mkt_pinn_h/d/a (from PSH/PSD/PSA)
  Pinnacle close: mkt_close_h/d/a (from PSCH/PSCD/PSCA)
  Max/Avg:   MaxH/D/A, AvgH/D/A

Integration in build_features.py:
    from edgebet.features.market_features import add_market_features
    df = add_market_features(df)

Features (~12 total, ~0.04–0.07 importance expected):
  f_odds_var_h/d/a        Coefficient of variation across bookies (disagreement)
  f_pinnacle_drift_h/d/a  Pinnacle opening→closing movement (sharp money)
  f_max_avg_gap_h/d/a     Max vs Avg gap (sharp bookie outlier)
  f_market_consensus      std of implied probs across all bookies (uncertainty)
  f_steam_move_h/d/a      Binary: Pinnacle moved >2% from open (steam)
  f_mkt_value_proxy       ELO diff × prior_strength diff (market value proxy)
"""

from __future__ import annotations

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Bookie columns available in fdco CSVs
# ---------------------------------------------------------------------------

OPEN_HOME = ["B365H", "BWH", "VCH", "WHH", "IWH", "SJH"]
OPEN_DRAW = ["B365D", "BWD", "VCD", "WHD", "IWD", "SJD"]
OPEN_AWAY = ["B365A", "BWA", "VCA", "WHA", "IWA", "SJA"]

PIN_OPEN = ["mkt_pinn_h", "mkt_pinn_d", "mkt_pinn_a"]   # Pinnacle opening (renamed from PSH)
PIN_CLOSE = ["mkt_close_h", "mkt_close_d", "mkt_close_a"]  # Pinnacle closing (renamed from PSCH)


def _present(df: pd.DataFrame, cols: list[str]) -> list[str]:
    """Return only columns that exist in df."""
    return [c for c in cols if c in df.columns]


def _implied_prob(odds: pd.Series) -> pd.Series:
    """1/odds with zero-guard."""
    return 1.0 / odds.replace(0, np.nan)


# ---------------------------------------------------------------------------
# Odds variance (disagreement between bookmakers)
# ---------------------------------------------------------------------------

def _odds_variance_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Coefficient of variation (std/mean) of odds across bookies for 1X2.
    High CoV → bookmakers disagree → smart money already moved some lines.
    """
    df = df.copy()

    for side, cols in [("h", OPEN_HOME), ("d", OPEN_DRAW), ("a", OPEN_AWAY)]:
        avail = _present(df, cols)
        if len(avail) < 2:
            df[f"f_odds_var_{side}"] = np.nan
            continue
        mat = df[avail]
        mean = mat.mean(axis=1)
        std = mat.std(axis=1)
        df[f"f_odds_var_{side}"] = std / mean.replace(0, np.nan)

    return df


# ---------------------------------------------------------------------------
# Pinnacle drift (opening → closing)
# ---------------------------------------------------------------------------

def _pinnacle_drift_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_pinnacle_drift_h/d/a: (mkt_close - mkt_pinn) / mkt_pinn
    Positive drift on home → market moved against home (smart money on away/draw).
    Negative drift → smart money backed home.
    """
    df = df.copy()

    pairs = [("h", "mkt_pinn_h", "mkt_close_h"), ("d", "mkt_pinn_d", "mkt_close_d"), ("a", "mkt_pinn_a", "mkt_close_a")]
    for side, open_col, close_col in pairs:
        if open_col in df.columns and close_col in df.columns:
            df[f"f_pinnacle_drift_{side}"] = (
                (df[close_col] - df[open_col]) / df[open_col].replace(0, np.nan)
            )
        else:
            df[f"f_pinnacle_drift_{side}"] = np.nan

    return df


# ---------------------------------------------------------------------------
# Max vs Avg gap (sharp bookie outlier signal)
# ---------------------------------------------------------------------------

def _max_avg_gap_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_max_avg_gap_h/d/a: (MaxH - AvgH) / AvgH
    Large positive gap → one sharp bookie offers much better value.
    Consistent signal that sharp money is on one side.
    """
    df = df.copy()

    for side, max_col, avg_col in [
        ("h", "MaxH", "AvgH"), ("d", "MaxD", "AvgD"), ("a", "MaxA", "AvgA")
    ]:
        if max_col in df.columns and avg_col in df.columns:
            df[f"f_max_avg_gap_{side}"] = (
                (df[max_col] - df[avg_col]) / df[avg_col].replace(0, np.nan)
            )
        else:
            df[f"f_max_avg_gap_{side}"] = np.nan

    return df


# ---------------------------------------------------------------------------
# Market consensus (uncertainty of implied probabilities)
# ---------------------------------------------------------------------------

def _market_consensus(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_market_consensus: std of implied probabilities across bookmakers for home win.
    High std → market is uncertain → model has more room to find edge.
    """
    df = df.copy()
    avail = _present(df, OPEN_HOME)
    if not avail:
        df["f_market_consensus"] = np.nan
        return df

    implied = df[avail].apply(_implied_prob)
    df["f_market_consensus"] = implied.std(axis=1)
    return df


# ---------------------------------------------------------------------------
# Steam move indicator (fast Pinnacle movement)
# ---------------------------------------------------------------------------

def _steam_move_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_steam_move_h/d/a: binary flag.
    Pinnacle closing moved >2% from opening → steam (new sharp information).
    """
    df = df.copy()

    pairs = [("h", "mkt_pinn_h", "mkt_close_h"), ("d", "mkt_pinn_d", "mkt_close_d"), ("a", "mkt_pinn_a", "mkt_close_a")]
    for side, open_col, close_col in pairs:
        if open_col in df.columns and close_col in df.columns:
            pct_change = (df[close_col] - df[open_col]).abs() / df[open_col].replace(0, np.nan)
            df[f"f_steam_move_{side}"] = (pct_change > 0.02).astype(float)
        else:
            df[f"f_steam_move_{side}"] = np.nan

    return df


# ---------------------------------------------------------------------------
# Market value proxy (no Transfermarkt needed)
# ---------------------------------------------------------------------------

def _market_value_proxy(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_mkt_value_proxy: f_elo_diff × f_prior_strength_diff
    Proxy for squad quality differential until Transfermarkt data is available.
    Returns 0 if source features are missing.
    """
    df = df.copy()
    has_elo = "f_elo_diff" in df.columns or (
        "f_elo_home" in df.columns and "f_elo_away" in df.columns
    )
    has_prior = "f_prior_strength_diff" in df.columns or (
        "f_prior_home" in df.columns and "f_prior_away" in df.columns
    )

    if not has_elo or not has_prior:
        df["f_mkt_value_proxy"] = np.nan
        return df

    elo_diff = (
        df["f_elo_diff"]
        if "f_elo_diff" in df.columns
        else df["f_elo_home"] - df["f_elo_away"]
    )
    prior_diff = (
        df["f_prior_strength_diff"]
        if "f_prior_strength_diff" in df.columns
        else df["f_prior_home"] - df["f_prior_away"]
    )

    df["f_mkt_value_proxy"] = elo_diff * prior_diff
    return df


# ---------------------------------------------------------------------------
# Overround (vig) — proxy for market liquidity
# ---------------------------------------------------------------------------

def _overround_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_pinnacle_overround: 1/mkt_pinn_h + 1/mkt_pinn_d + 1/mkt_pinn_a - 1
    Lower overround on Pinnacle → more liquid match → harder to beat.
    """
    df = df.copy()

    if all(c in df.columns for c in ["mkt_pinn_h", "mkt_pinn_d", "mkt_pinn_a"]):
        df["f_pinnacle_overround"] = (
            _implied_prob(df["mkt_pinn_h"])
            + _implied_prob(df["mkt_pinn_d"])
            + _implied_prob(df["mkt_pinn_a"])
            - 1.0
        )
    else:
        df["f_pinnacle_overround"] = np.nan

    return df


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def add_market_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all market/smart-money features to df.

    Returns df with ~12 new columns. NaN-safe: missing bookie columns
    produce NaN columns (LightGBM handles natively).
    """
    df = _odds_variance_features(df)
    df = _pinnacle_drift_features(df)
    df = _max_avg_gap_features(df)
    df = _market_consensus(df)
    df = _steam_move_features(df)
    df = _market_value_proxy(df)
    df = _overround_features(df)
    return df


# ---------------------------------------------------------------------------
# Feature names exported
# ---------------------------------------------------------------------------

MARKET_FEATURES = [
    "f_odds_var_h", "f_odds_var_d", "f_odds_var_a",
    "f_pinnacle_drift_h", "f_pinnacle_drift_d", "f_pinnacle_drift_a",
    "f_max_avg_gap_h", "f_max_avg_gap_d", "f_max_avg_gap_a",
    "f_market_consensus",
    "f_steam_move_h", "f_steam_move_d", "f_steam_move_a",
    "f_mkt_value_proxy",
    "f_pinnacle_overround",
]
