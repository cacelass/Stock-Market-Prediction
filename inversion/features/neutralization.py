"""neutralization.py — Same-day cross-sectional market neutralization.

Narrow adaptation of the market-neutralization module in Wei, Dai & Lin
(arXiv 2210.12462v1, PAPER-0632): the paper's deep graph-attention factor
learner does not transfer to a 7-ticker universe, but neutralizing features
across tickers does. For a pooled panel each feature is expressed relative
to the same-day cross-section (all tickers traded that day), so a pooled
model learns relative — not absolute — levels.

Why this is not lookahead
--------------------------
The neutralized value of row ``(t, i)`` uses only feature values of tickers
on the same day ``t``: no row from ``t+1`` or later, no target, no rolling
window. At close ``t`` every ticker's day-``t`` features are already known,
so the cross-section is available at prediction time. Two caveats belong to
the caller: the input ``feature_cols`` must themselves be computed from data
available at ``t`` (neutralization cannot de-leak a leaky input), and
``group_col`` must be a common trading-day key shared by all tickers (exact
intraday timestamps that differ per ticker would form singleton groups).

Groups with fewer than two non-NaN values (single-ticker days, constant
cross-sections) yield 0.0 for z-scores instead of NaN/inf: relative to a
cross-section of one, there is nothing to rank.
"""

from __future__ import annotations

import pandas as pd

__all__ = ["neutralize_cross_section"]

_METHODS = ("demean", "zscore")


def neutralize_cross_section(
    df: pd.DataFrame,
    feature_cols: list[str],
    *,
    group_col: str = "date",
    ticker_col: str = "ticker",
    method: str = "demean",
    suffix: str = "_neut",
    replace: bool = False,
) -> pd.DataFrame:
    """Return a copy of ``df`` with cross-sectionally neutralized features.

    Args:
        df: Pooled panel with one row per (day, ticker).
        feature_cols: Numeric feature columns to neutralize.
        group_col: Day key defining the cross-section (e.g. ``"date"`` or,
            in ``inversion/models/pooled.py``, ``"timestamp"``).
        ticker_col: Ticker identity column. Required so a malformed
            (non-panel) frame fails loudly instead of being grouped blindly;
            the transform itself groups by ``group_col`` only.
        method: ``"demean"`` subtracts the same-day cross-sectional mean;
            ``"zscore"`` additionally divides by the same-day sample std
            (ddof=1), so each day's z-scores have sample std 1.
        suffix: Suffix for the added columns when ``replace=False``.
        replace: If True, overwrite ``feature_cols`` in the returned copy
            instead of adding ``<col><suffix>`` columns.

    Returns:
        A copy of ``df`` (input never mutated, row order/index preserved)
        with neutralized columns added or replacing the originals.
        NaN inputs stay NaN; same-day statistics skip them.

    Raises:
        ValueError: Unknown ``method``, empty ``feature_cols``, or missing
            ``group_col``/``ticker_col``/feature columns.
    """
    if method not in _METHODS:
        raise ValueError(f"method must be one of {_METHODS}, got {method!r}")
    cols = list(dict.fromkeys(feature_cols))
    if not cols:
        raise ValueError("feature_cols must not be empty")
    missing = [c for c in [group_col, ticker_col, *cols] if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")

    out = df.copy()
    grouped = out.groupby(group_col, sort=False)
    for col in cols:
        mean = grouped[col].transform("mean")
        if method == "demean":
            neutral = out[col] - mean
        else:
            std = grouped[col].transform("std")  # sample std, ddof=1
            safe_std = std.where(std > 0)
            neutral = (out[col] - mean) / safe_std
            # Non-NaN value in a degenerate group (std 0/undefined, e.g. a
            # single-ticker day) is neutral by definition: 0.0, not NaN.
            # NaN inputs keep neutral=NaN because this mask requires notna.
            neutral = neutral.mask(out[col].notna() & safe_std.isna(), 0.0)
        out[col if replace else f"{col}{suffix}"] = neutral
    return out
