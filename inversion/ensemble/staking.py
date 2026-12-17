# DEPRECATED: References to sports column names (home_goals, away_goals, etc.)
# These are data column references from the edgebet pipeline.
# For stock market data, replace with stock-specific columns.
"""Optimal Staking with Kelly Criterion for Edgebet.

Features:
- Full Kelly criterion
- Fractional Kelly (conservative)
- Risk constraints (max stake, diversification)
- Portfolio optimization
- Historical backtesting
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from typing import Any, cast

class KellyStaking:
    """Kelly criterion staking with risk constraints."""

    def __init__(
        self,
        fraction: float = 0.25,
        max_stake: float = 0.02,
        min_stake: float = 0.001,
        risk_free_rate: float = 0.0,
    ) -> None:
        self.fraction = fraction
        self.max_stake = max_stake
        self.min_stake = min_stake
        self.risk_free_rate = risk_free_rate

    def calculate_stake(self, probability: float, decimal_odds: float) -> float:
        """Calculate optimal Kelly stake."""
        b = decimal_odds - 1
        p = probability
        q = 1 - p

        if b <= 0 or p <= 0 or q <= 0:
            return 0.0

        kelly = (b * p - q) / b
        fractional = kelly * self.fraction
        return max(self.min_stake, min(fractional, self.max_stake))

    def analyze_portfolio(
        self,
        probabilities: np.ndarray,
        odds: np.ndarray,
    ) -> dict[str, Any]:
        """Analyze portfolio with Kelly staking."""
        stakes = np.zeros_like(probabilities)
        expected_values = np.zeros_like(probabilities)

        for i in range(probabilities.shape[0]):
            for j in range(probabilities.shape[1]):
                stake = self.calculate_stake(float(probabilities[i, j]), float(odds[i, j]))
                stakes[i, j] = stake
                expected_values[i, j] = stake * (probabilities[i, j] * odds[i, j] - 1)

        return {
            "stakes": stakes,
            "expected_values": expected_values,
            "total_expected_value": float(expected_values.sum()),
            "total_staked": float(stakes.sum()),
        }


class RiskConstrainedKelly(KellyStaking):
    """Kelly with additional risk constraints."""

    def __init__(
        self,
        fraction: float = 0.25,
        max_stake: float = 0.02,
        max_portfolio_stake: float = 0.10,
        max_correlation: float = 0.7,
        min_stake: float = 0.001,
    ) -> None:
        super().__init__(fraction=fraction, max_stake=max_stake, min_stake=min_stake)
        self.max_portfolio_stake = max_portfolio_stake
        self.max_correlation = max_correlation

    def optimize_stakes(
        self,
        probabilities: np.ndarray,
        odds: np.ndarray,
        correlation_matrix: np.ndarray | None = None,
    ) -> np.ndarray:
        """Optimize stakes with risk constraints."""
        n_assets = probabilities.shape[1]
        initial_stakes = np.ones(n_assets) * self.max_stake

        def objective(stakes: np.ndarray) -> float:
            # Maximize expected value subject to constraints
            ev = 0.0
            for i in range(n_assets):
                stake = max(0, stakes[i])
                p = float(probabilities[0, i])
                o = float(odds[0, i])
                ev += stake * (p * o - 1)
            return -ev  # Minimize negative EV

        constraints = [
            {"type": "eq", "fun": lambda s: s.sum() - self.max_portfolio_stake},
            {"type": "ineq", "fun": lambda s: self.max_stake - s},
        ]

        bounds = [(self.min_stake, self.max_stake) for _ in range(n_assets)]

        result = minimize(
            objective,
            initial_stakes,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
        )

        return cast(np.ndarray, np.maximum(result.x, self.min_stake))


class KellyBacktester:
    """Backtest Kelly staking strategy."""

    def __init__(self, kelly: KellyStaking) -> None:
        self.kelly = kelly
        self.results: list[dict[str, Any]] = []

    def backtest(
        self,
        probabilities: np.ndarray,
        odds: np.ndarray,
        results: np.ndarray,
    ) -> dict[str, Any]:
        """Run backtest with historical data."""
        bankroll = 1000.0
        stakes_history = []
        bankroll_history = [bankroll]
        total_ev = 0.0
        wins = 0
        losses = 0

        for i in range(len(probabilities)):
            # Find best opportunity
            best_idx = np.argmax(probabilities[i])
            stake = self.kelly.calculate_stake(
                float(probabilities[i, best_idx]),
                float(odds[i, best_idx]),
            )
            stake_amount = stake * bankroll

            # Place bet
            bankroll -= stake_amount
            if results[i] == best_idx:
                bankroll += stake_amount * odds[i, best_idx]
                wins += 1
            else:
                losses += 1

            stakes_history.append(stake)
            bankroll_history.append(bankroll)
            total_ev += stake * (probabilities[i, best_idx] * odds[i, best_idx] - 1)

        return {
            "final_bankroll": float(bankroll),
            "return": float((bankroll - 1000) / 1000),
            "win_rate": float(wins / (wins + losses)),
            "total_bets": wins + losses,
            "total_ev": float(total_ev),
            "stakes_history": stakes_history[:100],  # First 100
            "bankroll_history": bankroll_history[:100],
        }


def main() -> None:
    """Main staking pipeline."""
    print("=" * 60)
    print("Kelly Criterion Staking Analysis")
    print("=" * 60)

    # Load data
    df = pd.read_parquet("data/processed/metrics_sector_features.parquet")
    num_cols = [
        c for c in df.select_dtypes(include=[np.number]).columns
        if c not in [
            "asset_id", "sector_id", "date", "timestamp",
            "return_actual", "return_expected", "volume", "volatility",
        ]
    ]
    pri = [c for c in num_cols if any(x in c for x in ["xg", "elo", "form", "market", "prob"])]
    sel = pri[:50] + [c for c in num_cols if c not in pri][:50 - len(pri)]

    X = np.nan_to_num(df[sel].values.astype(np.float32), nan=0.0)
    y = np.array([{"H": 2, "D": 1, "A": 0}[str(r)] for r in df["result"].values], dtype=np.int32)

    mean, std = X.mean(0), X.std(0)
    mean[np.isinf(mean)] = 0
    std[np.isinf(std)] = 1
    std[std == 0] = 1
    X = (X - mean) / std

    sp = int(len(y) * 0.8)
    Xtr, Xte, _ytr, yte = X[:sp], X[sp:], y[:sp], y[sp:]

    print(f"\nFeatures: {len(sel)}, Train: {len(Xtr)}, Test: {len(Xte)}")

    # Generate simulated odds
    np.random.seed(42)
    simulated_odds = np.random.uniform(1.5, 3.0, (len(Xte), 3))

    # Test different Kelly fractions
    print("\n1. Testing Kelly Fractions...")
    for fraction in [0.0, 0.25, 0.5, 1.0]:
        kelly = KellyStaking(fraction=fraction, max_stake=0.02)
        staker = KellyBacktester(kelly)

        # Use ensemble probabilities (simplified)
        probs = np.ones((len(Xte), 3)) / 3  # Uniform
        backtest = staker.backtest(probs, simulated_odds, yte)

        print(f"  Fraction={fraction:.2f}: Return={backtest['return']:.2%}, "
              f"WinRate={backtest['win_rate']:.2%}, EV={backtest['total_ev']:.2f}")

    # Optimal staking
    print("\n2. Risk-Constrained Kelly Optimization...")
    risk_kelly = RiskConstrainedKelly(fraction=0.25, max_portfolio_stake=0.10)
    staker = KellyBacktester(risk_kelly)
    backtest = staker.backtest(np.ones((len(Xte), 3)) / 3, simulated_odds, yte)

    print(f"  Final Bankroll: {backtest['final_bankroll']:.2f}")
    print(f"  Return: {backtest['return']:.2%}")
    print(f"  Win Rate: {backtest['win_rate']:.2%}")

    # Save results
    output = {
        "backtest_results": {
            k: (v if not isinstance(v, np.ndarray) else v.tolist())
            for k, v in backtest.items()
        },
        "recommendations": {
            "optimal_fraction": 0.25,
            "max_stake_per_bet": 0.02,
            "max_portfolio_exposure": 0.10,
            "risk_level": "conservative",
        },
    }
    Path("reports/ml_survey/benchmarks/kelly_staking_results.json").write_text(
        json.dumps(output, indent=2, default=str))

    print("\nResults saved to reports/ml_survey/benchmarks/kelly_staking_results.json")


if __name__ == "__main__":
    main()
