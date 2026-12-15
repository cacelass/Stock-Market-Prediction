# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""Game-State Normalization.

Normalizes statistics (xG, shots, corners) by match context.
Adjusts for goal difference, minute, home/away, etc.
using simplified GAMM.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class GameStateAdjustment:
    """Ajuste por contexto de partido."""
    original_value: float
    adjusted_value: float
    adjustment_factor: float
    context: str


class GameStateNormalizer:
    """Normalizes stats by match context."""

    def __init__(self) -> None:
        pass

    def adjust_xg(self, xg: float, goal_diff: int, minute: int, is_home: bool, red_card_diff: int = 0) -> GameStateAdjustment:
        factor = 1.0 + 0.1 * (-goal_diff)
        factor = max(0.7, min(1.3, factor))
        if minute > 75:
            factor *= 0.9
        adjusted = xg * factor
        context = f"goal_diff={goal_diff}, minute={minute}, is_home={is_home}, red_card_diff={red_card_diff}"
        return GameStateAdjustment(
            original_value=float(xg),
            adjusted_value=float(adjusted),
            adjustment_factor=float(factor),
            context=context,
        )

    def adjust_shots(self, shots: float, goal_diff: int, minute: int, is_home: bool) -> GameStateAdjustment:
        factor = 1.0 + 0.12 * (-goal_diff)
        factor = max(0.6, min(1.4, factor))
        if minute > 75:
            factor *= 0.85
        adjusted = shots * factor
        context = f"goal_diff={goal_diff}, minute={minute}, is_home={is_home}"
        return GameStateAdjustment(
            original_value=float(shots),
            adjusted_value=float(adjusted),
            adjustment_factor=float(factor),
            context=context,
        )

    def adjust_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        xg_adjusted = []
        shots_adjusted = []
        for _, row in df.iterrows():
            gd = int(row.get("goal_diff", 0)) if "goal_diff" in df.columns else 0
            minute = int(row.get("minute", 0)) if "minute" in df.columns else 0
            is_home = bool(row.get("is_home", True)) if "is_home" in df.columns else True
            red_card_diff = int(row.get("red_card_diff", 0)) if "red_card_diff" in df.columns else 0
            xg = float(row.get("xg", 0.0)) if "xg" in df.columns else 0.0
            shots = float(row.get("shots", 0.0)) if "shots" in df.columns else 0.0

            xg_adj = self.adjust_xg(xg, gd, minute, is_home, red_card_diff)
            shots_adj = self.adjust_shots(shots, gd, minute, is_home)

            xg_adjusted.append(xg_adj.adjusted_value)
            shots_adjusted.append(shots_adj.adjusted_value)

        df["xg_context_adjusted"] = xg_adjusted
        df["shots_context_adjusted"] = shots_adjusted
        return df

    def to_markdown(self, adjustments: list[GameStateAdjustment]) -> str:
        lines = ["# Game State Normalization", ""]
        for adj in adjustments:
            lines.append(
                f"- {adj.original_value:.4f} -> {adj.adjusted_value:.4f} "
                f"(factor: {adj.adjustment_factor:.3f}) [{adj.context}]"
            )
        return "\n".join(lines)
