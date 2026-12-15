"""
range_volatility.py — OHLC range-based volatility estimators.

New estimators (Parkinson, Garman-Klass, Rogers-Satchell, Yang-Zhang)
that exploit the high/low range of each bar, which the close-to-close
volatility in ``volatility.py`` / ``market_features.py`` ignores. They
are trailing only: bar ``t`` uses bars up to ``t`` (no look-ahead).

Units: **per-bar** volatility, i.e. ``sqrt(per-bar variance)`` in
log-return units, *not* annualized. This matches the existing
``volatility_{w}`` / ``vol_{w}d`` features (rolling std of per-bar
returns). To annualize, multiply by ``sqrt(252)`` for daily bars.
The semivariance ratio is dimensionless.

Formulas (per bar ``t`` with open ``O``, high ``H``, low ``L``, close
``C``; all logs are natural):

- Parkinson: ``p_t = ln(H/L)^2 / (4 ln 2)``; window variance is the
  trailing mean of ``p_t``.
- Garman-Klass: ``gk_t = 0.5 ln(H/L)^2 - (2 ln 2 - 1) ln(C/O)^2``;
  window variance is the trailing mean of ``gk_t`` (clipped at 0).
- Rogers-Satchell: ``rs_t = ln(H/C) ln(H/O) + ln(L/C) ln(L/O)``;
  window variance is the trailing mean of ``rs_t`` (clipped at 0).
  Drift-robust, unlike Parkinson/Garman-Klass.
- Yang-Zhang: ``sigma^2 = sigma_o^2 + k sigma_c^2 + (1-k) sigma_RS^2``
  with overnight returns ``ln(O_t / C_{t-1})``, open-to-close returns
  ``ln(C_t / O_t)`` (both *sample* variances, ddof=1, over the window),
  ``sigma_RS^2`` the Rogers-Satchell mean above, and
  ``k = 0.34 / (1.34 + (w+1)/(w-1))`` for window length ``w``.
- Semivariance ratio: from close log returns ``r_t = ln(C_t/C_{t-1})``,
  rolling means of ``r_t^2`` over down bars (``r_t < 0``) vs up bars
  (``r_t > 0``); ratio is downside/upside (``> 1``: downside-dominated).
  A zero upside mean yields NaN, never inf.

Guards: non-positive prices are masked to NaN before any log (so
``log(0)`` never occurs), variance estimates are clipped at 0 before
the square root, and infinities are replaced by NaN. On a constant
price series every volatility is 0.0 and the semivariance ratio is
NaN (0/0). If any of ``open``/``high``/``low``/``price_col`` is
missing, a copy of the input is returned unchanged.

Warmup: Parkinson/Garman-Klass/Rogers-Satchell need ``w`` bars.
Yang-Zhang and the semivariance ratio also consume the previous
close, so their first overnight/return value is NaN and they need
``w`` valid values: first defined at bar index ``w`` (0-based).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

_LN2 = float(np.log(2.0))


def _positive(series: pd.Series) -> pd.Series:
    """Coerce to numeric and mask non-positive values (log guard)."""
    s = pd.to_numeric(series, errors="coerce")
    return s.where(s > 0)


def _sqrt_clipped(variance: pd.Series) -> pd.Series:
    return np.sqrt(variance.clip(lower=0.0))


def add_range_volatility_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = (5, 20, 60),
    price_col: str = "close",
) -> pd.DataFrame:
    """Add trailing OHLC range-volatility features (see module docstring).

    Columns per window ``w`` (suffix ``_{w}d``): ``parkinson_vol``,
    ``garman_klass_vol``, ``rogers_satchell_vol``, ``yang_zhang_vol``
    (per-bar volatility) and ``semivar_down_up_ratio`` (dimensionless).
    """
    out = df.copy()
    required = ("open", "high", "low", price_col)
    if any(col not in out.columns for col in required):
        return out

    o = _positive(out["open"])
    h = _positive(out["high"])
    low = _positive(out["low"])
    c = _positive(out[price_col])
    prev_c = c.shift(1)

    ln_hl = np.log(h / low)
    ln_co = np.log(c / o)
    ln_hc = np.log(h / c)
    ln_ho = np.log(h / o)
    ln_lc = np.log(low / c)
    ln_lo = np.log(low / o)

    parkinson_bar = ln_hl**2 / (4.0 * _LN2)
    garman_klass_bar = 0.5 * ln_hl**2 - (2.0 * _LN2 - 1.0) * ln_co**2
    rogers_satchell_bar = ln_hc * ln_ho + ln_lc * ln_lo

    overnight = np.log(o / prev_c)  # first row NaN: no previous close
    close_logret = np.log(c / prev_c)
    ret_sq = close_logret**2
    downside_sq = ret_sq.where(close_logret < 0, 0.0).where(close_logret.notna())
    upside_sq = ret_sq.where(close_logret > 0, 0.0).where(close_logret.notna())

    for w in windows:
        if w < 1:
            continue
        rs_var = rogers_satchell_bar.rolling(w).mean()
        out[f"parkinson_vol_{w}d"] = _sqrt_clipped(parkinson_bar.rolling(w).mean())
        out[f"garman_klass_vol_{w}d"] = _sqrt_clipped(garman_klass_bar.rolling(w).mean())
        out[f"rogers_satchell_vol_{w}d"] = _sqrt_clipped(rs_var)

        if w >= 2:
            k = 0.34 / (1.34 + (w + 1) / (w - 1))
            yz_var = (
                overnight.rolling(w).var()
                + k * ln_co.rolling(w).var()
                + (1.0 - k) * rs_var
            )
        else:  # k is undefined for w == 1; keep the column, all NaN
            yz_var = pd.Series(np.nan, index=out.index, dtype=float)
        out[f"yang_zhang_vol_{w}d"] = _sqrt_clipped(yz_var)

        down_mean = downside_sq.rolling(w).mean()
        up_mean = upside_sq.rolling(w).mean()
        out[f"semivar_down_up_ratio_{w}d"] = down_mean / up_mean.replace(0.0, np.nan)

    new_cols = [col for col in out.columns if col not in df.columns]
    out[new_cols] = out[new_cols].replace([np.inf, -np.inf], np.nan)
    return out
