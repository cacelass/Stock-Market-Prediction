"""edgebet — Counterfactual Analysis."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, cast

__all__ = ["CounterfactualScenario", "CounterfactualReport", "CounterfactualEngine"]


@dataclass(frozen=True)
class CounterfactualScenario:
    name: str
    description: str
    filter_fn: str
    n_bets: int
    yield_real: float
    max_drawdown: float
    roi: float
    sharpe: float


@dataclass(frozen=True)
class CounterfactualReport:
    baseline_name: str
    baseline_yield: float
    scenarios: list[CounterfactualScenario]
    best_scenario: str
    improvement_pct: float


def _pnl_of(bet: dict[str, Any]) -> float:
    if "pnl" in bet:
        return float(bet["pnl"])
    if "profit" in bet:
        return float(bet["profit"])
    odds = float(bet.get("odds", bet.get("price", bet.get("odd", 1.0))))
    stake = float(bet.get("stake", 1.0))
    won = _won(bet)
    if won:
        return stake * (odds - 1.0)
    return -stake


def _won(bet: dict[str, Any]) -> bool:
    if "won" in bet:
        v = bet["won"]
        if isinstance(v, str):
            return v.lower() in ("1", "true", "win", "w", "yes")
        return bool(v)
    if "result" in bet:
        r = str(bet["result"]).lower()
        return r in ("win", "w", "1", "true", "won")
    if "outcome" in bet and "selection" in bet:
        return str(bet["outcome"]).lower() == str(bet["selection"]).lower()
    # if pnl/profit provided, infer
    if "pnl" in bet or "profit" in bet:
        return _pnl_raw(bet) > 0
    return False


def _pnl_raw(bet: dict[str, Any]) -> float:
    if "pnl" in bet:
        return float(bet["pnl"])
    return float(bet["profit"])


def _metrics(bets: list[dict[str, Any]]) -> tuple[int, float, float, float, float]:
    n = len(bets)
    if n == 0:
        return 0, 0.0, 0.0, 0.0, 0.0
    pnls = [_pnl_of(b) for b in bets]
    stakes = [float(b.get("stake", 1.0)) for b in bets]
    total_staked = float(sum(stakes))
    total_pnl = float(sum(pnls))
    yield_real = total_pnl / total_staked if total_staked > 0 else 0.0
    # roi vs bankroll 100
    roi = total_pnl / 100.0
    # sharpe per bet (pnl)
    import statistics

    if n > 1:
        sd = statistics.pstdev(pnls)
        sharpe = (sum(pnls) / n) / sd if sd > 0 else 0.0
    else:
        sharpe = 0.0
    # max drawdown
    bankroll = 100.0
    peak = bankroll
    min_dd = 0.0
    for p in pnls:
        bankroll += p
        if bankroll > peak:
            peak = bankroll
        dd = (bankroll - peak) / peak if peak > 0 else 0.0
        if dd < min_dd:
            min_dd = dd
    max_drawdown = float(min_dd)
    return n, float(yield_real), max_drawdown, float(roi), float(sharpe)


class CounterfactualEngine:
    def __init__(self) -> None:
        self._scenarios: list[tuple[str, str, Callable[[list[dict[str, Any]]], list[dict[str, Any]]]]] = []

    def add_scenario(self, name: str, description: str, filter_fn: Callable[..., Any]) -> None:
        self._scenarios.append((name, description, filter_fn))

    def run(self, bets: list[dict[str, Any]]) -> CounterfactualReport:
        bets = list(bets)
        # baseline
        base_n, base_yield, base_dd, base_roi, base_sharpe = _metrics(bets)
        baseline_name = "baseline"
        scenarios: list[CounterfactualScenario] = []
        # Should baseline be included in scenarios? We keep separate; but best may be baseline.
        best_name = baseline_name
        best_yield = base_yield
        for name, desc, fn in self._scenarios:
            try:
                filtered = list(fn(list(bets)))
            except Exception:
                filtered = []
            n, y, dd, roi, sharpe = _metrics(filtered)
            sc = CounterfactualScenario(
                name=name,
                description=desc,
                filter_fn=desc,
                n_bets=n,
                yield_real=y,
                max_drawdown=dd,
                roi=roi,
                sharpe=sharpe,
            )
            scenarios.append(sc)
            if y > best_yield:
                best_yield = y
                best_name = name

        if base_yield != 0:
            improvement_pct = (best_yield - base_yield) / abs(base_yield) * 100.0
        else:
            improvement_pct = 0.0 if best_yield == base_yield else float("inf")
        if not math.isfinite(improvement_pct):
            improvement_pct = 0.0

        return CounterfactualReport(
            baseline_name=baseline_name,
            baseline_yield=base_yield,
            scenarios=scenarios,
            best_scenario=best_name,
            improvement_pct=float(improvement_pct),
        )

    def to_markdown(self, report: CounterfactualReport) -> str:
        lines = []
        lines.append(f"# Counterfactual Analysis")
        lines.append("")
        lines.append(f"Baseline: **{report.baseline_name}** (yield={report.baseline_yield:.4f})")
        lines.append("")
        lines.append("| Scenario | n_bets | yield | max_dd | roi | sharpe |")
        lines.append("|---|---|---|---|---|---|")
        # include baseline row
        lines.append(f"| {report.baseline_name} | - | {report.baseline_yield:.4f} | - | - | - |")
        for s in report.scenarios:
            lines.append(f"| {s.name} | {s.n_bets} | {s.yield_real:.4f} | {s.max_drawdown:.4f} | {s.roi:.4f} | {s.sharpe:.4f} |")
        lines.append("")
        lines.append(f"Best scenario: **{report.best_scenario}** (improvement {report.improvement_pct:.2f}%)")
        return "\n".join(lines)
