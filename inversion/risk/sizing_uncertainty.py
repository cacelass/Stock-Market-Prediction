"""
Sizing con incertidumbre (intervalos bootstrap, Kelly conservador con IC,
y simulación de sensibilidad de stake).
"""
from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np
import pandas as pd

from inversion.betting.ev_calculator import (
    KELLY_EV_FRACTION,
    MAX_STAKE_PCT,
    kelly_pct_conservative,
)
from inversion.models.audit_metrics import bootstrap_delta_ic


__all__ = [
    "ic_confidence_multiplier",
    "intervals_by_group",
    "kelly_pct_ic_conservative",
    "simulate_stake_sensitivity",
]


def ic_confidence_multiplier(ic_lo: float, ic_hi: float) -> float:
    """Convierte IC de ΔBrier (modelo−mercado, negativo = mejor) en multiplicador.

    - cualquier NaN → 1.0
    - ic_hi < 0 → 1.0 (ventaja probada incluso en el peor caso)
    - ic_lo < 0 <= ic_hi → 0.5 (incierto: recorta a la mitad)
    - ic_lo >= 0 → 0.0 (sin ventaja probada)
    """
    if not (np.isfinite(ic_lo) and np.isfinite(ic_hi)):
        return 1.0
    ic_lo_f = float(ic_lo)
    ic_hi_f = float(ic_hi)
    if ic_hi_f < 0.0:
        return 1.0
    if ic_lo_f < 0.0 <= ic_hi_f:
        return 0.5
    if ic_lo_f >= 0.0:
        return 0.0
    return 1.0


def intervals_by_group(
    df: pd.DataFrame,
    group_cols: Sequence[str] | str = ("league",),
    p_model_col: str = "p_model",
    p_market_col: str = "p_market",
    y_col: str = "y",
    n_boot: int = 1000,
    block: int = 10,
) -> pd.DataFrame:
    """Calcula intervalos bootstrap de ΔBrier por grupo."""
    if isinstance(group_cols, str):
        group_cols = (group_cols,)
    group_cols = tuple(group_cols)

    rows = []
    for name, g in df.groupby(list(group_cols), dropna=False):
        if not isinstance(name, tuple):
            name = (name,)
        p_model = g[p_model_col].to_numpy(dtype=float)
        p_market = g[p_market_col].to_numpy(dtype=float)
        y_true = g[y_col].to_numpy(dtype=float)
        n = int(len(g))
        if n < 2:
            rows.append(
                {
                    **{c: v for c, v in zip(group_cols, name)},
                    "n": n,
                    "delta_brier": float("nan"),
                    "ic_lo": float("nan"),
                    "ic_hi": float("nan"),
                    "beats": False,
                }
            )
            continue
        delta_brier = float(np.mean((p_model - y_true) ** 2) - np.mean((p_market - y_true) ** 2))
        ic_lo, ic_hi = bootstrap_delta_ic(
            p_model, p_market, y_true, n_boot=n_boot, block=block
        )
        beats = bool(np.isfinite(ic_hi) and ic_hi < 0.0)
        rows.append(
            {
                **{c: v for c, v in zip(group_cols, name)},
                "n": n,
                "delta_brier": delta_brier,
                "ic_lo": float(ic_lo) if np.isfinite(ic_lo) else float("nan"),
                "ic_hi": float(ic_hi) if np.isfinite(ic_hi) else float("nan"),
                "beats": beats,
            }
        )
    out = pd.DataFrame(rows)
    # ensure column order
    cols = list(group_cols) + ["n", "delta_brier", "ic_lo", "ic_hi", "beats"]
    return out[cols]


def kelly_pct_ic_conservative(
    p_model,
    p_implied,
    odds,
    ic_lo,
    ic_hi,
    fraction: float = KELLY_EV_FRACTION,
    max_pct: float = MAX_STAKE_PCT,
    confidence: str = "MEDIA",
    league: str = "",
) -> float:
    base = kelly_pct_conservative(
        p_model,
        p_implied,
        odds,
        fraction=fraction,
        max_pct=max_pct,
        confidence=confidence,
        league=league,
    )
    mult = ic_confidence_multiplier(ic_lo, ic_hi)
    return float(base * mult)


def simulate_stake_sensitivity(
    bets: pd.DataFrame,
    fractions: Iterable[float] = (0.05, 0.10, 0.125, 0.15, 0.25),
    modes: Iterable[str] = ("kelly_conservative", "kelly_ic_conservative"),
    initial_bankroll: float = 1.0,
) -> pd.DataFrame:
    bets_df = bets.copy()
    fractions_list = list(fractions)
    modes_list = list(modes)

    rows = []
    for frac in fractions_list:
        for mode in modes_list:
            bankroll = float(initial_bankroll)
            peak = bankroll
            max_dd = 0.0
            total_stake = 0.0
            pnl_total = 0.0
            n_bets = 0
            for _, bet in bets_df.iterrows():
                p_model = bet["p_model"]
                p_implied = bet["p_implied"]
                odds = bet["odds"]
                won = bool(bet["won"])
                league = bet.get("league", "") if "league" in bets_df.columns else ""
                if pd.isna(league):
                    league = ""
                if mode == "kelly_conservative":
                    stake_pct = kelly_pct_conservative(
                        p_model,
                        p_implied,
                        odds,
                        fraction=frac,
                        max_pct=MAX_STAKE_PCT,
                        league=str(league),
                    )
                elif mode == "kelly_ic_conservative":
                    ic_lo = bet.get("ic_lo", float("nan"))
                    ic_hi = bet.get("ic_hi", float("nan"))
                    if pd.isna(ic_lo):
                        ic_lo = float("nan")
                    if pd.isna(ic_hi):
                        ic_hi = float("nan")
                    stake_pct = kelly_pct_ic_conservative(
                        p_model,
                        p_implied,
                        odds,
                        ic_lo,
                        ic_hi,
                        fraction=frac,
                        max_pct=MAX_STAKE_PCT,
                        league=str(league),
                    )
                else:
                    stake_pct = 0.0
                if stake_pct <= 0 or bankroll <= 0:
                    n_bets += 1
                    continue
                stake = stake_pct * bankroll
                if stake < 0:
                    stake = 0.0
                total_stake += float(stake)
                if won:
                    bet_pnl = stake * (odds - 1.0)
                else:
                    bet_pnl = -stake
                pnl_total += float(bet_pnl)
                bankroll += float(bet_pnl)
                if bankroll > peak:
                    peak = bankroll
                dd = (peak - bankroll) / peak if peak > 0 else 0.0
                if dd > max_dd:
                    max_dd = dd
                n_bets += 1
            yield_res = (pnl_total / total_stake) if total_stake > 0 else 0.0
            roi_res = pnl_total / initial_bankroll if initial_bankroll > 0 else 0.0
            rows.append(
                {
                    "fraction": frac,
                    "mode": mode,
                    "n_bets": n_bets,
                    "total_stake": float(total_stake),
                    "pnl": float(pnl_total),
                    "final_bankroll": float(bankroll),
                    "yield": float(yield_res),
                    "roi": float(roi_res),
                    "max_drawdown": float(max_dd),
                }
            )
    out = pd.DataFrame(rows)
    return out
