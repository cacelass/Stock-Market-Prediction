"""Base CLI utilities for stock market prediction."""
from __future__ import annotations
import logging

logger = logging.getLogger(__name__)

SCAN_LOG_PATH = None  # Will be set by the scanner
_MODEL_NAME = "stock_prediction_model"

def _model_name_for_sectors(sector: str) -> str:
    return f"{_MODEL_NAME}_{sector}" if sector else _MODEL_NAME

def _normalize_team(team: str) -> str:
    return team

def _primary_sector() -> str:
    return "SP500"  # Default for stock market
