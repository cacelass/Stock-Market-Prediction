"""Daily forward paper-run: sign today's top-k signals into the hash-chained ledger.

Run once per trading day BEFORE the close (``is_pre_close``): predict each
ticker's P(up) with its saved model, allocate the user-approved
``TopKAllocator(k=2, rebalance="weekly")`` portfolio and append one signed
record per selected ticker to ``SignalLedger``. The ledger owns the hash chain,
the append-only order and the duplicate refusal; this script only decides what
to sign and reports duplicates idempotently (a same-day rerun signs nothing new
and exits 0).

Discipline
----------
- After the close (or exactly at it) the script refuses with exit code 2: a
  forward track record signed after the fact is not forward. The explicit
  ``--force-after-close`` override signs for the NEXT trading session and
  records ``forced_after_close=True`` in the record meta.
- On a non-trading day the target is the next trading session.
- Only saved per-ticker artifacts are used (``models/rf_<T>.pkl`` +
  ``models/scaler_<T>.pkl``). A ticker without them is skipped and declared;
  nothing is trained silently. The pooled/global routing of
  ``inversion/models/predict_model.py`` is deliberately not applied: this run
  signs exactly the model that lives in ``models/`` for that ticker.
- The saved scaler's own feature list is the contract. A model that expects
  columns the data lacks (artifact drift) is skipped with the missing list,
  never fed invented values.
- Probabilities are always the model's ``predict_proba``: if no ticker has
  both data and model, the script exits non-zero instead of inventing a signal.

Allocation
----------
Probabilities are predicted over each ticker's interim history, aligned on
common dates, and the allocator is applied to that whole frame so its weekly
holding schedule is honored (the latest row may fall between rebalances and
keep the previous selection). ``strategy`` is the arm name ``top2_weekly`` and
``position_target`` is the allocator weight (0.5 per selected name).

Ledger binding
--------------
``model_hash`` = SHA-256 over the model then the scaler file (name + bytes, in
that fixed order); ``data_hash`` = SHA-256 of the ticker's interim CSV. Together
they let a signed signal be reproduced from the exact artifacts that made it.

Exit codes
----------
0  signed (or everything already signed: duplicates reported), some tickers may
   be skipped with a declared status.
1  nothing to sign (no data/model for any ticker) or a ledger error.
2  not pre-close and ``--force-after-close`` was not given.

Usage
-----
    uv run python scripts/paper_forward_record.py --dry-run
    uv run python scripts/paper_forward_record.py
    uv run python scripts/paper_forward_record.py --now 2026-06-01T15:00:00-04:00 --dry-run
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import joblib
import pandas as pd

from inversion.features.build_features import add_derived_features
from inversion.models.train_model import FEATURE_COLS, available_feature_cols
from inversion.trading.portfolio import load_catalog
from inversion.trading.signal_ledger import MARKET_TZ, SignalLedger, is_pre_close
from inversion.trading.topk_strategy import TopKAllocator
from inversion.utils import paths
from inversion.utils.market_calendar import is_trading_day, next_trading_day

STRATEGY = "top2_weekly"
TOPK_K = 2
REBALANCE = "weekly"
DEFAULT_LEDGER = paths.REPORTS_DIR / "paper_forward" / "ledger.jsonl"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_NOT_PRE_CLOSE = 2


# ── time / session ─────────────────────────────────────────────────────
def parse_now(value: str | None) -> datetime:
    """``--now`` as an aware UTC datetime (naive input is read as UTC)."""
    if value is None:
        return datetime.now(timezone.utc)
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def resolve_trade_date(now: datetime, force_after_close: bool = False) -> tuple[date | None, bool, str]:
    """Target NYSE session for the signals.

    Returns ``(trade_date, forced, message)``. ``trade_date`` is ``None`` when
    the session already closed and the override was not requested: the caller
    must refuse to sign.
    """
    local_today = now.astimezone(ZoneInfo(MARKET_TZ)).date()
    if is_pre_close(now):
        return local_today, False, f"pre-close: signing for today's session {local_today}"
    if is_trading_day(local_today):
        if not force_after_close:
            return (
                None,
                False,
                (
                    f"not pre-close, refusing to sign at {now.isoformat()}: the {local_today} session already closed "
                    "(use --force-after-close to sign for the next session)"
                ),
            )
        target = next_trading_day(local_today)
        return target, True, f"after close with --force-after-close: signing for next session {target}"
    target = next_trading_day(local_today)
    return target, False, f"non-trading day {local_today}: signing for next session {target}"


def previous_trading_day(day: date) -> date:
    """Last NYSE session strictly before ``day``."""
    current = day - timedelta(days=1)
    while not is_trading_day(current):
        current -= timedelta(days=1)
    return current


# ── model / data ──────────────────────────────────────────────────────
class MissingFeaturesError(ValueError):
    """The saved model expects columns the interim data does not carry."""


def model_feature_cols(df_feat: pd.DataFrame, scaler: Any) -> tuple[list[str], list[str]]:
    """Columns the saved scaler expects, and which of them the data lacks.

    ``scaler.feature_names_in_`` is the artifact's own training contract: it is
    what the model will actually consume, so it wins over the global
    ``available_feature_cols`` when present (that list drifts as FEATURE_COLS
    evolves). Scalers fit on numpy arrays have no feature names and fall back
    to ``available_feature_cols``.
    """
    expected = [str(column) for column in getattr(scaler, "feature_names_in_", [])]
    if not expected:
        return available_feature_cols(df_feat), []
    missing = [column for column in expected if column not in df_feat.columns]
    return [column for column in expected if column in df_feat.columns], missing


def predict_proba_series(df: pd.DataFrame, model: Any, scaler: Any) -> pd.Series:
    """P(up) per row, with the same feature contract as ``inversion/models/predict_model.py``.

    Rows with NaN in any expected feature are dropped. Raises
    ``MissingFeaturesError`` (declared by the caller) instead of letting the
    scaler fail with an opaque message when the artifacts and the data drifted.
    """
    df_feat = df.copy()
    if any(column not in df_feat.columns for column in FEATURE_COLS):
        df_feat = add_derived_features(df_feat)
    feature_cols, missing = model_feature_cols(df_feat, scaler)
    if missing:
        raise MissingFeaturesError(f"model expects columns absent from the data: {missing}")
    rows = df_feat.dropna(subset=feature_cols).sort_values("timestamp")
    if rows.empty:
        return pd.Series(dtype=float, name="proba")
    probabilities = model.predict_proba(scaler.transform(rows[feature_cols]))[:, 1]
    return pd.Series(probabilities, index=pd.to_datetime(rows["timestamp"]), name="proba")


def load_proba_frame(
    tickers: list[str],
    models_dir: Path | None = None,
    interim_dir: Path | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[str, Any]]]:
    """Probability history per ticker, aligned on common dates.

    Returns ``(frame dates x tickers, per-ticker status)``. A ticker is
    skipped (never silently trained, never routed to another model) when its
    interim CSV or its saved model/scaler is missing.
    """
    models_dir = paths.MODELS_DIR if models_dir is None else models_dir
    interim_dir = paths.INTERIM_DATA_DIR if interim_dir is None else interim_dir
    series: dict[str, pd.Series] = {}
    status: dict[str, dict[str, Any]] = {}
    for ticker in tickers:
        data_path = interim_dir / f"features_{ticker}_ml_ready.csv"
        model_path = models_dir / f"rf_{ticker}.pkl"
        scaler_path = models_dir / f"scaler_{ticker}.pkl"
        entry: dict[str, Any] = {"data_path": data_path, "model_path": model_path, "scaler_path": scaler_path}
        if not data_path.exists():
            status[ticker] = {**entry, "status": "skipped:no_data"}
            continue
        if not (model_path.exists() and scaler_path.exists()):
            status[ticker] = {**entry, "status": "skipped:no_model"}
            continue
        try:
            frame = pd.read_csv(data_path)
            proba = predict_proba_series(frame, joblib.load(model_path), joblib.load(scaler_path))
        except MissingFeaturesError as exc:
            status[ticker] = {**entry, "status": f"skipped:missing_features ({exc})"}
            continue
        except Exception as exc:  # declared, not hidden: a broken artifact must not kill the other tickers
            status[ticker] = {**entry, "status": f"failed:{type(exc).__name__}: {exc}"}
            continue
        if proba.empty:
            status[ticker] = {**entry, "status": "skipped:no_feature_rows"}
            continue
        series[ticker] = proba
        status[ticker] = {**entry, "status": "ok"}
    if not series:
        return pd.DataFrame(), status
    return pd.DataFrame(series).dropna().sort_index(), status


def latest_target_weights(proba_frame: pd.DataFrame, k: int = TOPK_K, rebalance: str = REBALANCE) -> pd.Series:
    """Latest row of the user-approved ``TopKAllocator`` weights.

    The allocator runs over the whole aligned history so its weekly holding
    schedule (rebalance every 5 rows, hold in between) applies exactly as in
    the experiment; the returned row is today's target.
    """
    return TopKAllocator(k=k, rebalance=rebalance).weights(proba_frame).iloc[-1]


# ── artifact hashing ─────────────────────────────────────────────────
def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_files(*file_paths: Path) -> str:
    """SHA-256 over ``(name, bytes)`` of each file, in the given order."""
    digest = hashlib.sha256()
    for path in file_paths:
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


# ── ledger ───────────────────────────────────────────────────────────
def already_signed(ledger: SignalLedger, trade_date: date, ticker: str) -> str | None:
    """``record_hash`` of an existing signal for ``(trade_date, ticker, STRATEGY)``, if any."""
    for record in ledger.latest(ticker=ticker):
        if record.trade_date == trade_date.isoformat() and record.strategy == STRATEGY:
            return record.record_hash
    return None


# ── CLI ──────────────────────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Sign today's top-2 signals into the forward paper ledger.")
    parser.add_argument(
        "--ledger",
        type=Path,
        default=DEFAULT_LEDGER,
        help=f"JSONL ledger path (default: {DEFAULT_LEDGER})",
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        default=None,
        help="Tickers to score (default: the config/tickers.yaml catalog)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Compute and print the signals without writing the ledger")
    parser.add_argument(
        "--force-after-close",
        action="store_true",
        help="Sign anyway after the close: the target becomes the next trading session and the override is recorded in meta",
    )
    parser.add_argument(
        "--now",
        default=None,
        metavar="ISO",
        help="ISO-8601 timestamp override for reproducibility/tests (default: current UTC time)",
    )
    return parser


def print_summary(rows: list[tuple[str, float, float, str]], trade_date: date, ledger_path: Path, dry_run: bool) -> None:
    mode = "dry-run (nothing written)" if dry_run else f"ledger={ledger_path}"
    print(f"\ntrade_date={trade_date.isoformat()}  strategy={STRATEGY}  k={TOPK_K}  rebalance={REBALANCE}  {mode}")
    print(f"{'ticker':<8}{'proba':>8}{'target':>8}  record_hash")
    for ticker, probability, target, hash_prefix in rows:
        print(f"{ticker:<8}{probability:>8.4f}{target:>8.2f}  {hash_prefix}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        now = parse_now(args.now)
    except ValueError as exc:
        print(f"❌ --now is not a valid ISO-8601 timestamp: {exc}")
        return EXIT_ERROR

    trade_date, forced, message = resolve_trade_date(now, args.force_after_close)
    print(f"▶ {message}")
    if trade_date is None:
        return EXIT_NOT_PRE_CLOSE

    tickers = list(dict.fromkeys(t.strip().upper() for t in (args.tickers or load_catalog()) if t.strip()))
    proba_frame, status = load_proba_frame(tickers)
    for ticker, info in status.items():
        print(f"   {ticker:<6} {info['status']}")
    if proba_frame.empty:
        print("❌ no ticker could produce a probability with its saved artifacts (see statuses above): nothing to sign")
        return EXIT_ERROR

    weights = latest_target_weights(proba_frame)
    latest_proba = proba_frame.iloc[-1]
    data_last = proba_frame.index[-1]
    if data_last.date() < previous_trading_day(trade_date):
        print(f"⚠ data ends {data_last.date()} but the signed session is {trade_date}: features are stale")

    ledger = SignalLedger(args.ledger)
    rows: list[tuple[str, float, float, str]] = []
    signed = duplicates = 0
    for ticker in proba_frame.columns:
        probability = float(latest_proba[ticker])
        target = float(weights.get(ticker, 0.0))
        hash_prefix = "-"
        if target > 0.0:
            existing = already_signed(ledger, trade_date, ticker)
            if existing is not None:
                hash_prefix = f"{existing[:12]} (dup)"
                duplicates += 1
            elif args.dry_run:
                hash_prefix = "(dry-run)"
            else:
                info = status[ticker]
                try:
                    record = ledger.append(
                        trade_date=trade_date,
                        ticker=ticker,
                        probability=probability,
                        position_target=target,
                        strategy=STRATEGY,
                        model_hash=sha256_files(info["model_path"], info["scaler_path"]),
                        data_hash=sha256_file(info["data_path"]),
                        timestamp_utc=now,
                        meta={
                            "k": TOPK_K,
                            "rebalance": REBALANCE,
                            "weight_scheme": "equal",
                            "n_candidates": int(len(proba_frame.columns)),
                            "data_last_date": data_last.date().isoformat(),
                            "model_files": [info["model_path"].name, info["scaler_path"].name],
                            "data_file": info["data_path"].name,
                            "forced_after_close": forced,
                        },
                    )
                except ValueError as exc:
                    print(f"❌ {ticker}: {exc}")
                    return EXIT_ERROR
                hash_prefix = record.record_hash[:12]
                signed += 1
        rows.append((ticker, probability, target, hash_prefix))

    print_summary(rows, trade_date, args.ledger, args.dry_run)
    print(f"   signed={signed} duplicates={duplicates}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
