"""relative_strength.py — Cross-sectional relative-strength features.

With a 7-ticker universe, a ticker is best described relative to its peers:
at close ``t`` every same-day close is already known, so ranking a ticker
against the others that day is not look-ahead. Every feature here is
strictly past-only: the w-day return uses closes ``t`` and ``t-w``, and the
rolling beta/correlation windows end at ``t``.

Input panel
-----------
Accepted shapes (auto-detected):

- **Long** with a ``timestamp`` or ``date`` column, ``ticker``, and either
  ``close`` or ``return``. When both exist, ``close`` wins (the w-day
  return is then a direct close ratio). Daily returns are
  ``close.pct_change()`` on the union calendar, so a missing close yields
  NaN that day *and* the next return (no multi-day return is mislabelled
  as a daily one).
- **Wide returns**: a ``timestamp``/``date`` column (or the index) plus one
  column per ticker holding daily returns. Wide values are treated as
  returns, never as prices.

Missing ticker-dates are aligned on the union of dates and tickers, and
stay NaN (they are never dropped or shifted). Duplicate (date, ticker) rows
are collapsed to the first value.

Feature definitions (per ticker-day, window ``w``)
--------------------------------------------------
Let ``R_w(i, t) = close(i, t) / close(i, t-w) - 1`` (or the compounded w-day
return when only returns are given) and let the cross-section at ``t`` be
the tickers with a non-NaN ``R_w`` that day, of size ``n``.

- ``xs_rank_{w}``: percentile of ``R_w`` in ``[0, 1]``,
  ``(average_rank - 1) / (n - 1)``. Ties share the average rank; a fully
  tied cross-section sits at 0.5.
- ``xs_spread_{w}``: ``R_w - mean(R_w)`` over the cross-section.
- ``xs_rel_{w}``: z-score ``(R_w - mean) / std(R_w)`` with sample std
  (ddof=1) — chosen over the ratio form because a ratio blows up when the
  cross-sectional mean crosses zero, while the z-score stays bounded and
  symmetric.
- ``beta_ew_{w}``: trailing beta of the ticker's daily returns against the
  equal-weight portfolio of the **other** tickers (self excluded by
  construction), ``cov(x, y) / var(y)`` (ddof=1) over the last ``w`` days.
- ``corr_ew_{w}``: trailing Pearson correlation with that same
  equal-weight index of the others.

Guards (documented, tested)
---------------------------
- ``n < 2`` for a date (single-ticker day, or all peers missing):
  ``xs_rank``/``xs_spread``/``xs_rel`` are NaN.
- Zero cross-sectional std (all tickers equal that day): ``xs_rel`` is 0.0
  for the tickers that have a value (the relative position is neutral by
  definition), never inf.
- Beta/correlation need at least ``max(2, w // 2)`` pairwise-complete days
  in the trailing window; otherwise NaN. Zero benchmark variance (or a
  constant ticker for correlation) yields NaN, never inf.
- Missing required columns (or an empty panel) return an unchanged copy.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

__all__ = ["add_relative_strength_features"]

_DATE_COLS: tuple[str, ...] = ("timestamp", "date")
_FEATURES: tuple[str, ...] = ("xs_rank", "xs_spread", "xs_rel", "beta_ew", "corr_ew")

_Extract = tuple[pd.DataFrame, Optional[pd.DataFrame], Optional[str], str]


def _extract_panel(panel: pd.DataFrame) -> Optional[_Extract]:
    """Wide daily returns (and wide closes when available) from the panel.

    Returns ``(returns, closes, date_col, layout)`` or ``None`` when the
    panel lacks the required columns. ``layout`` is ``"long"`` or ``"wide"``.
    """
    date_col = next((c for c in _DATE_COLS if c in panel.columns), None)

    if date_col is not None and "ticker" in panel.columns:
        if "close" in panel.columns:
            closes = panel.pivot_table(
                index=date_col, columns="ticker", values="close", aggfunc="first"
            )
            closes = closes.apply(pd.to_numeric, errors="coerce").sort_index()
            returns = closes.pct_change(fill_method=None)
            return returns, closes, date_col, "long"
        if "return" in panel.columns:
            returns = panel.pivot_table(
                index=date_col, columns="ticker", values="return", aggfunc="first"
            )
            returns = returns.apply(pd.to_numeric, errors="coerce").sort_index()
            return returns, None, date_col, "long"
        return None

    # Wide layout: rows are dates (column or index), columns are tickers.
    value_cols = [c for c in panel.columns if c != date_col]
    if len(value_cols) < 2:
        return None
    if date_col is None and not isinstance(panel.index, pd.DatetimeIndex):
        return None
    dates = panel[date_col] if date_col is not None else panel.index
    returns = panel[value_cols].apply(pd.to_numeric, errors="coerce")
    returns.index = pd.Index(dates, name=date_col or panel.index.name or "date")
    return returns.sort_index(), None, date_col, "wide"


def _window_returns(
    closes: Optional[pd.DataFrame], returns: pd.DataFrame, w: int
) -> pd.DataFrame:
    """w-day return per ticker-day: close ratio, or compounded daily returns."""
    if closes is not None:
        out = closes / closes.shift(w) - 1.0
    else:
        out = (1.0 + returns).rolling(w, min_periods=w).apply(np.prod, raw=True) - 1.0
    return out.replace([np.inf, -np.inf], np.nan)


def _cross_section(ret_w: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Same-day rank percentile, spread and z-score of the w-day return."""
    n = ret_w.notna().sum(axis=1)
    mean = ret_w.mean(axis=1)
    std = ret_w.std(axis=1, ddof=1)
    valid = n >= 2

    rank = ret_w.rank(axis=1, method="average")
    rank_pct = rank.sub(1.0).div((n - 1).where(valid), axis=0)

    spread = ret_w.sub(mean, axis=0)
    spread.loc[~valid, :] = np.nan

    # z-score: zero std -> neutral 0.0 (documented), <2 tickers -> NaN.
    z = ret_w.sub(mean, axis=0).div(std.where(std > 0), axis=0)
    neutral = ret_w.notna().to_numpy() & (valid & (std == 0)).to_numpy()[:, None]
    z = z.mask(neutral, 0.0)
    z.loc[~valid, :] = np.nan
    z = z.replace([np.inf, -np.inf], np.nan)

    return rank_pct, spread, z


def _rolling_beta_corr(
    returns: pd.DataFrame, w: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trailing beta/correlation vs the equal-weight index of the other tickers."""
    min_periods = max(2, w // 2)
    beta = pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
    corr = pd.DataFrame(np.nan, index=returns.index, columns=returns.columns)
    for ticker in returns.columns:
        others = returns.drop(columns=ticker)
        ew = others.mean(axis=1)  # equal-weight, self excluded, NaN if all peers NaN
        x = returns[ticker]
        pair = x.notna() & ew.notna()
        x_p = x.where(pair)
        ew_p = ew.where(pair)
        cov = x_p.rolling(w, min_periods=min_periods).cov(ew_p)
        var = ew_p.rolling(w, min_periods=min_periods).var()
        beta[ticker] = cov / var.where(var > 0)
        corr[ticker] = x_p.rolling(w, min_periods=min_periods).corr(ew_p)
    return beta, corr


def _assign_long(out: pd.DataFrame, date_col: str, features: list[tuple[str, pd.DataFrame]]) -> None:
    """Map each wide feature frame back onto the original long rows."""
    date_values = out[date_col]
    ticker_values = out["ticker"]
    for name, frame in features:
        row_pos = frame.index.get_indexer(date_values)
        col_pos = frame.columns.get_indexer(ticker_values)
        values = np.full(len(out), np.nan)
        ok = (row_pos >= 0) & (col_pos >= 0)
        values[ok] = frame.to_numpy()[row_pos[ok], col_pos[ok]]
        out[name] = values


def _assign_wide(
    out: pd.DataFrame,
    dates: pd.Index,
    date_col: Optional[str],
    features: list[tuple[str, pd.DataFrame]],
) -> None:
    """Append each feature as ``<feature>__<ticker>`` columns in input row order."""
    dates_out = out[date_col] if date_col is not None else out.index
    for name, frame in features:
        aligned = frame.reindex(dates_out)
        for ticker in aligned.columns:
            out[f"{name}__{ticker}"] = aligned[ticker].to_numpy()


def add_relative_strength_features(
    panel: pd.DataFrame,
    windows: tuple[int, ...] = (20, 60),
) -> pd.DataFrame:
    """Add cross-sectional relative-strength features per ticker-day.

    Args:
        panel: Long panel (timestamp/date, ticker, close or return) or wide
            returns (timestamp/date column or index, one column per ticker).
        windows: Trailing windows (days) for the w-day return and the
            rolling beta/correlation. Windows below 1 are skipped.

    Returns:
        A copy of ``panel`` with, per window, ``xs_rank_{w}``,
        ``xs_spread_{w}``, ``xs_rel_{w}``, ``beta_ew_{w}`` and
        ``corr_ew_{w}`` appended (long layout), or
        ``<feature>__<ticker>`` columns (wide layout). Missing required
        columns return an unchanged copy. See the module docstring for
        definitions and guards.
    """
    out = panel.copy()
    if not isinstance(panel, pd.DataFrame) or panel.empty:
        return out

    extracted = _extract_panel(panel)
    if extracted is None:
        return out
    returns, closes, date_col, layout = extracted

    features: list[tuple[str, pd.DataFrame]] = []
    for w in windows:
        w = int(w)
        if w < 1 or returns.shape[1] == 0:
            continue
        w_ret = _window_returns(closes, returns, w)
        rank_pct, spread, z = _cross_section(w_ret)
        beta, corr = _rolling_beta_corr(returns, w)
        frames = (rank_pct, spread, z, beta, corr)
        features.extend((f"{name}_{w}", frame) for name, frame in zip(_FEATURES, frames))

    if not features:
        return out
    if layout == "long":
        assert date_col is not None
        _assign_long(out, date_col, features)
    else:
        _assign_wide(out, returns.index, date_col, features)
    return out
