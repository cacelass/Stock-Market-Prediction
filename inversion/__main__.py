"""CLI entry point for Stock Market Prediction.

Usage
-----
    uv run python -m inversion regime --ticker AAPL
    uv run python -m inversion predict  --ticker AAPL
"""

import argparse
import sys
from pathlib import Path
from typing import Any


def _add_regime_parser(subparsers: Any) -> None:
    p = subparsers.add_parser("regime", help="Show current market regime for a ticker")
    p.add_argument("--ticker", required=True, help="Ticker symbol (e.g. AAPL)")
    p.add_argument(
        "--data-dir",
        default=None,
        help="Directory with processed data (default: data/processed/)",
    )
    p.add_argument(
        "--model-dir",
        default=None,
        help="Directory with saved regime models (default: models/)",
    )
    p.set_defaults(func=_cmd_regime)


def _cmd_regime(args: argparse.Namespace) -> None:
    """Print the current regime and transition matrix for a ticker."""
    from inversion.market_regime import MarketRegime
    from inversion.utils.paths import PROCESSED_DATA_DIR, MODELS_DIR

    data_dir = Path(args.data_dir or PROCESSED_DATA_DIR)
    model_dir = Path(args.model_dir or MODELS_DIR)
    ticker = args.ticker

    model_path = model_dir / f"regime_{ticker}.joblib"

    if model_path.exists():
        mr = MarketRegime.load(model_path)
    else:
        # Train on the fly if no saved model
        csv_path = data_dir / f"{ticker}_ml_ready.csv"
        if not csv_path.exists():
            csv_path = data_dir / f"{ticker}.csv"
        if not csv_path.exists():
            print(f"[ERROR] No data file found for {ticker} in {data_dir}", file=sys.stderr)
            sys.exit(1)

        print(f"[regime] No saved model for {ticker}, training on the fly...")
        mr = MarketRegime(n_states=5)
        mr.fit(mr.gmm_ or __import__("pandas").read_csv(csv_path, parse_dates=["timestamp"]), ticker=ticker)

    df = __import__("pandas").read_csv(csv_path, parse_dates=["timestamp"]) if "csv_path" in dir() else None

    regime_label = mr.current_regime(df)
    tm = mr.transition_matrix()

    print(f"\nTicker: {ticker}")
    print(f"Current regime: {regime_label}")
    print(f"Labels: {mr.labels()}")

    print("\nTransition matrix (row=from, col=to):")
    labels = mr.labels()
    header = "          " + "  ".join(f"{lab:>10s}" for lab in labels)
    print(header)
    for i, row in enumerate(tm):
        vals = "  ".join(f"{v:.3f}" for v in row)
        print(f"  {labels[i]:>10s}  {vals}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="inversion",
        description="Stock Market Prediction CLI",
    )
    subparsers = parser.add_subparsers(dest="command")
    _add_regime_parser(subparsers)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()
