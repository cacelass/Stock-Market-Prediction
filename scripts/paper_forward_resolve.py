"""Daily forward paper-run: resolve matured signals and summarize the track record.

Companion of ``scripts/paper_forward_record.py``: run once per trading day
AFTER the close. Reads the hash-chained ledger, resolves every signal whose
entry and exit (``horizon`` NYSE sessions later) close prices exist, and
optionally prints the tracking summary and the promotion gate.

Discipline
----------
- Prices come only from ``data/interim/features_<TICKER>_ml_ready.csv``
  (``timestamp``, ``close``). A ticker without data is skipped and declared:
  its signals stay unresolved, nothing is priced with an invented number.
- :func:`inversion.trading.signal_tracking.resolve_pending` is idempotent and
  append-only: resolutions are new records linked by hash, the past is never
  rewritten. A price gap leaves the signal pending until the row exists.
- The summary and the promotion check are evidence, not a decision: they print
  what the ledger can sustain and which criteria still lack data.

Exit codes
----------
0  ok (even when nothing new was resolved: idempotent rerun).
1  ledger missing/unreadable (or a bad CLI input such as an unreadable
   benchmark CSV).
2  ledger failed :meth:`SignalLedger.verify` (hash chain broken: edited,
   deleted or reordered lines).

Usage
-----
    uv run python scripts/paper_forward_resolve.py
    uv run python scripts/paper_forward_resolve.py --summary --promotion-check
    uv run python scripts/paper_forward_resolve.py --ledger /tmp/opencode/pf/ledger.jsonl \\
        --prices-dir data/interim --benchmark-returns reports/benchmark.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from inversion.trading.signal_ledger import SignalLedger
from inversion.trading.signal_tracking import (
    DEFAULT_COST_PER_SIDE,
    HORIZON_DAYS,
    promotion_check,
    resolve_pending,
    tracking_summary,
)
from inversion.utils import paths

DEFAULT_LEDGER = paths.REPORTS_DIR / "paper_forward" / "ledger.jsonl"
DEFAULT_PRICES_DIR = paths.INTERIM_DATA_DIR

EXIT_OK = 0
EXIT_LEDGER_MISSING = 1
EXIT_LEDGER_INVALID = 2


# ── precios ───────────────────────────────────────────────────────────
def load_prices(prices_dir: Path, tickers: Iterable[str]) -> dict[str, pd.Series]:
    """``{ticker: serie de cierres}`` desde ``features_<TICKER>_ml_ready.csv``.

    Un ticker sin CSV (o con el CSV sin ``timestamp``/``close``, o sin filas de
    precio) se salta y se declara: sus señales quedan sin resolver, nunca se
    rellenan con un precio inventado.
    """
    prices: dict[str, pd.Series] = {}
    for ticker in tickers:
        path = prices_dir / f"features_{ticker}_ml_ready.csv"
        if not path.exists():
            print(f"   {ticker:<6} skipped:no_data ({path})")
            continue
        frame = pd.read_csv(path, usecols=lambda column: column in {"timestamp", "close"})
        missing = [column for column in ("timestamp", "close") if column not in frame.columns]
        if missing:
            print(f"   {ticker:<6} skipped:missing_columns {missing} ({path})")
            continue
        rows = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(frame["timestamp"], errors="coerce"),
                "close": pd.to_numeric(frame["close"], errors="coerce"),
            }
        ).dropna()
        if rows.empty:
            print(f"   {ticker:<6} skipped:no_price_rows ({path})")
            continue
        prices[ticker] = rows.sort_values("timestamp").set_index("timestamp")["close"]
    return prices


def load_benchmark_returns(path: Path) -> pd.Series:
    """Retornos diarios del benchmark desde un CSV (columna ``return`` o la última)."""
    frame = pd.read_csv(path)
    if frame.columns.empty:
        raise ValueError(f"benchmark CSV sin columnas: {path}")
    column = "return" if "return" in frame.columns else frame.columns[-1]
    return pd.to_numeric(frame[column], errors="coerce").dropna()


# ── ledger ───────────────────────────────────────────────────────────
def ledger_tickers(ledger: SignalLedger) -> list[str]:
    """Tickers con al menos una señal firmada (las resoluciones no son señales)."""
    return sorted({record.ticker for record in ledger.latest()})


# ── pipeline ─────────────────────────────────────────────────────────
def run_resolve(
    ledger_path: Path,
    prices_dir: Path,
    *,
    horizon: int = HORIZON_DAYS,
    cost_per_side: float = DEFAULT_COST_PER_SIDE,
    summary: bool = False,
    promotion: bool = False,
    benchmark: pd.Series | None = None,
) -> int:
    """Resuelve señales maduras y, opcionalmente, imprime resumen y puerta.

    Devuelve el código de salida (ver el docstring del módulo). No decide nada:
    resuelve lo resoluble e imprime la evidencia de lo que el ledger sostiene.
    """
    ledger = SignalLedger(ledger_path)
    if not ledger_path.exists():
        print(f"❌ ledger no encontrado: {ledger_path}")
        return EXIT_LEDGER_MISSING
    verification = ledger.verify()
    if not verification["valid"]:
        print(f"❌ ledger inválido: {verification['error']}")
        return EXIT_LEDGER_INVALID

    tickers = ledger_tickers(ledger)
    print(f"▶ ledger={ledger_path}  tickers={len(tickers)}  horizon={horizon}  cost_per_side={cost_per_side}")
    prices = load_prices(prices_dir, tickers)
    resolved = resolve_pending(ledger, prices, horizon=horizon, cost_per_side=cost_per_side)
    print(f"   resolved={len(resolved)}")
    print(f"   verify={ledger.verify()}")

    summary_frame = tracking_summary(ledger, cost_per_side=cost_per_side)
    if summary:
        print("\n── tracking summary (calibration_bins omitidos) ──")
        print(summary_frame.drop(columns=["calibration_bins"]).to_string())
    if promotion:
        print("\n── promotion check ──")
        print(json.dumps(promotion_check(summary_frame, benchmark=benchmark), indent=2, default=str))
    return EXIT_OK


# ── CLI ──────────────────────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Resolve matured forward paper signals and summarize the track record.")
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER, help=f"JSONL ledger path (default: {DEFAULT_LEDGER})")
    parser.add_argument(
        "--prices-dir",
        type=Path,
        default=DEFAULT_PRICES_DIR,
        help=f"directory with features_<TICKER>_ml_ready.csv (default: {DEFAULT_PRICES_DIR})",
    )
    parser.add_argument(
        "--cost-per-side",
        type=float,
        default=DEFAULT_COST_PER_SIDE,
        help=f"round-trip cost applied when summarizing (default: {DEFAULT_COST_PER_SIDE})",
    )
    parser.add_argument("--horizon", type=int, default=HORIZON_DAYS, help=f"NYSE sessions held per signal (default: {HORIZON_DAYS})")
    parser.add_argument("--summary", action="store_true", help="print the tracking_summary table")
    parser.add_argument("--promotion-check", action="store_true", help="print the promotion_check dict")
    parser.add_argument(
        "--benchmark-returns",
        type=Path,
        default=None,
        help="CSV of benchmark daily returns (enables the Sharpe criterion)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    benchmark = None
    if args.benchmark_returns is not None:
        try:
            benchmark = load_benchmark_returns(args.benchmark_returns)
        except (OSError, ValueError) as exc:
            print(f"❌ no se pudo leer el benchmark {args.benchmark_returns}: {exc}")
            return EXIT_LEDGER_MISSING
    return run_resolve(
        args.ledger,
        args.prices_dir,
        horizon=args.horizon,
        cost_per_side=args.cost_per_side,
        summary=args.summary,
        promotion=args.promotion_check,
        benchmark=benchmark,
    )


if __name__ == "__main__":
    sys.exit(main())
