"""topk_strategy.py - opt-in top-k cross-sectional allocation helper.

Derived from the PAPER-0489-style multi-period discipline (a fixed rebalance
schedule with holding in between) plus the cross-sectional top-k experiment in
``docs/research/topk_allocation_ab_report.md``. Not wired anywhere: see
``TopKAllocator`` for the caveats that keep it out of production.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

REBALANCE_EVERY = {"daily": 1, "weekly": 5}
"""Rows between rebalances: ``weekly`` = every 5 trading rows from the first."""

WEIGHT_SCHEMES = ("equal",)
"""Implemented schemes; the experiment's ``probw`` arm did not clear the bar."""


@dataclass
class TopKAllocator:
    """Rank the cross-section by probability and hold the top-k names.

    Derived from the PAPER-0489-style multi-period discipline (a fixed
    rebalance schedule, holding the selection in between) and the
    cross-sectional top-k experiment in
    ``docs/research/topk_allocation_ab_report.md``.

    **Promoted by user decision (2026-12-17).** The experiment found no
    variant that cleared its pre-stated materiality bar: the best variant
    (``top2_weekly``) improved the mean net/fold (0.0860 vs baseline 0.0093)
    but not the tail - worst fold -0.4659 vs -0.2321 for equal-weight buy &
    hold - and the ranking did not clear the random top-k control (minimum
    Monte-Carlo p-value 0.070 against the p95 line), so the gap closure is
    concentration beta, not demonstrated selection skill. The user accepted
    that risk explicitly: ``inversion.trading.portfolio.allocate_capital``
    now uses this allocator by default when probabilities are supplied
    (equal-weight fallback otherwise). Treat any capital use as paper-only
    until the promotion gate in ``docs/research/fund_mandate.md`` passes.

    Weights ``w_t`` are formed with information up to date ``t`` only and are
    meant to earn the ``t -> t+1`` return.

    Args:
        k: number of names held, clipped to the number of columns.
        rebalance: ``"weekly"`` (every 5 rows starting at the first: rows
            ``0, 5, 10, ...``) or ``"daily"`` (every row).
        min_hold_days: a held name is only swapped out on a rebalance date
            once it has been held at least this many rows (0 = plain
            re-ranking, as in the experiment's ``top{k}_weekly`` /
            ``top{k}_daily``).
        weight_scheme: only ``"equal"`` (1/k each). The experiment's
            probability-weighted arm (``probw``) is deliberately not ported:
            the report is the source of truth and no variant passed.
        cash_if_below: ``None`` means always invested. If a float threshold is
            given, every date whose whole probability row is strictly below it
            targets all cash (weights 0). This is a plain user threshold, not
            the experiment's per-ticker train-only break-even ``p*`` (that
            needed each fold's train window and is out of scope here).
        cost_per_side: cost per unit of traded notional (15 bps by default,
            ``0.0015 x |dw|`` - the experiment's accounting).

    Ties keep column order; sort ``proba_frame`` columns alphabetically to get
    the experiment's alphabetical tie-break.
    """

    k: int = 2
    rebalance: str = "weekly"
    min_hold_days: int = 0
    weight_scheme: str = "equal"
    cash_if_below: float | None = None
    cost_per_side: float = 0.0015

    def __post_init__(self) -> None:
        if self.k < 1:
            raise ValueError(f"k must be >= 1, got {self.k}")
        if self.rebalance not in REBALANCE_EVERY:
            raise ValueError(
                f"rebalance must be one of {sorted(REBALANCE_EVERY)}, got {self.rebalance!r}"
            )
        if self.min_hold_days < 0:
            raise ValueError(f"min_hold_days must be >= 0, got {self.min_hold_days}")
        if self.weight_scheme not in WEIGHT_SCHEMES:
            raise ValueError(
                f"weight_scheme must be one of {list(WEIGHT_SCHEMES)}, got {self.weight_scheme!r}"
            )
        if self.cost_per_side < 0:
            raise ValueError(f"cost_per_side must be >= 0, got {self.cost_per_side}")

    # ------------------------------------------------------------------
    # Weights
    # ------------------------------------------------------------------
    def weights(self, proba_frame: pd.DataFrame) -> pd.DataFrame:
        """Target weights per date: top-k by probability, equal weight.

        Args:
            proba_frame: dates x tickers, each cell ``P(up)`` for that ticker
                on that date (the convention of ``signals.py``).

        Returns:
            Same shape as ``proba_frame``. Each row sums to 1 (or to 0 on a
            cash date) and has exactly ``min(k, n_tickers)`` nonzero entries
            equal to ``1/k``.

        Raises:
            ValueError: on missing/non-finite probabilities.
        """
        proba = _as_proba(proba_frame)
        n_dates, n_cols = proba.shape
        out = pd.DataFrame(0.0, index=proba.index, columns=proba.columns)
        if n_dates == 0 or n_cols == 0:
            return out

        values = proba.to_numpy(dtype=float)
        k = min(self.k, n_cols)
        every = REBALANCE_EVERY[self.rebalance]
        held: dict[int, int] = {}  # column -> row index where it entered
        for t in range(n_dates):
            if t % every == 0:
                ranked = [int(i) for i in np.argsort(-values[t], kind="stable")]
                if self.min_hold_days > 0:
                    wanted = set(ranked[:k])
                    for name in list(held):
                        if name not in wanted and (t - held[name]) >= self.min_hold_days:
                            del held[name]
                else:
                    held = {}
                for name in ranked:
                    if len(held) >= k:
                        break
                    if name not in held:
                        held[name] = t
            if self.cash_if_below is not None and bool(np.all(values[t] < self.cash_if_below)):
                continue  # cash date: the held selection keeps ageing, target is 0
            for name in held:
                out.iat[t, name] = 1.0 / k
        return out

    # ------------------------------------------------------------------
    # Backtest
    # ------------------------------------------------------------------
    def backtest(self, prices: pd.DataFrame, proba_frame: pd.DataFrame) -> dict[str, Any]:
        """Apply the weights to next-day returns, net of per-side costs.

        The decision at close of date ``t`` sets ``w_t``, which earns the
        ``t -> t+1`` simple return (no lookahead). The last date has no
        next-day return in the series, so it is not scored and its trade is
        not charged (no liquidation cost, as in the experiment). Costs are
        ``cost_per_side x |w_t - w_{t-1}|`` summed over assets, with
        ``w_{-1} = 0`` (the series starts flat). Per-period net returns
        compound into the equity curve.

        Args:
            prices: close prices, same dates and tickers as ``proba_frame``
                (reindexed onto it), strictly positive.
            proba_frame: dates x tickers probabilities, as in ``weights``.

        Returns:
            Dict with ``equity_curve`` (Series indexed by every date except
            the last), ``net_return`` (final equity - 1), ``gross_return``
            (same but without costs), ``cost`` (sum of per-period costs),
            ``turnover`` (total ``sum |dw|``, 1.0 = one full portfolio side),
            ``trades`` (asset-date pairs with a nonzero weight change) and
            ``max_drawdown`` (negative number, 0.0 = no drawdown).

        Raises:
            ValueError: on non-finite probabilities, or prices that do not
                cover the frame / are not strictly positive.
        """
        proba = _as_proba(proba_frame)
        px = pd.DataFrame(prices).reindex(index=proba.index, columns=proba.columns)
        if px.isna().any().any():
            raise ValueError("prices must cover every date and ticker in proba_frame")
        price_values = px.to_numpy(dtype=float)
        if np.any(price_values <= 0):
            raise ValueError("prices must be strictly positive")

        weights = self.weights(proba).to_numpy(dtype=float)
        n_dates, n_cols = weights.shape
        empty = {
            "equity_curve": pd.Series(dtype=float),
            "net_return": 0.0,
            "gross_return": 0.0,
            "cost": 0.0,
            "turnover": 0.0,
            "trades": 0,
            "max_drawdown": 0.0,
        }
        if n_dates < 2:
            return empty

        returns = price_values[1:] / price_values[:-1] - 1.0  # returns[t] = t -> t+1
        w_dec = weights[:-1]  # decisions that have a next-day return
        prev = np.vstack([np.zeros((1, n_cols)), w_dec[:-1]])
        d_weights = w_dec - prev

        gross = (w_dec * returns).sum(axis=1)
        cost = np.abs(d_weights).sum(axis=1) * self.cost_per_side
        net = gross - cost
        equity = np.cumprod(1.0 + net)

        equity_full = np.concatenate([[1.0], equity])
        peak = np.maximum.accumulate(equity_full)
        max_drawdown = float(np.min(equity_full / peak - 1.0))

        return {
            "equity_curve": pd.Series(equity, index=proba.index[:-1], name="equity"),
            "net_return": float(equity[-1] - 1.0),
            "gross_return": float(np.cumprod(1.0 + gross)[-1] - 1.0),
            "cost": float(cost.sum()),
            "turnover": float(np.abs(d_weights).sum()),
            "trades": int(np.count_nonzero(np.abs(d_weights) > 1e-12)),
            "max_drawdown": max_drawdown,
        }


def _as_proba(proba_frame: pd.DataFrame) -> pd.DataFrame:
    """Validate a probabilities frame: numeric, unique columns, finite values."""
    proba = pd.DataFrame(proba_frame).astype(float)
    if proba.columns.duplicated().any():
        raise ValueError("proba_frame columns must be unique tickers")
    if not proba.empty and not np.all(np.isfinite(proba.to_numpy(dtype=float))):
        raise ValueError("proba_frame must not contain NaN/inf probabilities")
    return proba
