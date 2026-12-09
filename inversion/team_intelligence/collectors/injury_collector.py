"""Collector for injury data from API-Football."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

API_BASE = "https://v3.football.api-sports.io"
API_KEY = None  # Set via environment or config


def _get_api_key() -> str:
    global API_KEY
    if API_KEY is None:
        import os
        API_KEY = os.getenv("APIFOOTBALL_KEY", "")
        if not API_KEY:
            # Try .env
            env_path = Path(".env")
            if env_path.exists():
                for line in env_path.read_text().splitlines():
                    if line.startswith("APIFOOTBALL_KEY"):
                        API_KEY = line.split("=", 1)[1].strip().strip("'\"")
    return API_KEY


def fetch_injuries(league_id: int, season: int) -> List[Dict[str, Any]]:
    """Fetch all injuries for a league/season from API-Football."""
    key = _get_api_key()
    if not key:
        logger.warning("No API-Football key available")
        return []

    url = f"{API_BASE}/injuries"
    headers = {"x-apisports-key": key}
    params = {"league": league_id, "season": season}

    try:
        r = requests.get(url, headers=headers, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        return data.get("response", [])
    except Exception as e:
        logger.error("Failed to fetch injuries: %s", e)
        return []


def fetch_lineups(fixture_id: int) -> List[Dict[str, Any]]:
    """Fetch lineups for a specific fixture."""
    key = _get_api_key()
    if not key:
        return []

    url = f"{API_BASE}/fixtures/lineups"
    headers = {"x-apisports-key": key}
    params = {"fixture": fixture_id}

    try:
        r = requests.get(url, headers=headers, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()
        return data.get("response", [])
    except Exception as e:
        logger.error("Failed to fetch lineups for %d: %s", fixture_id, e)
        return []


def fetch_fixtures(league_id: int, season: int) -> List[Dict[str, Any]]:
    """Fetch all fixtures for a league/season."""
    key = _get_api_key()
    if not key:
        return []

    url = f"{API_BASE}/fixtures"
    headers = {"x-apisports-key": key}
    params = {"league": league_id, "season": season}

    try:
        r = requests.get(url, headers=headers, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        return data.get("response", [])
    except Exception as e:
        logger.error("Failed to fetch fixtures: %s", e)
        return []
