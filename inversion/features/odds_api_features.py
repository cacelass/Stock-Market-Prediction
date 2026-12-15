# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
edgebet/features/odds_api_features.py — Features from The Odds API data.

This module extracts features from The Odds API data that has been downloaded
and saved to data/raw/{competition}_odds_api_live.csv.

The Odds API provides odds from 10+ bookmakers with markets:
  - h2h: 1X2 (home/draw/away)
  - spreads: Asian Handicap
  - totals: Over/Under 2.5

Features extracted:
  - Odds consensus (mean, std, min, max across bookmakers)
  - Odds range (max - min) as disagreement measure
  - Sharp bookie detection (Pinnacle, Betfair Exchange)
  - Market efficiency (how close odds are to fair probability)
  - Volume proxy (number of bookmakers offering odds)

Integration in build_features.py:
    from inversion.features.odds_api_features import add_odds_api_features
    df = add_odds_api_features(df)

Usage:
    # The features are added to the DataFrame in place
    df = add_odds_api_features(df)
"""
from __future__ import annotations

import logging
import re
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────
# Bookmaker categories (based on market reputation)
# ──────────────────────────────────────────────────────────────────────────

# Sharp bookmakers (slow to move, high limits, respected by market)
SHARP_BOOKMAKERS = {
    "pinnacle", "betfair_ex_eu", "matchbook", "betfair_ex",
}

# Regular bookmakers (slower to move, lower limits)
REGULAR_BOOKMAKERS = {
    "bet365", "williamhill", "betsson", "nordicbet", "betclic_fr",
    "winamax_de", "winamax_fr", "unibet_fr", "unibet_se", "unibet_nl",
    "tipico_de", "leovegas_se", "pmu_fr", "codere_it", "everygame",
    "betonlineag", "coolbet", "onexbet", "marathonbet", "betfair_ex_eu",
}


def _extract_bookmaker_odds(df: pd.DataFrame, market_type: str = "h2h") -> pd.DataFrame:
    """
    Extract odds for a specific market type from the wide format DataFrame.

    The Odds API data is in wide format with columns like:
        pinnacle_h2h_Alavés, pinnacle_h2h_Sevilla, pinnacle_h2h_Draw
        bet365_h2h_Alavés, bet365_h2h_Sevilla, bet365_h2h_Draw

    This function reshapes the data to extract odds for each bookmaker.

    Args:
        df: DataFrame with Odds API data in wide format
        market_type: Market type (h2h, spreads, totals)

    Returns:
        DataFrame with extracted odds for each bookmaker
    """
    # Pattern to match columns: {bookmaker}_{market_type}_{outcome}[_extra]
    pattern = re.compile(r"^([a-z_]+)_" + market_type + r"_([^_]+)(?:_.+)?$")

    # Extract bookmaker and outcome from column names
    bookmaker_outcomes = []
    for col in df.columns:
        match = pattern.match(col)
        if match:
            bookmaker = match.group(1)
            outcome = match.group(2)
            value = df[col].values[0] if len(df) > 0 else np.nan
            bookmaker_outcomes.append((bookmaker, outcome, value))

    if not bookmaker_outcomes:
        return pd.DataFrame()

    # Create a DataFrame with bookmaker, outcome, and value
    odds_df = pd.DataFrame(bookmaker_outcomes, columns=["bookmaker", "outcome", "value"])

    return odds_df


def _compute_odds_consensus(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute consensus metrics across bookmakers for 1X2 market.

    Features:
        f_odds_api_mean_h/d/a: Mean odds across bookmakers
        f_odds_api_std_h/d/a: Standard deviation across bookmakers
        f_odds_api_min_h/d/a: Minimum odds (best price)
        f_odds_api_max_h/d/a: Maximum odds (worst price)
        f_odds_api_range_h/d/a: Range (max - min) as disagreement measure
        f_odds_api_volume: Number of bookmakers offering odds
    """
    df = df.copy()

    # Find all h2h columns
    h2h_cols = [col for col in df.columns if "_h2h_" in col]

    if not h2h_cols:
        return df

    # Extract bookmaker and outcome from column names
    outcomes = set()
    bookmakers = set()

    for col in h2h_cols:
        parts = col.split("_h2h_")
        if len(parts) == 2:
            bookmaker = parts[0]
            outcome = parts[1]
            outcomes.add(outcome)
            bookmakers.add(bookmaker)

    # For each outcome (Alavés, Sevilla, Draw), compute consensus metrics
    for outcome in outcomes:
        outcome_cols = [col for col in h2h_cols if f"_h2h_{outcome}" in col]

        if outcome_cols:
            outcome_data = df[outcome_cols]

            # Mean, std, min, max
            mean_col = f"f_odds_api_mean_{outcome}"
            std_col = f"f_odds_api_std_{outcome}"
            min_col = f"f_odds_api_min_{outcome}"
            max_col = f"f_odds_api_max_{outcome}"
            range_col = f"f_odds_api_range_{outcome}"

            df[mean_col] = outcome_data.mean(axis=1)
            df[std_col] = outcome_data.std(axis=1)
            df[min_col] = outcome_data.min(axis=1)
            df[max_col] = outcome_data.max(axis=1)
            df[range_col] = outcome_data.max(axis=1) - outcome_data.min(axis=1)

    # Volume: number of bookmakers offering odds
    df["f_odds_api_volume"] = len(bookmakers)

    return df


def _compute_sharp_bookie_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute features based on sharp bookmaker odds.

    Features:
        f_odds_api_sharp_h/d/a: Mean odds from sharp bookmakers
        f_odds_api_sharp_std_h/d/a: Standard deviation from sharp bookmakers
        f_odds_api_sharp_vs_regular_h/d/a: Difference between sharp and regular bookies
    """
    df = df.copy()

    # Find all h2h columns
    h2h_cols = [col for col in df.columns if "_h2h_" in col]

    if not h2h_cols:
        return df

    # Separate sharp and regular bookmaker columns
    sharp_cols = []
    regular_cols = []

    for col in h2h_cols:
        parts = col.split("_h2h_")
        if len(parts) == 2:
            bookmaker = parts[0]
            outcome = parts[1]

            if bookmaker in SHARP_BOOKMAKERS:
                sharp_cols.append(col)
            else:
                regular_cols.append(col)

    # For each outcome, compute sharp and regular features
    outcomes = set()
    for col in h2h_cols:
        parts = col.split("_h2h_")
        if len(parts) == 2:
            outcomes.add(parts[1])

    for outcome in outcomes:
        sharp_outcome_cols = [col for col in sharp_cols if f"_h2h_{outcome}" in col]
        regular_outcome_cols = [col for col in regular_cols if f"_h2h_{outcome}" in col]

        if sharp_outcome_cols:
            sharp_data = df[sharp_outcome_cols]
            df[f"f_odds_api_sharp_{outcome}"] = sharp_data.mean(axis=1)
            df[f"f_odds_api_sharp_std_{outcome}"] = sharp_data.std(axis=1)

        if regular_outcome_cols:
            regular_data = df[regular_outcome_cols]
            df[f"f_odds_api_regular_{outcome}"] = regular_data.mean(axis=1)

        if sharp_outcome_cols and regular_outcome_cols:
            df[f"f_odds_api_sharp_vs_regular_{outcome}"] = (
                sharp_data.mean(axis=1) - regular_data.mean(axis=1)
            )

    return df


def _compute_market_efficiency_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute market efficiency features.

    Features:
        f_odds_api_efficiency_h/d/a: How close odds are to fair probability
        f_odds_api_overround_h/d/a: Bookmaker overround (margin)
    """
    df = df.copy()

    # Find all h2h columns
    h2h_cols = [col for col in df.columns if "_h2h_" in col]

    if not h2h_cols:
        return df

    # For each bookmaker, compute overround and efficiency
    bookmakers = set()
    for col in h2h_cols:
        parts = col.split("_h2h_")
        if len(parts) == 2:
            bookmakers.add(parts[0])

    for bookmaker in bookmakers:
        bm_cols = [col for col in h2h_cols if col.startswith(f"{bookmaker}_h2h_")]

        if len(bm_cols) >= 3:  # Need at least 3 outcomes (H, D, A)
            # Compute implied probabilities
            implied_probs = 1.0 / df[bm_cols]
            implied_probs = implied_probs.replace([np.inf, -np.inf], np.nan).fillna(0)

            # Overround: sum of implied probabilities - 1
            # Lower overround = more efficient market
            df[f"f_odds_api_overround_{bookmaker}"] = implied_probs.sum(axis=1) - 1

            # Efficiency: 1 / overround (higher = more efficient)
            df[f"f_odds_api_efficiency_{bookmaker}"] = 1.0 / (implied_probs.sum(axis=1) - 1)

    return df


def add_odds_api_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add features from The Odds API data to the DataFrame.

    This function extracts features from the wide format Odds API data and
    adds them as new columns to the DataFrame.

    Args:
        df: DataFrame with Odds API data in wide format

    Returns:
        DataFrame with added features
    """
    if df.empty:
        return df

    logger.info("🎲 Adding features from The Odds API data...")

    # Extract consensus features
    df = _compute_odds_consensus(df)

    # Extract sharp bookmaker features
    df = _compute_sharp_bookie_features(df)

    # Extract market efficiency features
    df = _compute_market_efficiency_features(df)

    logger.info(f"  Added {len([c for c in df.columns if c.startswith('f_odds_api_')])} features from Odds API")

    return df


def get_odds_api_feature_columns(df: pd.DataFrame) -> list[str]:
    """
    Get list of feature columns from The Odds API data.

    Args:
        df: DataFrame with Odds API data

    Returns:
        List of feature column names
    """
    return [col for col in df.columns if col.startswith("f_odds_api_")]
