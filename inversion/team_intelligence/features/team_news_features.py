# DEPRECATED: Sports-specific module. Use inversion.features.market_features for stock market data.

"""Feature generator for team intelligence data."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def compute_injury_features(
    injuries: List[Dict[str, Any]],
    home_team: str,
    away_team: str,
) -> Dict[str, Any]:
    """Compute injury-based features for a match.

    Returns features:
    - home_injury_count: number of injured players (home)
    - away_injury_count: number of injured players (away)
    - injury_diff: home - away
    - home_key_missing: 1 if a key player is injured
    - away_key_missing: 1 if a key player is injured
    """
    home_inj = [i for i in injuries if i.get("team", {}).get("name") == home_team]
    away_inj = [i for i in injuries if i.get("team", {}).get("name") == away_team]

    return {
        "ti_home_injury_count": len(home_inj),
        "ti_away_injury_count": len(away_inj),
        "ti_injury_diff": len(home_inj) - len(away_inj),
        "ti_total_injuries": len(home_inj) + len(away_inj),
    }


def compute_lineup_features(
    lineups: List[Dict[str, Any]],
    home_team: str,
    away_team: str,
) -> Dict[str, Any]:
    """Compute lineup-based features for a match.

    Returns features:
    - home_formation: formation string
    - away_formation: formation string
    - home_starters: number of starters
    - away_starters: number of starters
    - formation_changed: 1 if formation differs from previous
    """
    home_lineup = None
    away_lineup = None
    for t in lineups:
        if t.get("team", {}).get("name") == home_team:
            home_lineup = t
        elif t.get("team", {}).get("name") == away_team:
            away_lineup = t

    return {
        "ti_home_formation": home_lineup.get("formation", "") if home_lineup else "",
        "ti_away_formation": away_lineup.get("formation", "") if away_lineup else "",
        "ti_home_starters": len(home_lineup.get("startXI", [])) if home_lineup else 0,
        "ti_away_starters": len(away_lineup.get("startXI", [])) if away_lineup else 0,
    }


def add_team_intelligence_features(
    df: pd.DataFrame,
    injuries_by_fixture: Dict[int, List[Dict[str, Any]]],
    lineups_by_fixture: Dict[int, List[Dict[str, Any]]],
    fixture_id_col: str = "fixture_id",
) -> pd.DataFrame:
    """Add team intelligence features to a DataFrame.

    Args:
        df: DataFrame with match data
        injuries_by_fixture: dict mapping fixture_id -> list of injuries
        lineups_by_fixture: dict mapping fixture_id -> list of lineups
        fixture_id_col: column name for fixture ID

    Returns:
        DataFrame with added ti_* columns
    """
    df = df.copy()
    ti_features = []

    for _, row in df.iterrows():
        fid = row.get(fixture_id_col)
        home = row.get("home_team", row.get("home", ""))
        away = row.get("away_team", row.get("away", ""))

        injuries = injuries_by_fixture.get(fid, [])
        lineups = lineups_by_fixture.get(fid, [])

        features = {}
        features.update(compute_injury_features(injuries, home, away))
        features.update(compute_lineup_features(lineups, home, away))

        ti_features.append(features)

    ti_df = pd.DataFrame(ti_features)
    return pd.concat([df.reset_index(drop=True), ti_df], axis=1)
