"""Monitor de convergencia: curvas, mejora marginal y EI (OPT-001).

La EI se calcula con un surrogate GP **auxiliar** sobre los trials observados.
No es una propiedad nativa de TPE/CMA-ES: es un diagnóstico para decidir si
merece la pena seguir explorando. Si no hay suficientes trials o el GP falla,
devuelve ``None`` en vez de inventar un número.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

import numpy as np

from inversion.optimization.uncertainty_estimator import (
    is_significant_improvement,
    minimum_detectable_effect,
    standard_error,
)


@dataclass(frozen=True)
class TrialRecord:
    number: int
    value: float
    params: dict[str, Any] = field(default_factory=dict)
    duration_s: float | None = None


def encode_params(
    params: Mapping[str, Any],
    space: Mapping[str, Mapping[str, Any]],
) -> np.ndarray:
    """Codifica un dict de params en un vector numérico normalizado [0,1].

    Soporta int/float (con log) y categóricos (one-hot). Las claves del espacio
    determinan el orden; un parámetro ausente se codifica como 0.5/0.
    """
    vec: list[float] = []
    for key, spec in space.items():
        if str(key).startswith("_"):
            continue
        kind = str(spec.get("type", "float"))
        if kind in ("int", "float"):
            lo, hi = float(spec["low"]), float(spec["high"])
            val = params.get(key)
            if val is None:
                vec.append(0.5)
                continue
            if spec.get("log") and lo > 0 and hi > 0:
                v = (np.log(float(val)) - np.log(lo)) / (np.log(hi) - np.log(lo))
            else:
                v = (float(val) - lo) / (hi - lo) if hi > lo else 0.5
            vec.append(float(np.clip(v, 0.0, 1.0)))
        else:
            choices = list(spec.get("choices") or [])
            val = params.get(key)
            vec.extend(1.0 if val == c else 0.0 for c in choices)
    return np.asarray(vec, dtype=float)


class ConvergenceMonitor:
    """Estado de convergencia de un estudio de Optuna (o de cualquier serie)."""

    def __init__(self, space: Mapping[str, Mapping[str, Any]] | None = None) -> None:
        self.space = dict(space or {})
        self.records: list[TrialRecord] = []

    def add(self, record: TrialRecord) -> None:
        if np.isfinite(record.value):
            self.records.append(record)

    @property
    def n(self) -> int:
        return len(self.records)

    def values(self) -> np.ndarray:
        return np.asarray([r.value for r in self.records], dtype=float)

    def best(self) -> float | None:
        vals = self.values()
        return float(vals.min()) if len(vals) else None

    def best_curve(self) -> list[float]:
        vals = self.values()
        if not len(vals):
            return []
        return [float(x) for x in np.minimum.accumulate(vals)]

    def marginal_improvement(self, window: int = 20) -> float:
        """Mejora del mejor valor en la última ventana (positiva = mejora)."""
        vals = self.best_curve()
        if len(vals) < 2:
            return 0.0
        window = max(1, min(int(window), len(vals) - 1))
        return float(vals[-window - 1] - vals[-1])

    def improvement_std(self, window: int = 20) -> float:
        vals = self.values()
        if len(vals) < 2:
            return 0.0
        tail = vals[-max(2, min(window, len(vals))):]
        return float(np.std(tail, ddof=1))

    def unique_fraction(self) -> float:
        """Fracción de valores distintos (señal de objetivo discreto/meseta)."""
        vals = self.values()
        if not len(vals):
            return 0.0
        return float(len(np.unique(np.round(vals, 12))) / len(vals))

    def windows_without_improvement(
        self, window: int = 20, tol: float = 0.0,
    ) -> int:
        """Ventanas consecutivas sin mejora > ``tol``."""
        vals = self.best_curve()
        if len(vals) <= window:
            return 0
        count = 0
        end = len(vals)
        while end - window >= 0:
            prev = vals[end - window - 1]
            cur = vals[end - 1]
            if prev - cur > tol:
                break
            count += 1
            end -= window
        return count

    def expected_improvement_diagnostic(
        self,
        candidates: np.ndarray,
        *,
        f_best: float | None = None,
        min_trials: int = 10,
        seed: int = 42,
    ) -> float | None:
        """Máxima EI sobre un pool de candidatos, con un GP auxiliar.

        ``candidates`` es una matriz (n, d) ya codificada con ``encode_params``.
        Devuelve ``None`` si no hay datos suficientes o el GP falla.
        """
        if not self.space or self.n < min_trials or len(candidates) == 0:
            return None
        try:
            from sklearn.gaussian_process import GaussianProcessRegressor
            from sklearn.gaussian_process.kernels import Matern, WhiteKernel
            from scipy.stats import norm as _norm
        except Exception:
            return None

        x = np.vstack([encode_params(r.params, self.space) for r in self.records])
        y = self.values()
        if x.shape[1] != candidates.shape[1]:
            return None
        if float(np.ptp(y)) == 0.0:
            # Objetivo constante: no hay mejora esperada que estimar.
            return 0.0
        y_mean, y_std = float(y.mean()), float(y.std(ddof=1) or 1.0)
        ys = (y - y_mean) / y_std
        kernel = Matern(length_scale=np.ones(x.shape[1]), nu=2.5) + WhiteKernel(
            noise_level=1e-3, noise_level_bounds=(1e-6, 1e-1)
        )
        try:
            import warnings

            from sklearn.exceptions import ConvergenceWarning

            gp = GaussianProcessRegressor(
                kernel=kernel, normalize_y=False, alpha=1e-6,
                n_restarts_optimizer=1, random_state=seed,
            )
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)
                gp.fit(x, ys)
            mu, sigma = gp.predict(candidates, return_std=True)
        except Exception:
            return None
        sigma = np.maximum(np.asarray(sigma, dtype=float), 1e-9)
        # El GP se ajusta sobre y estandarizada: f_best también debe estarlo.
        # Antes se pasaba f_best en crudo y la EI quedaba ~90x inflada.
        best = (
            (float(f_best) - y_mean) / y_std
            if f_best is not None else float(ys.min())
        )
        z = (best - mu) / sigma
        ei = (best - mu) * _norm.cdf(z) + sigma * _norm.pdf(z)
        return float(np.max(ei) * y_std)

    def status(self, *, window: int = 20, tol: float = 0.0) -> dict[str, Any]:
        vals = self.values()
        if not len(vals):
            return {"n": 0, "best": None, "marginal": 0.0, "std": 0.0}
        return {
            "n": self.n,
            "best": self.best(),
            "marginal": round(self.marginal_improvement(window), 8),
            "std": round(self.improvement_std(window), 8),
            "se": round(standard_error(vals[-max(2, window):].tolist()), 8),
            "mde": round(
                float(tol) if tol > 0 else minimum_detectable_effect(
                    float(np.std(vals[-max(2, window):], ddof=1) if len(vals) > 1 else 0.0),
                    max(1, min(window, len(vals))),
                ), 12
            ),
            "windows_without_improvement": self.windows_without_improvement(window, tol),
            "best_curve": self.best_curve(),
        }

    def is_marginal_significant(self, window: int = 20) -> bool:
        vals = self.values()
        if len(vals) < 3:
            return False
        std = float(np.std(vals[-max(2, min(window, len(vals))):], ddof=1))
        return is_significant_improvement(
            self.marginal_improvement(window), std=std,
            n=max(1, min(window, len(vals))),
        )
