"""RISK-014: gobernador de riesgo opt-in para el scan.

Compone los tres controles evaluados en `experiments/risk_governor_ablation.py`:

- circuit breaker de rachas (`CircuitBreakerEngine`),
- probabilidad de ruina por bootstrap rodante de retornos,
- change point CUSUM sobre la serie de Brier.

El gobernador **no está activo por defecto**: `apply_governor_to_signals` es un
no-op salvo que `EDGEBET_RISK_GOVERNOR=1`. La ablación mostró que los tres
controles empeoran el ROI y no evitan la ruina sobre el historial actual, así
que el flag queda apagado; el cableado existe para poder reevaluarlo cuando el
modelo tenga edge positivo OOS.

Estado por liga persistido en `reports/risk_governor_state.json`; reset manual:

    python -m edgebet.risk.governor --reset --sector all
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np

from inversion.monitoring.change_point import cusum_change_points
from inversion.risk.circuit_breakers import BreakerState, CircuitBreakerEngine

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STATE_PATH = ROOT / "reports/risk_governor_state.json"
HISTORY_DIR = ROOT / "reports/audit_bets_history"

CB_WINDOW = 10
CB_MARGIN = 0.30
CB_COOLDOWN = 20
RUIN_WINDOW = 200
RUIN_HORIZON = 100
RUIN_SIMS = 500
RUIN_THRESHOLD = 0.10
RUIN_COOLDOWN = 20
CP_BASELINE = 50
CP_DRIFT = 0.75
CP_THRESHOLD = 8.0
CP_COOLDOWN = 20
CP_RECENT = 10


@dataclass(frozen=True)
class GovernorDecision:
    """Multiplicador de stake y motivos de una evaluación por liga."""

    sector: str
    stake_multiplier: float
    reasons: tuple[str, ...]
    state: dict[str, Any]


def bootstrap_ruin(
    returns: np.ndarray,
    *,
    n_sims: int = RUIN_SIMS,
    horizon: int = RUIN_HORIZON,
    seed: int = 7,
    ruin_level: float = 0.5,
) -> float:
    """P(ruina) por bootstrap i.i.d. de retornos por unidad apostada."""
    r = np.asarray(returns, dtype=float)
    if r.size == 0:
        return 1.0
    rng = np.random.default_rng(seed)
    draws = rng.choice(r, size=(n_sims, horizon), replace=True)
    paths = np.cumprod(1.0 + draws, axis=1)
    return float((paths[:, -1] < ruin_level).mean())


class RiskGovernor:
    """Gobernador con estado por liga y reset manual."""

    def __init__(self, state_path: str | Path | None = None) -> None:
        self.state_path = Path(state_path) if state_path else DEFAULT_STATE_PATH
        self._state = self._load()

    def _load(self) -> dict[str, Any]:
        try:
            return cast(dict[str, Any], json.loads(self.state_path.read_text(encoding="utf-8")))
        except Exception:
            return {"sectors": {}}

    def _save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.state_path)

    def _sector_state(self, sector: str) -> dict[str, Any]:
        sectors: dict[str, Any] = self._state.setdefault("sectors", {})
        state: dict[str, Any] = sectors.setdefault(
            sector,
            {"pause": 0, "half": 0, "last_event": None, "manual_reset_at": None},
        )
        return state

    def state(self, sector: str) -> dict[str, Any]:
        return dict(self._sector_state(sector))

    def reset(self, sector: str | None = None, manual: bool = True) -> None:
        """Limpia el estado de una liga (o de todas) y lo persiste."""
        if sector is None:
            self._state = {"sectors": {}}
        else:
            self._state.setdefault("sectors", {}).pop(sector, None)
        if manual:
            self._state.setdefault("sectors", {}).setdefault(
                sector or "_all",
                {"pause": 0, "half": 0, "last_event": None, "manual_reset_at": None},
            )["manual_reset_at"] = True
        self._save()

    def evaluate(
        self,
        sector: str,
        *,
        recent_results: list[bool],
        expected_win_rate: float,
        returns: list[float],
        brier_series: list[float],
        update: bool = True,
    ) -> GovernorDecision:
        """Evalúa los tres controles y devuelve el multiplicador para el scan.

        `recent_results`/`returns`/`brier_series` deben venir de apuestas ya
        liquidadas (nunca de la señal que se está evaluando). El estado de
        pausa/medio stake se descuenta una vez por llamada (un scan).
        """
        st = self._sector_state(sector)
        reasons: list[str] = []
        multiplier = 1.0

        if st["pause"] > 0:
            multiplier = 0.0
            reasons.append("circuit_breaker:pause")
            if update:
                st["pause"] -= 1
        elif st["half"] > 0:
            multiplier = 0.5
            reasons.append("risk:half")
            if update:
                st["half"] -= 1

        if len(recent_results) >= CB_WINDOW:
            engine = CircuitBreakerEngine(
                loss_window_size=CB_WINDOW, loss_threshold_pct=CB_MARGIN
            )
            cb = engine.evaluate_all({
                "recent_results": list(recent_results),
                "win_rate_expected": float(expected_win_rate),
            })
            if cb.state == BreakerState.AUDIT:
                multiplier = 0.0
                reasons.append("circuit_breaker:audit")
                if update:
                    st["pause"] = CB_COOLDOWN
                    st["last_event"] = "circuit_breaker"
        if len(returns) >= RUIN_WINDOW:
            ruin = bootstrap_ruin(np.asarray(returns[-RUIN_WINDOW:], dtype=float), seed=7)
            if ruin > RUIN_THRESHOLD:
                multiplier = min(multiplier, 0.5)
                reasons.append(f"risk_of_ruin:{ruin:.3f}")
                if update:
                    st["half"] = max(st["half"], RUIN_COOLDOWN)
                    st["last_event"] = "risk_of_ruin"
        if len(brier_series) >= CP_BASELINE:
            alarms = cusum_change_points(
                np.asarray(brier_series), baseline_size=CP_BASELINE,
                drift=CP_DRIFT, threshold=CP_THRESHOLD, cooldown=10,
            )
            recent = [a for a in alarms if a.index >= len(brier_series) - CP_RECENT]
            if any(a.direction == "up" for a in recent):
                multiplier = min(multiplier, 0.5)
                reasons.append("change_point:up")
                if update:
                    st["half"] = max(st["half"], CP_COOLDOWN)
                    st["last_event"] = "change_point"

        if update:
            self._save()
        return GovernorDecision(
            sector=sector,
            stake_multiplier=float(multiplier),
            reasons=tuple(reasons),
            state=dict(st),
        )


def _load_sector_history(sector: str) -> dict[str, list[Any]]:
    """Últimas apuestas liquidadas de una liga para alimentar al gobernador."""
    import pandas as pd

    path = HISTORY_DIR / f"{sector}.csv"
    if not path.exists():
        return {"won": [], "p": [], "ret": [], "brier": []}
    df = pd.read_csv(path).sort_values("date").tail(RUIN_WINDOW)
    p = ((df["ev"] + 1.0) / df["odds"]).clip(0.0, 1.0)
    won = df["won"].astype(bool)
    ret = np.where(won, df["odds"] - 1.0, -1.0)
    brier = (p - won.astype(float)) ** 2
    return {
        "won": won.tolist(),
        "p": p.tolist(),
        "ret": ret.tolist(),
        "brier": brier.tolist(),
    }


def apply_governor_to_signals(
    signals: list[dict[str, Any]],
    *,
    state_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Aplica el gobernador a las señales del scan si el flag está activo.

    No-op salvo `EDGEBET_RISK_GOVERNOR=1`. Agrupa por liga, evalúa una vez por
    liga y multiplica el stake; deja trazabilidad en `_governor_multiplier`.
    """
    if os.environ.get("EDGEBET_RISK_GOVERNOR") != "1":
        return signals
    governor = RiskGovernor(state_path)
    by_sector: dict[str, list[dict[str, Any]]] = {}
    for s in signals:
        by_sector.setdefault(str(s.get("sector", "laliga")), []).append(s)
    for sector, group in by_sector.items():
        hist = _load_sector_history(sector)
        expected = float(np.mean(hist["p"])) if hist["p"] else 0.5
        decision = governor.evaluate(
            sector,
            recent_results=hist["won"],
            expected_win_rate=expected,
            returns=hist["ret"],
            brier_series=hist["brier"],
        )
        for s in group:
            s["stake"] = round(float(s.get("stake", 0.0)) * decision.stake_multiplier, 2)
            s["_governor_multiplier"] = decision.stake_multiplier
            if decision.reasons:
                s["_governor_reason"] = ";".join(decision.reasons)
    return signals


def main() -> None:
    ap = argparse.ArgumentParser(description="Reset manual del gobernador de riesgo")
    ap.add_argument("--reset", action="store_true", help="limpia el estado")
    ap.add_argument("--sector", default="all", help="liga o 'all'")
    args = ap.parse_args()
    if not args.reset:
        ap.error("usa --reset")
    sector = None if args.sector == "all" else args.sector
    RiskGovernor().reset(sector, manual=True)
    print(f"reset manual: {args.sector}")


if __name__ == "__main__":
    main()
