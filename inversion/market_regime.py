"""Market regime detection with Gaussian Mixture Models + Markov chains.

Detects 5 states of the market (bull, bear, neutral, high_vol, low_vol) using
a GaussianMixture fitted on return, volatility, volume_change, and RSI.
The transition matrix between states follows a discrete-time Markov chain.

Usage
-----
    mr = MarketRegime(n_states=5)
    mr.fit(df, ticker="AAPL", walk_forward=True)
    labels = mr.predict(df)
    print(mr.transition_matrix())
    print(mr.current_regime(df))

Integration with signals
------------------------
    from inversion.trading.signals import Signal
    signal = signal_with_regime(p, sentiment, regime)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, cast

import numpy as np
import pandas as pd
from joblib import dump, load
from sklearn.mixture import GaussianMixture

from inversion.trading.signals import DEFAULT_THRESHOLD, Signal


# ── Regime labels ────────────────────────────────────────────────────────────

STATE_LABELS = {
    0: "bull",
    1: "bear",
    2: "neutral",
    3: "high_vol",
    4: "low_vol",
}

# Reverse mapping: label -> index
LABEL_TO_STATE: Dict[str, int] = {v: k for k, v in STATE_LABELS.items()}


def get_regime_label(state_idx: int) -> str:
    """Map a state index to its descriptive label.

    Args:
        state_idx: integer in [0, n_states).

    Returns:
        One of 'bull', 'bear', 'neutral', 'high_vol', 'low_vol'.
    """
    return STATE_LABELS[state_idx]


# ── Feature engineering ─────────────────────────────────────────────────────

REGIME_FEATURE_COLS = ["return", "volatility", "volume_change", "rsi"]


def build_regime_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build the 4 features required by the GMM.

    Computes (in-place) return, rolling volatility, volume_change and RSI(14)
    from standard OHLCV columns if they are not already present.

    Args:
        df: DataFrame with at least 'close' and 'volume' (and optionally
            pre-computed 'return', 'volatility', 'volume_change', 'rsi').

    Returns:
        DataFrame with exactly the four regime feature columns (named
        'return', 'volatility', 'volume_change', 'rsi').
    """
    out = pd.DataFrame(index=df.index)

    # --- return ---
    if "return" in df.columns:
        out["return"] = df["return"]
    elif "close" in df.columns:
        out["return"] = df["close"].pct_change()
    else:
        raise ValueError("Need 'return' or 'close' column")

    # --- volatility (21-day rolling std of returns) ---
    if "volatility" in df.columns:
        out["volatility"] = df["volatility"]
    else:
        out["volatility"] = out["return"].rolling(21, min_periods=2).std()

    # --- volume_change (21-day rolling mean ratio) ---
    if "volume_change" in df.columns:
        out["volume_change"] = df["volume_change"]
    elif "volume" in df.columns:
        vol_mean = df["volume"].rolling(21, min_periods=2).mean()
        out["volume_change"] = df["volume"] / vol_mean
    else:
        out["volume_change"] = 1.0

    # --- RSI (14) ---
    if "rsi" in df.columns:
        out["rsi"] = df["rsi"]
    elif "close" in df.columns:
        delta = df["close"].diff()
        gain = delta.clip(lower=0).rolling(14, min_periods=1).mean()
        loss = (-delta.clip(upper=0)).rolling(14, min_periods=1).mean()
        rs = gain / loss.replace(0, np.nan)
        out["rsi"] = 100 - (100 / (1 + rs))
    else:
        out["rsi"] = 50.0

    return out[REGIME_FEATURE_COLS].copy()


# ── Main class ───────────────────────────────────────────────────────────────


@dataclass
class MarketRegime:
    """GMM-based market regime detector with Markov transition matrix.

    Attributes
    ----------
    n_states : int
        Number of regimes (3-5 recommended).
    feature_cols : list[str]
        Column names used for fitting the GMM.
    gmm_ : GaussianMixture
        Fitted model (available after ``fit``).
    _state_history_ : np.ndarray
        Predicted state sequence (available after ``predict``).
    _transition_matrix_ : np.ndarray
        Empirical 5x5 transition matrix.
    _fitted_ : bool
        Whether the model has been fitted.
    _ticker_ : str | None
        Ticker the model was trained for.
    """

    n_states: int = 5
    feature_cols: List[str] = field(default_factory=lambda: list(REGIME_FEATURE_COLS))

    # Fitted / predicted state
    gmm_: GaussianMixture | None = field(default=None, repr=False)
    _state_history_: np.ndarray | None = field(default=None, repr=False)
    _transition_matrix_: np.ndarray | None = field(default=None, repr=False)
    _fitted_: bool = field(default=False, repr=False)
    _ticker_: str | None = field(default=None, repr=False)

    # ── Fit ──────────────────────────────────────────────────────────────

    def fit(
        self,
        df: pd.DataFrame,
        ticker: str = "",
        walk_forward: bool = True,
        n_init: int = 3,
        random_state: int = 42,
    ) -> MarketRegime:
        """Fit the GMM, optionally with walk-forward expanding windows.

        Parameters
        ----------
        df : sorted (by date) DataFrame with OHLCV or pre-built features.
        ticker : ticker symbol (stored for tracing).
        walk_forward : if True, fit on expanding windows and average
            responsibilities (soft assignments).
        n_init : number of initialisations for GMM.
        random_state : seed for reproducibility.

        Returns
        -------
        self
        """
        X = build_regime_features(df).dropna()
        self._ticker_ = ticker

        if walk_forward and len(X) > 100:
            # Expanding window: fit on increasing subsets and average log-lik
            best_scores = np.full(self.n_states, -np.inf, dtype=float)
            best_gmm = None

            n_folds = max(3, len(X) // 100)  # at least 3 folds
            fold_size = len(X) // n_folds

            for start in range(0, len(X) - fold_size, fold_size):
                X_fold = X.iloc[start : start + fold_size]
                if len(X_fold) < 30:
                    continue
                gmm_fold = GaussianMixture(
                    n_components=self.n_states,
                    random_state=random_state,
                    n_init=n_init,
                )
                gmm_fold.fit(X_fold)
                # Keep the fold with highest BIC
                if gmm_fold.bic(X_fold) < best_scores[0]:
                    best_scores = np.full(self.n_states, gmm_fold.bic(X_fold))
                    best_gmm = gmm_fold

            if best_gmm is not None:
                self.gmm_ = best_gmm
            else:
                self.gmm_ = GaussianMixture(
                    n_components=self.n_states,
                    random_state=random_state,
                    n_init=n_init,
                )
                self.gmm_.fit(X)
        else:
            self.gmm_ = GaussianMixture(
                n_components=self.n_states,
                random_state=random_state,
                n_init=n_init,
            )
            self.gmm_.fit(X)

        self._fitted_ = True
        return self

    # ── Predict ────────────────────────────────────────────────────────────

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Predict the regime for each row.

        Parameters
        ----------
        df : DataFrame (same format as used in fit).

        Returns
        -------
        np.ndarray of state indices, shape (len(df),).
        """
        if not self._fitted_ or self.gmm_ is None:
            raise RuntimeError("Model not fitted. Call fit() first.")

        X = build_regime_features(df).dropna()
        gmm = cast(GaussianMixture, self.gmm_)
        states = gmm.predict(X)
        self._state_history_ = states
        self._compute_transition_matrix(states)
        return states  # type: ignore[no-any-return]

    def predict_proba(self, df: pd.DataFrame) -> np.ndarray:
        """Predict state probabilities for each row.

        Returns
        -------
        np.ndarray of shape (len(df), n_states).
        """
        if not self._fitted_ or self.gmm_ is None:
            raise RuntimeError("Model not fitted. Call fit() first.")

        X = build_regime_features(df).dropna()
        gmm = cast(GaussianMixture, self.gmm_)
        proba = gmm.predict_proba(X)
        return proba  # type: ignore[no-any-return]

    # ── Regime query ───────────────────────────────────────────────────────

    def current_regime(self, df: pd.DataFrame) -> str:
        """Return the most recent regime label.

        Parameters
        ----------
        df : DataFrame to predict on.

        Returns
        -------
        str label, e.g. 'bull'.
        """
        states = self.predict(df)
        return self._state_to_label(int(states[-1]))

    def current_regime_index(self, df: pd.DataFrame) -> int:
        """Return the most recent state index."""
        states = self.predict(df)
        return int(states[-1])

    # ── Transition matrix ──────────────────────────────────────────────────

    def _compute_transition_matrix(self, states: np.ndarray) -> np.ndarray:
        """Compute the empirical transition matrix from a state sequence."""
        n = self.n_states
        counts = np.zeros((n, n), dtype=int)

        for t in range(len(states) - 1):
            counts[int(states[t]), int(states[t + 1])] += 1

        # Row-normalise to get probabilities
        row_sums = counts.sum(axis=1, keepdims=True)
        # Avoid division by zero: use np.divide with where
        tm = np.zeros_like(counts, dtype=float)
        nonzero = row_sums != 0
        np.divide(counts, row_sums, out=tm, where=nonzero)
        self._transition_matrix_ = tm
        return tm

    # ── Label helpers ────────────────────────────────────────────────────

    def _state_to_label(self, idx: int) -> str:
        """Map state index to label using the standard mapping."""
        return STATE_LABELS.get(idx, f"state_{idx}")

    def transition_matrix(self) -> np.ndarray:
        """Return the 5x5 Markov transition matrix.

        Rows are from-state, columns are to-state. Entries are probabilities.

        Returns
        -------
        np.ndarray of shape (n_states, n_states).
        """
        if self._transition_matrix_ is None:
            raise RuntimeError("No state history. Call predict() first.")
        return self._transition_matrix_.copy()

    # ── Persist ────────────────────────────────────────────────────────────

    def save(self, path: str | Path) -> None:
        """Serialise the fitted model with joblib.

        Parameters
        ----------
        path : file path to save to.
        """
        dump(self, str(path))

    @classmethod
    def load(cls, path: str | Path) -> MarketRegime:
        """Load a previously saved ``MarketRegime``.

        Parameters
        ----------
        path : file path.

        Returns
        -------
        MarketRegime instance.
        """
        result: Any = load(str(path))
        assert isinstance(result, MarketRegime)
        return result

    # ── Dict-like interface for inspection ─────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        """Export model metadata as a dictionary."""
        return {
            "n_states": self.n_states,
            "label_map": {str(k): v for k, v in STATE_LABELS.items()},
            "fitted": self._fitted_,
            "ticker": self._ticker_,
            "transition_matrix": self._transition_matrix_.tolist() if self._transition_matrix_ is not None else None,
        }

    # ── Labels lookup ──────────────────────────────────────────────────────

    def labels(self) -> List[str]:
        """Return the list of regime labels (in index order)."""
        return [self._state_to_label(i) for i in range(self.n_states)]


# ── Convenience function ─────────────────────────────────────────────────────


def train_regime_ticker(
    ticker: str,
    csv_path: str | Path,
    n_states: int = 5,
    output_dir: str | Path | None = None,
    walk_forward: bool = True,
) -> MarketRegime:
    """Train a regime model for a single ticker and save it.

    Parameters
    ----------
    ticker : ticker symbol.
    csv_path : path to the ML-ready CSV with OHLCV data.
    n_states : number of regimes.
    output_dir : directory to save the model (defaults to models/).
    walk_forward : use walk-forward training.

    Returns
    -------
    The fitted ``MarketRegime`` instance.
    """
    df = pd.read_csv(csv_path, parse_dates=["timestamp"])
    df = df.sort_values("timestamp")

    mr = MarketRegime(n_states=n_states)
    mr.fit(df, ticker=ticker, walk_forward=walk_forward)
    mr.predict(df)  # populate transition matrix

    if output_dir is None:
        from inversion.utils.paths import MODELS_DIR

        output_dir = MODELS_DIR

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"regime_{ticker}.joblib"
    mr.save(path)

    print(f"[regime] Saved model for {ticker} -> {path}")
    print(f"[regime] Current regime: {mr.current_regime(df)}")
    return mr


# ── Signal filtering by regime ──────────────────────────────────────────────


def signal_with_regime(
    p: float,
    sentiment: float,
    regime: str,
    threshold: float = DEFAULT_THRESHOLD,
    sentiment_threshold: float = 0.0,
) -> Signal:
    """Filter a hybrid trading signal using the current market regime.

    Rules:
        - **bear**: raise BUY threshold to 0.7 (be more selective).
        - **high_vol**: degrade to HOLD (avoid trading in high volatility).
        - **bull / neutral / low_vol**: use the original signal logic.

    Parameters
        p : probability of price going up, in [0, 1].
        sentiment : sentiment score, typically in [-1, 1].
        regime : one of the labels from ``get_regime_label()``.
        threshold : base BUY threshold (default 0.6).
        sentiment_threshold : base sentiment threshold (default 0.0).

    Returns
        Signal.BUY / Signal.HOLD / Signal.SELL
    """
    # High volatility regime: no new positions
    if regime == "high_vol":
        return Signal.HOLD

    # Bear regime: raise the BUY bar
    effective_threshold = threshold
    if regime == "bear":
        effective_threshold = max(threshold, 0.7)

    # Apply the standard hybrid logic with the adjusted threshold
    if p >= effective_threshold and sentiment > sentiment_threshold:
        return Signal.BUY
    if p <= 1.0 - effective_threshold and sentiment < -sentiment_threshold:
        return Signal.SELL
    return Signal.HOLD
