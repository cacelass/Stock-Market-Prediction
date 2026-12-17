"""DEPRECATED: Injury/Fixtures collector for sports data.

This module was adapted from a sports betting project for sports betting. It depends on
the API-Football service and sports-specific data (league, fixtures, injuries).

For stock market data, use the market data collectors in inversion/data/
instead. This module is kept for reference only.
"""
from __future__ import annotations
from typing import Any
# This module is deprecated for stock market usage.
# Keep it as-is for reference from the original project.

API_BASE = "https://v3.football.api-sports.io"  # noqa: EOL


def fetch_injuries(league_id: int, season: int) -> list[dict[str, Any]]:
    """Deprecated: Fetch injuries from a league/season."""
    return []


def fetch_fixtures(league_id: int, season: int) -> list[dict[str, Any]]:
    """Deprecated: Fetch fixtures from a league/season."""
    return []
