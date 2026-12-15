# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
edgebet/features/advanced_stats_fdco.py
Features from football-data.co.uk CSVs — zero external API needed.

Columns used: HS/AS, HST/AST, HC/AC, HF/AF, HY/AY, HR/AR
Rolling windows: 3, 5 per team with shift(1) — no leakage.

Integration in build_features.py:
    from inversion.features.advanced_stats_fdco import add_advanced_stats_fdco
    df = add_advanced_stats_fdco(df)
"""

from __future__ import annotations

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _team_rolling(
    df: pd.DataFrame,
    home_col: str,
    away_col: str,
    window: int,
    feat_name: str,
    home_team_col: str = "HomeTeam",
    away_team_col: str = "AwayTeam",
    date_col: str = "Date",
) -> pd.DataFrame:
    """
    Compute rolling mean of a stat for each team (shift-1 to avoid leakage).
    Adds three columns: {feat_name}_h, {feat_name}_a, {feat_name}_diff.
    """
    # Build long-form: team | date | stat
    home_view = df[[home_team_col, date_col, home_col]].copy()
    home_view.columns = ["team", "date", "stat"]

    away_view = df[[away_team_col, date_col, away_col]].copy()
    away_view.columns = ["team", "date", "stat"]

    long = pd.concat([home_view, away_view], ignore_index=True).sort_values("date")

    roll_col = f"_roll{window}_{feat_name}"
    long[roll_col] = long.groupby("team")["stat"].transform(
        lambda s: s.shift(1).rolling(window, min_periods=1).mean()
    )

    # Merge back as home
    h_map = (
        long.set_index(["team", "date"])[roll_col]
        .rename(f"{feat_name}_h")
    )
    a_map = h_map.rename(f"{feat_name}_a")

    df = df.copy()
    df[f"{feat_name}_h"] = df.set_index([home_team_col, date_col]).index.map(h_map)
    df[f"{feat_name}_a"] = df.set_index([away_team_col, date_col]).index.map(a_map)
    df[f"{feat_name}_diff"] = df[f"{feat_name}_h"] - df[f"{feat_name}_a"]
    return df


def _team_rolling_sum(
    df: pd.DataFrame,
    home_col: str,
    away_col: str,
    window: int,
    feat_name: str,
    home_team_col: str = "HomeTeam",
    away_team_col: str = "AwayTeam",
    date_col: str = "Date",
) -> pd.DataFrame:
    """Rolling sum variant (for cards — cumulative pressure)."""
    home_view = df[[home_team_col, date_col, home_col]].copy()
    home_view.columns = ["team", "date", "stat"]

    away_view = df[[away_team_col, date_col, away_col]].copy()
    away_view.columns = ["team", "date", "stat"]

    long = pd.concat([home_view, away_view], ignore_index=True).sort_values("date")

    roll_col = f"_rollsum{window}_{feat_name}"
    long[roll_col] = long.groupby("team")["stat"].transform(
        lambda s: s.shift(1).rolling(window, min_periods=1).sum()
    )

    h_map = long.set_index(["team", "date"])[roll_col].rename(f"{feat_name}_h")
    a_map = h_map.rename(f"{feat_name}_a")

    df = df.copy()
    df[f"{feat_name}_h"] = df.set_index([home_team_col, date_col]).index.map(h_map)
    df[f"{feat_name}_a"] = df.set_index([away_team_col, date_col]).index.map(a_map)
    df[f"{feat_name}_diff"] = df[f"{feat_name}_h"] - df[f"{feat_name}_a"]
    return df


# ---------------------------------------------------------------------------
# Ratio features (per-match, shifted: use previous match ratio)
# ---------------------------------------------------------------------------

def _shot_accuracy_ratio(df: pd.DataFrame) -> pd.DataFrame:
    """f_sot_ratio_h/a: shots_on_target / shots (efficiency). Shift-1 per team."""
    df = df.copy()

    for side, shot_col, sot_col, team_col in [
        ("h", "HS", "HST", "HomeTeam"),
        ("a", "AS", "AST", "AwayTeam"),
    ]:
        ratio = df[sot_col] / df[shot_col].replace(0, np.nan)
        ratio.index = df.index

        tmp = pd.DataFrame({"team": df[team_col], "date": df["Date"], "ratio": ratio})
        tmp = tmp.sort_values("date")
        tmp["shifted"] = tmp.groupby("team")["ratio"].transform(
            lambda s: s.shift(1).rolling(3, min_periods=1).mean()
        )
        df[f"f_sot_ratio3_{side}"] = tmp.set_index(df.index)["shifted"]

    df["f_sot_ratio3_diff"] = df["f_sot_ratio3_h"] - df["f_sot_ratio3_a"]
    return df


def _goals_per_sot(df: pd.DataFrame) -> pd.DataFrame:
    """f_g_per_sot_h/a: goals / shots_on_target rolling 5 — conversion efficiency."""
    df = df.copy()

    for side, goal_col, sot_col, team_col in [
        ("h", "FTHG", "HST", "HomeTeam"),
        ("a", "FTAG", "AST", "AwayTeam"),
    ]:
        ratio = df[goal_col] / df[sot_col].replace(0, np.nan)
        tmp = pd.DataFrame({"team": df[team_col], "date": df["Date"], "ratio": ratio})
        tmp = tmp.sort_values("date")
        tmp["shifted"] = tmp.groupby("team")["ratio"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean()
        )
        df[f"f_g_per_sot5_{side}"] = tmp.set_index(df.index)["shifted"]

    df["f_g_per_sot5_diff"] = df["f_g_per_sot5_h"] - df["f_g_per_sot5_a"]
    return df


# ---------------------------------------------------------------------------
# Fixture congestion (14d) and back-to-back away
# ---------------------------------------------------------------------------

def _fixture_congestion_14d(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_congestion_14d_h/a: matches played in 14 days before this fixture.
    Teams with 4+ matches in 14d show -0.3 goals average (fatigue signal).

    Vectorized: build long-format per-team dates, compute counts per group,
    then merge back — no iterrows.
    """
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])

    # 1. Build long-format (team, date) with the original row index
    home_g = df[["HomeTeam", "Date"]].rename(columns={"HomeTeam": "team"})
    home_g["_orig_idx"] = df.index
    home_g["_side"] = "h"
    away_g = df[["AwayTeam", "Date"]].rename(columns={"AwayTeam": "team"})
    away_g["_orig_idx"] = df.index
    away_g["_side"] = "a"
    team_g = pd.concat([home_g, away_g], ignore_index=True)
    team_g = team_g.sort_values(["team", "Date"]).reset_index(drop=True)

    # 2. For each team, count matches within 14d window using binary search per group
    counts = np.zeros(len(team_g), dtype=int)
    for _team, grp_idx in team_g.groupby("team").groups.items():
        idx_arr = np.array(grp_idx)
        dates = team_g.loc[idx_arr, "Date"].values  # sorted already
        n = len(dates)
        for i in range(n):
            cutoff = dates[i] - np.timedelta64(14, "D")
            counts[idx_arr[i]] = int(((dates >= cutoff) & (dates < dates[i])).sum())

    team_g["count_14d"] = counts

    # 3. Merge back into original df for home and away sides
    h_counts = team_g[team_g["_side"] == "h"].set_index("_orig_idx")["count_14d"]
    a_counts = team_g[team_g["_side"] == "a"].set_index("_orig_idx")["count_14d"]

    df["f_congestion_14d_h"] = h_counts.reindex(df.index).fillna(0).astype(int)
    df["f_congestion_14d_a"] = a_counts.reindex(df.index).fillna(0).astype(int)

    df["f_congestion_14d_diff"] = df["f_congestion_14d_h"] - df["f_congestion_14d_a"]
    return df


def _back_to_back_away(df: pd.DataFrame) -> pd.DataFrame:
    """
    f_b2b_away: away team played AWAY in their previous match (double displacement).

    Vectorized: groupby team + shift on sorted dates — no iterrows.
    """
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])

    # Build long-format per-team match history with is_away flag
    home_g = df[["HomeTeam", "Date"]].copy()
    home_g["team"] = home_g["HomeTeam"]
    home_g["is_away"] = 0
    away_g = df[["AwayTeam", "Date"]].copy()
    away_g["team"] = away_g["AwayTeam"]
    away_g["is_away"] = 1
    team_g = pd.concat([home_g[["team", "Date", "is_away"]],
                        away_g[["team", "Date", "is_away"]]], ignore_index=True)
    team_g = team_g.sort_values(["team", "Date"]).reset_index(drop=True)

    # shift(1) within each team gives the previous match's is_away flag
    team_g["was_away_prev"] = team_g.groupby("team")["is_away"].shift(1).fillna(0).astype(int)

    # Deduplicate: keep one (team, Date) → was_away_prev mapping
    lookup = team_g.drop_duplicates(subset=["team", "Date"])[["team", "Date", "was_away_prev"]]

    # Map back via merge
    df = df.merge(
        lookup.rename(columns={"was_away_prev": "f_b2b_away"}),
        left_on=["AwayTeam", "Date"],
        right_on=["team", "Date"],
        how="left",
    )
    df["f_b2b_away"] = df["f_b2b_away"].fillna(0).astype(int)
    if "team" in df.columns:
        df.drop(columns=["team"], inplace=True)
    return df


def _season_week_normalized(df: pd.DataFrame, season_col: str = "Season") -> pd.DataFrame:
    """
    f_season_week_norm: week / 38, non-linear bucket via thirds.
    Weeks 1-10 and 29-38 behave differently from mid-season.
    """
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])

    if season_col not in df.columns:
        # Infer season from date: season starts in Aug
        df["_season_year"] = df["Date"].apply(
            lambda d: d.year if d.month >= 8 else d.year - 1
        )
    else:
        df["_season_year"] = df[season_col]

    df["_min_date"] = df.groupby("_season_year")["Date"].transform("min")
    df["_week"] = ((df["Date"] - df["_min_date"]).dt.days / 7).clip(1, 38).astype(int)
    df["f_season_week_norm"] = df["_week"] / 38.0

    # Early / mid / late buckets (non-linear signal)
    df["f_season_phase"] = pd.cut(
        df["_week"],
        bins=[0, 10, 28, 38],
        labels=[0, 1, 2],
        include_lowest=True,
    ).astype(float)

    df.drop(columns=["_season_year", "_min_date", "_week"], inplace=True)
    return df


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

FDCO_COLS_REQUIRED = ["HS", "AS", "HST", "AST", "HC", "AC", "HF", "AF", "HY", "AY", "HR", "AR"]


def add_advanced_stats_fdco(
    df: pd.DataFrame,
    include_congestion: bool = False,  # slow O(n²) — set True for offline training
    home_team_col: str = "HomeTeam",
    away_team_col: str = "AwayTeam",
    date_col: str = "Date",
) -> pd.DataFrame:
    """
    Add all advanced FDCO stats to df.  Returns df with new feature columns.

    Features added (rolling3 unless noted):
      Shots:       f_shots3_h/a/diff, f_shots5_h/a/diff
      SoT ratio:   f_sot_ratio3_h/a/diff
      Corners:     f_corners3_h/a/diff, f_corners5_h/a/diff
      Fouls:       f_fouls3_h/a/diff
      Cards:       f_cards5_h/a/diff  (rolling sum)
      Conversion:  f_g_per_sot5_h/a/diff
      Season:      f_season_week_norm, f_season_phase
      Congestion:  f_congestion_14d_h/a/diff  (if include_congestion=True)
      B2B away:    f_b2b_away               (if include_congestion=True)
    """
    missing = [c for c in FDCO_COLS_REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing FDCO columns: {missing}")

    df[date_col] = pd.to_datetime(df[date_col])
    df = df.sort_values(date_col).reset_index(drop=True)

    # Shots rolling 3 & 5
    df = _team_rolling(df, "HS", "AS", 3, "f_shots3", home_team_col, away_team_col, date_col)
    df = _team_rolling(df, "HS", "AS", 5, "f_shots5", home_team_col, away_team_col, date_col)

    # Shots on target ratio (efficiency)
    df = _shot_accuracy_ratio(df)

    # Corners rolling 3 & 5
    df = _team_rolling(df, "HC", "AC", 3, "f_corners3", home_team_col, away_team_col, date_col)
    df = _team_rolling(df, "HC", "AC", 5, "f_corners5", home_team_col, away_team_col, date_col)

    # Fouls rolling 3
    df = _team_rolling(df, "HF", "AF", 3, "f_fouls3", home_team_col, away_team_col, date_col)

    # Total cards (yellow + red) rolling sum 5
    df["_HCards"] = df["HY"] + df["HR"]
    df["_ACards"] = df["AY"] + df["AR"]
    df = _team_rolling_sum(df, "_HCards", "_ACards", 5, "f_cards5", home_team_col, away_team_col, date_col)
    df.drop(columns=["_HCards", "_ACards"], inplace=True)

    # Goals per shot on target (conversion rate)
    df = _goals_per_sot(df)

    # Season phase
    df = _season_week_normalized(df)

    # Slow O(n²) features — only for offline batch training
    if include_congestion:
        df = _fixture_congestion_14d(df)
        df = _back_to_back_away(df)

    return df


# ---------------------------------------------------------------------------
# Feature names exported (for feature_selector integration)
# ---------------------------------------------------------------------------

ADVANCED_FDCO_FEATURES = [
    "f_shots3_h", "f_shots3_a", "f_shots3_diff",
    "f_shots5_h", "f_shots5_a", "f_shots5_diff",
    "f_sot_ratio3_h", "f_sot_ratio3_a", "f_sot_ratio3_diff",
    "f_corners3_h", "f_corners3_a", "f_corners3_diff",
    "f_corners5_h", "f_corners5_a", "f_corners5_diff",
    "f_fouls3_h", "f_fouls3_a", "f_fouls3_diff",
    "f_cards5_h", "f_cards5_a", "f_cards5_diff",
    "f_g_per_sot5_h", "f_g_per_sot5_a", "f_g_per_sot5_diff",
    "f_season_week_norm", "f_season_phase",
    # Congestion (conditional):
    # "f_congestion_14d_h", "f_congestion_14d_a", "f_congestion_14d_diff",
    # "f_b2b_away",
]
