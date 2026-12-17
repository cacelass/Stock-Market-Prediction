"""Registro de experimentos para control del sobreajuste (PBO / DSR)."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Optional, Any
import numpy as np
from scipy import stats as _stats

__all__ = [
    "ExperimentRecord",
    "PBOResult",
    "DSRResult",
    "ExperimentRegistry",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class ExperimentRecord:
    """Registro de un experimento."""

    experiment_id: str
    dataset_hash: str
    period_start: str
    period_end: str
    config: dict[str, Any]
    n_trials: int
    oos_metric: float
    baseline_metric: float
    promoted: bool
    timestamp: str


@dataclass(frozen=True)
class PBOResult:
    """Resultado de Probability of Backtest Overfitting."""

    pbo: float
    n_strategies: int
    n_combinations: int
    is_overfit: bool
    description: str


@dataclass(frozen=True)
class DSRResult:
    """Resultado de Deflated Sharpe Ratio."""

    sharpe_observed: float
    sharpe_deflated: float
    n_trials: int
    skewness: float
    kurtosis: float
    is_significant: bool


class ExperimentRegistry:
    """Registro persistente de experimentos + métricas anti-sobreajuste."""

    def __init__(self, store_dir: str = "reports/experiments") -> None:
        self.store_dir = Path(store_dir)

    def _path(self, experiment_id: str) -> Path:
        return self.store_dir / f"{experiment_id}.json"

    def register(self, record: ExperimentRecord) -> str:
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self._path(record.experiment_id).write_text(
            json.dumps(asdict(record), indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        return record.experiment_id

    def get(self, experiment_id: str) -> Optional[ExperimentRecord]:
        path = self._path(experiment_id)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        try:
            return ExperimentRecord(**data)
        except TypeError:
            return None

    def list_all(self) -> list[ExperimentRecord]:
        if not self.store_dir.exists():
            return []
        records: list[ExperimentRecord] = []
        for path in sorted(self.store_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                records.append(ExperimentRecord(**data))
            except (json.JSONDecodeError, OSError, TypeError):
                continue
        records.sort(key=lambda r: (r.timestamp, r.experiment_id))
        return records

    def compute_pbo(self, returns_matrix: np.ndarray) -> PBOResult:
        R = np.asarray(returns_matrix, dtype=float)
        if R.ndim != 2:
            raise ValueError("returns_matrix debe ser 2D")
        if R.shape[0] < R.shape[1]:
            R = R.T
        T, N = R.shape
        if N < 2 or T < 2:
            return PBOResult(
                pbo=0.0,
                n_strategies=int(N),
                n_combinations=0,
                is_overfit=False,
                description="datos insuficientes para CSCV",
            )

        S = 16
        while S > 2 and T // S < 1:
            S -= 2
        if S < 2:
            S = 2
        if S % 2:
            S -= 1
        if S < 2:
            S = 2

        block = T // S
        R = R[: S * block, :]
        groups = [R[i * block : (i + 1) * block, :] for i in range(S)]
        is_size = S // 2

        n_comb = 0
        n_over = 0
        for is_idx in combinations(range(S), is_size):
            is_set = set(is_idx)
            oos_idx = [i for i in range(S) if i not in is_set]
            R_is = np.concatenate([groups[i] for i in is_idx], axis=0)
            R_oos = np.concatenate([groups[i] for i in oos_idx], axis=0)

            is_perf = R_is.mean(axis=0) / (R_is.std(axis=0, ddof=0) + 1e-12)
            oos_perf = R_oos.mean(axis=0) / (R_oos.std(axis=0, ddof=0) + 1e-12)

            best = int(np.argmax(is_perf))
            median_oos = float(np.median(oos_perf))
            if float(oos_perf[best]) < median_oos:
                n_over += 1
            n_comb += 1

        pbo = (n_over / n_comb) if n_comb else 0.0
        return PBOResult(
            pbo=float(pbo),
            n_strategies=int(N),
            n_combinations=int(n_comb),
            is_overfit=bool(pbo > 0.5),
            description=(f"CSCV con S={S} bloques, {n_comb} combinaciones; PBO={pbo:.4f}"),
        )

    def compute_dsr(
        self,
        returns: np.ndarray,
        n_trials: int = 1,
        benchmark_sharpe: float = 0.0,
    ) -> DSRResult:
        r = np.asarray(returns, dtype=float).ravel()
        n = r.size
        if n < 2:
            return DSRResult(
                sharpe_observed=0.0,
                sharpe_deflated=0.0,
                n_trials=int(n_trials),
                skewness=0.0,
                kurtosis=0.0,
                is_significant=False,
            )

        mean = float(np.mean(r))
        std = float(np.std(r, ddof=1))
        sharpe = mean / std if std > 0 else 0.0

        skew = float(_stats.skew(r))
        kurt_excess = float(_stats.kurtosis(r))
        kurt4 = kurt_excess + 3.0

        var_sr = (1.0 - skew * sharpe + (kurt4 - 1.0) / 4.0 * sharpe * sharpe) / (n - 1)
        std_sr = math.sqrt(max(var_sr, 1e-12))

        if n_trials is None or int(n_trials) <= 1:
            e_max = float(benchmark_sharpe)
        else:
            nt = int(n_trials)
            nt = max(nt, 2)
            z1 = float(_stats.norm.ppf(1.0 - 1.0 / nt))
            z2 = float(_stats.norm.ppf(1.0 - 1.0 / (nt * math.e)))
            gamma = 0.5772156649015329
            e_max = std_sr * ((1.0 - gamma) * z1 + gamma * z2)
        e_max = max(float(e_max), float(benchmark_sharpe))

        dsr = (sharpe - e_max) / std_sr if std_sr > 0 else 0.0

        return DSRResult(
            sharpe_observed=float(sharpe),
            sharpe_deflated=float(dsr),
            n_trials=int(n_trials),
            skewness=skew,
            kurtosis=kurt_excess,
            is_significant=bool(dsr > 0.0),
        )

    def to_markdown(self, records: list[ExperimentRecord]) -> str:
        lines = ["# Experimentos", ""]
        lines.append("| experiment_id | period_start | period_end | n_trials | oos_metric | baseline_metric | promoted |")
        lines.append("|---|---|---|---|---|---|---|")
        for rec in records:
            lines.append(
                f"| {rec.experiment_id} | {rec.period_start} | {rec.period_end} | "
                f"{rec.n_trials} | {rec.oos_metric} | {rec.baseline_metric} | "
                f"{'yes' if rec.promoted else 'no'} |"
            )
        lines.append("")
        return "\n".join(lines)
