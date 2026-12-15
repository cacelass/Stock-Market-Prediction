"""Canonical walk-forward OOS evaluation per ticker/fold (EVAL-WF-001).

Wires the existing ``inversion.backtest.walk_forward_framework`` into a
reproducible CLI/report instead of relying on the single 80/20 split.

Methodology (all enforced in code, not just documented):

- Rolling walk-forward via ``walk_forward_validate`` (read-only import).
- Embargo/purge between train and test must be >= the target horizon
  (default horizon 5 rows, matching the 5-day label; embargo < horizon
  raises ``ValueError`` before any training).
- Leakage gate: every ticker's fold table is checked with the framework's
  ``validate_no_lookahead(..., min_embargo=embargo, index=df.index)``.
- Costs: default 0.0015 per side (15 bps) = 0.1% commission + 0.05%
  slippage, the repo convention in ``inversion/trading/viabilidad.py``
  (``COST_PER_TRADE + SLIPPAGE``). It is an explicit CLI arg
  (``--cost-per-side``) and is passed to the framework as
  ``cost_bps = cost_per_side * 10000``; the framework charges it on every
  position change inside a fold.
- Model: ``RandomForestClassifier`` (repo's canonical tree model,
  ``class_weight="balanced"``), retrained from scratch on each fold.
  Raw features are used (trees are scale-invariant, so no scaler leakage
  question arises).
- Strategy return per fold: long when the previous day's prediction is 1,
  cash otherwise, applied to the next close-to-close return inside the
  test fold (no same-day look-ahead). Net = gross - fold cost.
- Baselines per fold over the *same* test span: buy & hold
  (``close_last / close_first - 1``) and cash (0).

The framework returns only accuracy/cost per fold, so a recording wrapper
around the fold model captures predict-proba (for AUC) and predictions
(for strategy returns) without re-implementing the split logic.

Usage:
    uv run python scripts/walk_forward_canonical.py
    uv run python scripts/walk_forward_canonical.py --tickers AAPL MSFT
    uv run python scripts/walk_forward_canonical.py --max-folds 5
    uv run python scripts/walk_forward_canonical.py --synthetic
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inversion.backtest.walk_forward_framework import validate_no_lookahead, walk_forward_validate  # noqa: E402
from inversion.models.constants import available_feature_cols  # noqa: E402

TARGET_HORIZON = 5
DEFAULT_EMBARGO = 5
# 0.1% commission + 0.05% slippage per side (viabilidad.COST_PER_TRADE + SLIPPAGE).
DEFAULT_COST_PER_SIDE = 0.0015
DEFAULT_TRAIN_SIZE = 500
DEFAULT_TEST_SIZE = 63
DEFAULT_STEP_SIZE = 63
# 100 trees by default: halves the ~430-fold full run vs the 200-tree
# select_best default at negligible AUC cost (override with --n-estimators).
DEFAULT_N_ESTIMATORS = 100
DEFAULT_INTERIM_DIR = ROOT / "data" / "interim"
DEFAULT_OUTPUT = ROOT / "reports" / "walk_forward_canonical.md"

FOLD_COLUMNS = [
    "ticker",
    "period",
    "train_start",
    "train_end",
    "test_start",
    "test_end",
    "n_train",
    "n_test",
    "accuracy",
    "auc",
    "position_changes",
    "cost",
    "strategy_return_gross",
    "strategy_return_net",
    "buy_hold_return",
    "cash_return",
]

AGG_METRICS = ["accuracy", "auc", "strategy_return_net", "buy_hold_return", "cash_return", "cost"]


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested on synthetic data)
# ---------------------------------------------------------------------------


def enforce_embargo(embargo: int, horizon: int = TARGET_HORIZON) -> int:
    """Return ``embargo`` or raise if it purges less than the target horizon."""
    embargo = int(embargo)
    horizon = int(horizon)
    if horizon < 1:
        raise ValueError(f"horizon must be >= 1, got {horizon!r}")
    if embargo < horizon:
        raise ValueError(f"embargo={embargo} < target horizon={horizon}: embargo/purge must be >= horizon so train labels cannot leak into test")
    return embargo


def buy_and_hold_return(close: Any) -> float:
    """Buy & hold return over a close series: last/first - 1 (0 if <2 points)."""
    prices = pd.to_numeric(pd.Series(np.asarray(close, dtype=float)), errors="coerce").dropna().to_numpy()
    if len(prices) < 2 or prices[0] == 0:
        return 0.0
    return float(prices[-1] / prices[0] - 1.0)


def cash_return(*_args: Any, **_kwargs: Any) -> float:
    """Cash baseline: holding cash earns 0 by definition."""
    return 0.0


def summarize_series(values: Any) -> dict[str, float]:
    """mean/std(ddof=1)/min/max/count of a finite series; NaN stats when empty."""
    arr = pd.to_numeric(pd.Series(list(values)), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    if len(arr) == 0:
        return {"mean": float("nan"), "std": float("nan"), "min": float("nan"), "max": float("nan"), "n": 0}
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std(ddof=1)) if len(arr) > 1 else 0.0,
        "min": float(arr.min()),
        "max": float(arr.max()),
        "n": int(len(arr)),
    }


def aggregate_folds(folds: pd.DataFrame) -> pd.DataFrame:
    """Per-ticker mean/std/min of every metric (one row per ticker)."""
    cols = ["ticker", "n_folds"] + [f"{m}_{s}" for m in AGG_METRICS for s in ("mean", "std", "min")]
    if folds is None or folds.empty:
        return pd.DataFrame(columns=cols)
    rows: list[dict[str, Any]] = []
    for ticker, group in folds.groupby("ticker", sort=True):
        row: dict[str, Any] = {"ticker": str(ticker), "n_folds": int(len(group))}
        for metric in AGG_METRICS:
            stats = summarize_series(group[metric]) if metric in group else summarize_series([])
            row[f"{metric}_mean"] = stats["mean"]
            row[f"{metric}_std"] = stats["std"]
            row[f"{metric}_min"] = stats["min"]
        rows.append(row)
    return pd.DataFrame(rows, columns=cols)


def strategy_return_net(preds: Any, close: Any, cost: float) -> float:
    """Long(pred=1)/cash(pred=0) return, shifted one day, minus fold cost.

    Position decided at close of day t earns the close-to-close return of
    day t+1; same-day application would be look-ahead. ``cost`` is the
    framework's fold cost fraction (position changes x cost per side).
    """
    preds = np.asarray(preds)
    prices = np.asarray(close, dtype=float)
    if len(preds) < 2 or len(prices) < 2:
        return float(-cost)
    positions_prev = np.where(preds[:-1] > 0, 1.0, 0.0)
    daily = prices[1:] / prices[:-1] - 1.0
    gross = float(np.sum(positions_prev * daily[: len(positions_prev)]))
    return float(gross - float(cost))


# ---------------------------------------------------------------------------
# Walk-forward runner (framework-driven, enriched with AUC/returns)
# ---------------------------------------------------------------------------


class _RecordingClassifier:
    """Wraps a fold model and records predictions/probas for AUC/returns.

    ``walk_forward_validate`` only calls ``predict``; recording inside it
    lets the canonical runner reuse the framework's exact split/cost logic
    instead of duplicating the rolling-window loop.
    """

    def __init__(self, base: Any, sink: list[dict[str, Any]]) -> None:
        self._base = base
        self._sink = sink

    def fit(self, X: Any, y: Any) -> "_RecordingClassifier":
        self._base.fit(X, y)
        return self

    def predict(self, X: Any) -> np.ndarray:
        preds = np.asarray(self._base.predict(X))
        self._sink.append({"index": pd.Index(X.index), "preds": preds, "proba": self._pos_proba(X)})
        return preds

    def predict_proba(self, X: Any) -> np.ndarray:
        return np.asarray(self._base.predict_proba(X))

    def _pos_proba(self, X: Any) -> np.ndarray:
        classes = list(getattr(self._base, "classes_", [0, 1]))
        if len(classes) == 1:
            return np.full(len(X), 1.0 if classes[0] == 1 else 0.0)
        proba = np.asarray(self._base.predict_proba(X))
        col = classes.index(1) if 1 in classes else proba.shape[1] - 1
        return proba[:, col]


def _prepare_frame(df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    out = df.copy()
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"])
        out = out.sort_values("timestamp")
        out = out.set_index("timestamp")
    else:
        out.index = pd.to_datetime(out.index)
        out = out.sort_index()
    out = out.dropna(subset=[*feature_cols, "target", "close"])
    return out


def run_walk_forward_for_frame(
    df: pd.DataFrame,
    feature_cols: list[str],
    *,
    ticker: str = "?",
    train_size: int = DEFAULT_TRAIN_SIZE,
    test_size: int = DEFAULT_TEST_SIZE,
    step_size: int = DEFAULT_STEP_SIZE,
    embargo: int = DEFAULT_EMBARGO,
    horizon: int = TARGET_HORIZON,
    cost_per_side: float = DEFAULT_COST_PER_SIDE,
    n_estimators: int = DEFAULT_N_ESTIMATORS,
    random_state: int = 42,
    max_folds: int | None = None,
) -> pd.DataFrame:
    """Run framework walk-forward on one frame and enrich folds with AUC/returns."""
    embargo = enforce_embargo(embargo, horizon)
    if train_size < 10 or test_size < 2 or step_size < 1:
        raise ValueError(f"invalid window sizes: train={train_size} test={test_size} step={step_size}")
    if cost_per_side < 0:
        raise ValueError(f"cost_per_side must be >= 0, got {cost_per_side!r}")
    if max_folds is not None and max_folds < 1:
        raise ValueError(f"max_folds must be >= 1, got {max_folds!r}")

    prep = _prepare_frame(df, feature_cols)
    if max_folds is not None:
        # Truncating the tail yields exactly the first max_folds folds of the
        # full run (rolling forward only ever looks backwards), at a fraction
        # of the cost.
        needed = train_size + embargo + (max_folds - 1) * step_size + test_size
        prep = prep.iloc[:needed]

    sink: list[dict[str, Any]] = []

    def factory() -> _RecordingClassifier:
        base = RandomForestClassifier(
            n_estimators=int(n_estimators),
            random_state=int(random_state),
            n_jobs=-1,
            class_weight="balanced",
        )
        return _RecordingClassifier(base, sink)

    results = walk_forward_validate(
        prep,
        feature_cols,
        "target",
        factory,
        train_size=train_size,
        test_size=test_size,
        step_size=step_size,
        embargo=embargo,
        cost_bps=float(cost_per_side) * 10000.0,
    )
    if results.empty:
        return pd.DataFrame(columns=FOLD_COLUMNS)

    validate_no_lookahead(results, min_embargo=embargo, index=prep.index)

    if len(sink) != len(results):
        raise RuntimeError(f"recorded {len(sink)} fold predictions for {len(results)} folds")

    enriched = results.copy()
    enriched.insert(0, "ticker", str(ticker))
    aucs: list[float] = []
    gross_list: list[float] = []
    net_list: list[float] = []
    bh_list: list[float] = []
    cash_list: list[float] = []
    for i, (_, row) in enumerate(results.iterrows()):
        test_pos = train_size + embargo + i * step_size
        test_df = prep.iloc[test_pos : test_pos + test_size]
        preds = sink[i]["preds"]
        proba = np.asarray(sink[i]["proba"], dtype=float)
        y_test = test_df["target"].to_numpy()
        if len(np.unique(y_test)) > 1:
            aucs.append(float(roc_auc_score(y_test, proba)))
        else:
            aucs.append(float("nan"))
        cost = float(row["cost"])
        net = strategy_return_net(preds, test_df["close"].to_numpy(), cost)
        net_list.append(net)
        gross_list.append(float(net + cost))
        bh_list.append(buy_and_hold_return(test_df["close"].to_numpy()))
        cash_list.append(cash_return(test_df["close"].to_numpy()))

    enriched["auc"] = aucs
    enriched["strategy_return_gross"] = gross_list
    enriched["strategy_return_net"] = net_list
    enriched["buy_hold_return"] = bh_list
    enriched["cash_return"] = cash_list
    return enriched[FOLD_COLUMNS]


def make_synthetic_df(n: int = 900, seed: int = 42) -> pd.DataFrame:
    """Small synthetic frame (demo/offline mode only; never real evidence)."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    close = 100.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, size=n)))
    y = (x1 + 0.5 * x2 > 0).astype(int)
    return pd.DataFrame({"close": close, "x1": x1, "x2": x2, "target": y}, index=idx)


# ---------------------------------------------------------------------------
# Data discovery / loading
# ---------------------------------------------------------------------------


def discover_ticker_files(interim_dir: Path, requested: list[str] | None = None) -> dict[str, Path]:
    """Map ticker -> interim CSV for every ``features_<TICKER>_ml_ready.csv``."""
    files = {p.stem.removeprefix("features_").removesuffix("_ml_ready"): p for p in sorted(interim_dir.glob("features_*_ml_ready.csv"))}
    if requested:
        wanted = [t.upper() for t in requested]
        files = {t: files[t] for t in wanted if t in files}
    return files


def load_ticker_frame(path: Path) -> tuple[pd.DataFrame, list[str]]:
    df = pd.read_csv(path, parse_dates=["timestamp"])
    feature_cols = available_feature_cols(df)
    if not feature_cols:
        raise ValueError(f"{path}: no known feature columns found")
    for col in ("timestamp", "close", "target"):
        if col not in df.columns:
            raise ValueError(f"{path}: missing required column {col!r}")
    return df, feature_cols


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------


def _fmt(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not np.isfinite(number) else f"{number:.4f}"


def render_report(
    *,
    mode: str,
    synthetic: bool,
    aggregate: pd.DataFrame,
    folds: pd.DataFrame,
    embargo: int,
    horizon: int,
    cost_per_side: float,
    train_size: int,
    test_size: int,
    step_size: int,
    n_estimators: int,
    max_folds: int | None,
    notes: list[str],
) -> str:
    lines: list[str] = []
    lines.append("# Walk-forward canónico OOS — EVAL-WF-001")
    lines.append("")
    if synthetic:
        lines.append(
            "> **MODO SINTÉTICO / DEMO** — estos números NO son evidencia empírica: "
            "no había datos reales de interim disponibles (o se pidió `--synthetic`). "
            "Sirven solo para verificar que el pipeline corre de punta a punta."
        )
        lines.append("")
    else:
        lines.append("> **Datos reales** de `data/interim/features_*_ml_ready.csv`. Evaluación walk-forward out-of-sample por ticker y fold (no split único 80/20).")
        lines.append("")
    lines.append("## Metodología")
    lines.append("")
    lines.append(
        f"- Ventanas rolling (framework `inversion/backtest/walk_forward_framework.walk_forward_validate`): "
        f"train={train_size}, test={test_size}, step={step_size}" + (f", max_folds={max_folds}" if max_folds else "") + "."
    )
    lines.append(
        f"- **Embargo/purge = {embargo} filas >= horizonte del target = {horizon}** (label 5d). "
        "Un embargo menor aborta antes de entrenar; `validate_no_lookahead(min_embargo=…)` verifica cada fold."
    )
    lines.append(
        f"- **Coste por lado = {cost_per_side:.4f} ({cost_per_side * 10000:.0f} bps)** = 0.1% comisión + 0.05% slippage "
        "(convención del repo en `inversion/trading/viabilidad.py`: `COST_PER_TRADE + SLIPPAGE`), configurable con "
        "`--cost-per-side`. Se aplica vía el `cost_bps` del framework sobre cada cambio de posición dentro del fold."
    )
    lines.append(f"- Modelo por fold: `RandomForestClassifier(n_estimators={n_estimators}, class_weight='balanced')` reentrenado en cada ventana.")
    lines.append(
        "- Estrategia: long si la predicción del día anterior es 1, cash si es 0 (sin look-ahead intradía); "
        "retorno neto = bruto − coste del fold. Features crudas (árboles: sin leakage de scaler)."
    )
    lines.append("- Baselines por fold, sobre el mismo span de test: buy & hold (`close_último/close_primero − 1`) y cash (0).")
    lines.append("- AUC = NaN en folds de una sola clase en test (sin barras inventadas).")
    lines.append("")
    lines.append("## Resumen por ticker (media / std / min entre folds)")
    lines.append("")
    if aggregate.empty:
        lines.append("_Sin folds suficientes para los tamaños de ventana pedidos._")
    else:
        lines.append(
            "| ticker | folds | accuracy media | accuracy std | accuracy min | AUC media | AUC std | AUC min | "
            "estrategia neta media | estrategia neta std | estrategia neta min | B&H media | B&H std | B&H min | cash | coste medio |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for _, r in aggregate.iterrows():
            lines.append(
                f"| {r['ticker']} | {int(r['n_folds'])} | {_fmt(r['accuracy_mean'])} | {_fmt(r['accuracy_std'])} | {_fmt(r['accuracy_min'])} "
                f"| {_fmt(r['auc_mean'])} | {_fmt(r['auc_std'])} | {_fmt(r['auc_min'])} "
                f"| {_fmt(r['strategy_return_net_mean'])} | {_fmt(r['strategy_return_net_std'])} | {_fmt(r['strategy_return_net_min'])} "
                f"| {_fmt(r['buy_hold_return_mean'])} | {_fmt(r['buy_hold_return_std'])} | {_fmt(r['buy_hold_return_min'])} "
                f"| {_fmt(r['cash_return_mean'])} | {_fmt(r['cost_mean'])} |"
            )
    lines.append("")
    if mode == "real":
        lines.append(
            "Lectura: compara AUC media vs 0.5 (azar) y accuracy vs la tasa base de cada fold; "
            "la estrategia neta solo es comparable con B&H/cash ya descontados los costes de turnover."
        )
        lines.append("")
    lines.append("## Folds por ticker")
    lines.append("")
    if folds.empty:
        lines.append("_Sin folds._")
    else:
        for ticker, group in folds.groupby("ticker", sort=True):
            lines.append(f"### {ticker}")
            lines.append("")
            lines.append("| fold | test_start | test_end | n_test | accuracy | AUC | pos. changes | coste | estrategia neta | estrategia bruta | B&H | cash |")
            lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
            for _, r in group.iterrows():
                lines.append(
                    f"| {int(r['period'])} | {pd.Timestamp(r['test_start']).date()} | {pd.Timestamp(r['test_end']).date()} "
                    f"| {int(r['n_test'])} | {_fmt(r['accuracy'])} | {_fmt(r['auc'])} | {int(r['position_changes'])} "
                    f"| {_fmt(r['cost'])} | {_fmt(r['strategy_return_net'])} | {_fmt(r['strategy_return_gross'])} "
                    f"| {_fmt(r['buy_hold_return'])} | {_fmt(r['cash_return'])} |"
                )
            lines.append("")
    if notes:
        lines.append("## Notas de ejecución")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    lines.append("## Cómo reproducir")
    lines.append("")
    lines.append("```bash")
    lines.append("uv run python scripts/walk_forward_canonical.py" + (" --synthetic" if synthetic else ""))
    lines.append("uv run pytest tests/test_walk_forward_canonical.py -q")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walk_forward_canonical",
        description="Canonical walk-forward OOS evaluation per ticker/fold with embargo >= horizon and transaction costs (EVAL-WF-001).",
    )
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers to evaluate (default: every ticker with interim data).")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR, help="Directory with features_<TICKER>_ml_ready.csv files.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown report to write.")
    parser.add_argument("--synthetic", action="store_true", help="Run on synthetic demo data instead of interim data (report says so).")
    parser.add_argument(
        "--embargo", type=int, default=DEFAULT_EMBARGO, help=f"Embargo/purge rows between train and test (default {DEFAULT_EMBARGO}, must be >= --horizon)."
    )
    parser.add_argument("--horizon", type=int, default=TARGET_HORIZON, help=f"Target horizon in rows (default {TARGET_HORIZON}). Embargo must be >= horizon.")
    parser.add_argument(
        "--cost-per-side",
        type=float,
        default=DEFAULT_COST_PER_SIDE,
        help=f"Transaction cost per side as a fraction (default {DEFAULT_COST_PER_SIDE} = 15 bps: 0.1%% commission + 0.05%% slippage).",
    )
    parser.add_argument("--train-size", type=int, default=DEFAULT_TRAIN_SIZE, help=f"Rolling train window rows (default {DEFAULT_TRAIN_SIZE}).")
    parser.add_argument("--test-size", type=int, default=DEFAULT_TEST_SIZE, help=f"Test window rows per fold (default {DEFAULT_TEST_SIZE}).")
    parser.add_argument("--step-size", type=int, default=DEFAULT_STEP_SIZE, help=f"Step between folds (default {DEFAULT_STEP_SIZE}).")
    parser.add_argument("--max-folds", type=int, default=None, help="Limit folds per ticker (default: all folds that fit).")
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS, help=f"RandomForest trees per fold (default {DEFAULT_N_ESTIMATORS}).")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default 42).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    embargo = enforce_embargo(args.embargo, args.horizon)
    if args.cost_per_side < 0:
        raise SystemExit(f"--cost-per-side must be >= 0, got {args.cost_per_side!r}")

    notes: list[str] = []
    synthetic = bool(args.synthetic)
    frames: dict[str, tuple[pd.DataFrame, list[str]]] = {}

    if synthetic:
        frames["SYNTH"] = (make_synthetic_df(seed=args.seed), ["x1", "x2"])
        notes.append("Synthetic demo data generated in-process (`make_synthetic_df`); no interim CSV was read.")
    else:
        files = discover_ticker_files(args.interim_dir, args.tickers)
        if args.tickers:
            missing = [t.upper() for t in args.tickers if t.upper() not in files]
            if missing:
                notes.append(f"Tickers without interim data (skipped): {', '.join(missing)}.")
        for ticker, path in files.items():
            try:
                frames[ticker] = load_ticker_frame(path)
            except Exception as exc:  # keep going: one bad file must not kill the canonical report
                notes.append(f"{ticker}: skipped ({exc}).")
        if not frames:
            synthetic = True
            frames["SYNTH"] = (make_synthetic_df(seed=args.seed), ["x1", "x2"])
            notes.append(f"No interim data found in {args.interim_dir}; fell back to synthetic demo data. This report is NOT empirical evidence.")

    all_folds: list[pd.DataFrame] = []
    for ticker in sorted(frames):
        df, feature_cols = frames[ticker]
        folds = run_walk_forward_for_frame(
            df,
            feature_cols,
            ticker=ticker,
            train_size=args.train_size,
            test_size=args.test_size,
            step_size=args.step_size,
            embargo=embargo,
            horizon=args.horizon,
            cost_per_side=args.cost_per_side,
            n_estimators=args.n_estimators,
            random_state=args.seed,
            max_folds=args.max_folds,
        )
        if folds.empty:
            notes.append(f"{ticker}: 0 folds (not enough rows for train={args.train_size} + embargo={embargo} + test={args.test_size}).")
            continue
        all_folds.append(folds)
        stats = summarize_series(folds["accuracy"])
        notes.append(f"{ticker}: {len(folds)} folds, {len(feature_cols)} features, mean accuracy {stats['mean']:.4f}.")

    folds_all = pd.concat(all_folds, ignore_index=True) if all_folds else pd.DataFrame(columns=FOLD_COLUMNS)
    aggregate = aggregate_folds(folds_all)

    report = render_report(
        mode="synthetic" if synthetic else "real",
        synthetic=synthetic,
        aggregate=aggregate,
        folds=folds_all,
        embargo=embargo,
        horizon=args.horizon,
        cost_per_side=args.cost_per_side,
        train_size=args.train_size,
        test_size=args.test_size,
        step_size=args.step_size,
        n_estimators=args.n_estimators,
        max_folds=args.max_folds,
        notes=notes,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")

    print(f"mode={'synthetic' if synthetic else 'real'} embargo={embargo} cost_per_side={args.cost_per_side}")
    if not aggregate.empty:
        for _, r in aggregate.iterrows():
            print(
                f"{r['ticker']}: folds={int(r['n_folds'])} accuracy={_fmt(r['accuracy_mean'])} AUC={_fmt(r['auc_mean'])} "
                f"strategy_net={_fmt(r['strategy_return_net_mean'])} buy_hold={_fmt(r['buy_hold_return_mean'])} cash={_fmt(r['cash_return_mean'])}"
            )
    print(f"report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
