"""
market_features.py — Features de mercado para predicción de acciones.

Adaptado de edgebet para trading/inversión.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def add_market_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features de mercado basadas en datos de trading.
    
    Args:
        df: DataFrame con columnas 'close', 'volume', 'returns'
    
    Returns:
        DataFrame con features añadidas
    """
    df = df.copy()
    
    # Media móvil de rendimientos
    df['returns_ma_5'] = df['returns'].rolling(5).mean()
    df['returns_ma_20'] = df['returns'].rolling(20).mean()
    
    # Volatilidad rolling
    df['volatility_5'] = df['returns'].rolling(5).std()
    df['volatility_20'] = df['returns'].rolling(20).std()
    
    # Ratio volumen relativo
    df['volume_ma_20'] = df['volume'].rolling(20).mean()
    df['volume_ratio'] = df['volume'] / df['volume_ma_20']
    
    return df


def add_technical_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features técnicas (RSI, MACD, Bollinger Bands).
    
    Args:
        df: DataFrame con columna 'close'
    
    Returns:
        DataFrame con features técnicas añadidas
    """
    df = df.copy()
    
    # RSI (Relative Strength Index)
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df['rsi'] = 100 - (100 / (1 + rs))
    
    # MACD
    ema_12 = df['close'].ewm(span=12).mean()
    ema_26 = df['close'].ewm(span=26).mean()
    df['macd'] = ema_12 - ema_26
    df['macd_signal'] = df['macd'].ewm(span=9).mean()
    df['macd_histogram'] = df['macd'] - df['macd_signal']
    
    # Bollinger Bands
    df['bb_middle'] = df['close'].rolling(20).mean()
    df['bb_std'] = df['close'].rolling(20).std()
    df['bb_upper'] = df['bb_middle'] + 2 * df['bb_std']
    df['bb_lower'] = df['bb_middle'] - 2 * df['bb_std']
    df['bb_position'] = (df['close'] - df['bb_lower']) / (df['bb_upper'] - df['bb_lower'])
    
    return df


def add_fundamental_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Añade features fundamentales (P/E, P/B, etc.).
    
    Args:
        df: DataFrame con columnas fundamentales
    
    Returns:
        DataFrame con features fundamentales añadidas
    """
    df = df.copy()
    
    # Ratio P/E relativo
    if 'pe_ratio' in df.columns and 'sector_pe' in df.columns:
        df['pe_relative'] = df['pe_ratio'] / df['sector_pe']
    
    # Ratio P/B relativo
    if 'pb_ratio' in df.columns and 'sector_pb' in df.columns:
        df['pb_relative'] = df['pb_ratio'] / df['sector_pb']
    
    # Yield relativo
    if 'dividend_yield' in df.columns and 'sector_yield' in df.columns:
        df['yield_relative'] = df['dividend_yield'] / df['sector_yield']
    
    return df


def add_predictability_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = (20, 60),
    return_col: str = "returns",
) -> pd.DataFrame:
    """Rolling local predictability proxies (no look-ahead).

    Lightweight adaptation of Giai Gianetto et al. (1212.2758v1): the paper
    measures local predictability/sensitivity of financial returns and finds a
    link with volatility. We expose cheap rolling proxies that an RF can use as
    regime features: return autocorrelation (mean-reversion vs momentum),
    sign-autocorrelation (directional predictability), and a variance-ratio
    proxy (random-walk deviation). All use past-only rolling windows.
    """
    out = df.copy()
    if return_col not in out.columns:
        return out
    r = pd.to_numeric(out[return_col], errors="coerce")
    sign = np.sign(r).replace(0.0, np.nan)
    for w in windows:
        minp = max(10, w // 2)
        # lag-1 autocorrelation of returns (predictability / mean reversion)
        out[f"return_autocorr_{w}d"] = r.rolling(w, min_periods=minp).apply(
            lambda x: float(pd.Series(x).autocorr(lag=1)) if len(pd.Series(x).dropna()) > 3 else np.nan,
            raw=False,
        )
        # sign autocorrelation: directional persistence
        out[f"sign_autocorr_{w}d"] = sign.rolling(w, min_periods=minp).apply(
            lambda x: float(pd.Series(x).autocorr(lag=1)) if len(pd.Series(x).dropna()) > 3 else np.nan,
            raw=False,
        )
        # variance-ratio proxy: Var(k-day) / (k*Var(1-day)); deviations from 1
        # indicate trend/mean-reversion. use k=5 for short horizon relevance.
        k = 5 if w >= 20 else 2
        var1 = r.rolling(w, min_periods=minp).var()
        rk = r.rolling(k, min_periods=k).sum()
        vark = rk.rolling(w, min_periods=minp).var()
        out[f"variance_ratio_{w}d"] = (vark / (k * var1.replace(0.0, np.nan))).replace([np.inf, -np.inf], np.nan)
    return out


def add_mean_reversion_features(
    df: pd.DataFrame,
    windows: tuple[int, ...] = (20, 60),
    price_col: str = "close",
) -> pd.DataFrame:
    """Rolling mean-reversion descriptors (no look-ahead).

    Lightweight adaptation of Yoon (2406.17155v1): the paper builds a sparse
    mean-reverting portfolio via SDP, which is *not* adopted here — this
    project classifies per-ticker direction, it does not trade baskets. What
    transfers is the premise that distance from a rolling mean and the speed
    of reversion (OU-style half-life) describe a regime an RF can use.
    Features per window: residual vs the rolling mean, relative distance to
    that mean, z-score, the lag-1 autocorrelation (AR(1) proxy) of the
    residual, and the implied half-life ``-ln(2)/ln(phi)`` clamped to
    ``[1, w]`` (phi <= 0 -> fastest reversion, phi >= 1 -> window cap).
    All windows are trailing: bar ``t`` only uses data up to ``t``.
    """
    out = df.copy()
    if price_col not in out.columns:
        return out
    p = pd.to_numeric(out[price_col], errors="coerce")
    for w in windows:
        rolling_mean = p.rolling(w).mean()
        rolling_std = p.rolling(w).std()
        residual = p - rolling_mean
        out[f"mr_residual_{w}d"] = residual
        out[f"mr_distance_to_mean_{w}d"] = (
            residual / rolling_mean.replace(0.0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)
        out[f"mr_zscore_{w}d"] = (
            residual / rolling_std.replace(0.0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)
        # AR(1) proxy of the residual: lag-1 autocorrelation over the window.
        # residual.shift(1) keeps every pair at or before bar t (past-only).
        phi = residual.rolling(w, min_periods=max(10, w // 2)).corr(residual.shift(1))
        out[f"mr_ar1_{w}d"] = phi.replace([np.inf, -np.inf], np.nan)
        # OU half-life from phi, clamped to [1, w] so it is always finite
        # where phi is defined (trending phi>=1 saturates at the cap).
        half_life = pd.Series(np.nan, index=out.index, dtype=float)
        half_life.loc[phi <= 0] = 1.0
        half_life.loc[phi >= 1] = float(w)
        positive = (phi > 0) & (phi < 1)
        half_life.loc[positive] = -np.log(2.0) / np.log(phi.loc[positive])
        out[f"mr_half_life_{w}d"] = half_life.clip(lower=1.0, upper=float(w))
    return out


def add_expma_slope_features(
    df: pd.DataFrame,
    price_col: str = "close",
    spans: tuple[int, ...] = (12, 26, 50),
) -> pd.DataFrame:
    """Trailing EXPMA trend-line level, tangent slope and rate of change.

    Narrowed adaptation of Han et al. (2306.07928v1): the paper's Price
    Portfolio Forecasting Model plots a long-term EXPMA trend line and uses
    its tangent slope / rate of change to forecast direction. Only those
    features are taken here — the mean-variance Monte Carlo allocation with
    transaction costs is out of scope (this project classifies per-ticker
    direction; allocation lives elsewhere). Default spans mirror the MACD
    fast/slow EMAs (12/26) plus a long 50-bar trend line, to be validated
    against the existing EMA/MACD/trend features and dropped if no lift.

    Per span ``s`` (all trailing — bar ``t`` only uses data up to ``t``):

    - ``expma_{s}``: EXPMA (EWMA) level of price.
    - ``expma_slope_{s}``: 1-bar tangent slope ``expma - expma.shift(1)``.
    - ``expma_slope_price_{s}``: slope normalized by price (relative slope).
    - ``expma_slope_std_{s}``: slope normalized by the rolling std of price
      over ``s`` bars (slope in vol units).
    - ``expma_roc_{s}``: rate of change of the EXPMA over ``s`` bars,
      ``(expma - expma.shift(s)) / expma.shift(s)``.

    Zero denominators degrade to NaN (never inf), so warmup/flat segments
    stay finite-safe for downstream models.
    """
    out = df.copy()
    if price_col not in out.columns:
        return out
    p = pd.to_numeric(out[price_col], errors="coerce")
    for s in spans:
        expma = p.ewm(span=s).mean()
        slope = expma.diff()
        out[f"expma_{s}"] = expma
        out[f"expma_slope_{s}"] = slope
        out[f"expma_slope_price_{s}"] = (
            slope / p.replace(0.0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)
        rolling_std = p.rolling(s).std()
        out[f"expma_slope_std_{s}"] = (
            slope / rolling_std.replace(0.0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)
        lagged = expma.shift(s)
        out[f"expma_roc_{s}"] = (
            (expma - lagged) / lagged.replace(0.0, np.nan)
        ).replace([np.inf, -np.inf], np.nan)
    return out
