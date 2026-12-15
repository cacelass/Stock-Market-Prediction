"""
candle_features.py — Candle-shape and gap features from OHLC bars.

Each bar is summarised by where its body and shadows sit inside its own
range, where the close lands inside the range, how it gaps from the
previous close, whether that gap was traded through again, and how its
range compares with its recent trailing range. All features are trailing:
bar ``t`` only uses data up to ``t`` (the gap features use bars ``t-1``
and ``t``), so there is no look-ahead.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

_OHLC_COLS = ("open", "high", "low", "close")

# Magnitude cap for the signed direction streak (see below).
_STREAK_CAP = 10


def add_candle_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = (5, 20),
) -> pd.DataFrame:
    """Candle-shape, gap and range features from OHLC data (no look-ahead).

    Per bar, with ``rng = high - low`` (all ratios assume sane OHLC, i.e.
    ``low <= open, close <= high``; invalid bars simply produce
    out-of-range ratios rather than being repaired):

    - ``body_ratio``: ``|close - open| / rng`` — body size as a share of
      the range (0 for a doji, 1 for a full-range body).
    - ``upper_shadow_ratio``: ``(high - max(open, close)) / rng``.
    - ``lower_shadow_ratio``: ``(min(open, close) - low) / rng``. On a sane
      bar the three ratios above partition the range and sum to 1.
    - ``close_location_value``: ``(close - low) / rng``, raw in ``[0, 1]``
      (0 = close at the low, 1 = close at the high). Not centred: a tree
      model splits identically on a shifted feature.
    - ``gap_open``: ``open / prev_close - 1`` — overnight/opening gap vs
      the previous bar's close. NaN on the first bar.
    - ``gap_filled``: 1.0 if the previous close lies inside this bar's
      ``[low, high]`` range (the gap was traded through again intraday),
      else 0.0. A simple same-bar proxy — it cannot tell whether the
      level was visited before or after the open. NaN on the first bar.
    - ``range_expansion_{w}d`` per window ``w`` in ``windows``:
      ``rng / rolling_mean(rng, w)`` over the trailing ``w`` bars
      including the current one (full window required, warmup is NaN) —
      range-breakout pressure vs the recent norm.
    - ``direction_streak``: signed run length of consecutive close-to-close
      moves: ``+k`` after ``k`` strictly rising closes, ``-k`` after ``k``
      strictly falling closes, 0 on a flat step (which resets the run).
      The magnitude is capped at ``_STREAK_CAP`` (10). NaN on the first
      bar and after any missing close (the run restarts from the next
      defined step).

    Zero-range guard: bars with ``rng <= 0`` (flat/invalid) yield NaN for
    the four range ratios, following the project convention that zero
    denominators degrade to NaN — never inf. Same for a zero previous
    close in ``gap_open`` and a zero trailing-mean range in
    ``range_expansion_{w}d``. Non-numeric OHLC values coerce to NaN and
    +/-inf inputs are treated as NaN.

    If any of ``open``/``high``/``low``/``close`` is missing, returns an
    unchanged copy of ``df`` (no partial features).
    """
    out = df.copy()
    if any(col not in out.columns for col in _OHLC_COLS):
        return out

    def _num(col: str) -> pd.Series:
        return pd.to_numeric(out[col], errors="coerce").replace(
            [np.inf, -np.inf], np.nan
        )

    o, h, low, c = _num("open"), _num("high"), _num("low"), _num("close")

    rng = h - low
    safe_range = rng.where(rng > 0)  # zero/invalid range -> NaN ratios
    body_top = pd.Series(np.maximum(o, c), index=out.index)
    body_bottom = pd.Series(np.minimum(o, c), index=out.index)

    def _ratio(numerator: pd.Series) -> pd.Series:
        return (numerator / safe_range).replace([np.inf, -np.inf], np.nan)

    out["body_ratio"] = _ratio((c - o).abs())
    out["upper_shadow_ratio"] = _ratio(h - body_top)
    out["lower_shadow_ratio"] = _ratio(body_bottom - low)
    out["close_location_value"] = _ratio(c - low)

    prev_close = c.shift(1)
    out["gap_open"] = (
        o / prev_close.replace(0.0, np.nan) - 1.0
    ).replace([np.inf, -np.inf], np.nan)
    gap_filled = ((low <= prev_close) & (prev_close <= h)).astype(float)
    out["gap_filled"] = gap_filled.where(
        prev_close.notna() & low.notna() & h.notna()
    )

    for w in windows:
        rolling_mean_range = rng.rolling(w).mean()
        out[f"range_expansion_{w}d"] = (
            rng / rolling_mean_range.replace(0.0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)

    out["direction_streak"] = _direction_streak(c)
    return out


def _direction_streak(close: pd.Series) -> pd.Series:
    """Signed run length of close-to-close steps, capped at +/-_STREAK_CAP."""
    steps = np.sign(close.diff())  # NaN first bar / after a missing close
    streak = np.full(len(close), np.nan)
    run = 0
    for i, step in enumerate(steps):
        if pd.isna(step):
            run = 0
            continue
        if step > 0:
            run = run + 1 if run > 0 else 1
        elif step < 0:
            run = run - 1 if run < 0 else -1
        else:  # flat close resets the run
            run = 0
        streak[i] = float(np.clip(run, -_STREAK_CAP, _STREAK_CAP))
    return pd.Series(streak, index=close.index, name="direction_streak")
