"""Controlador adaptativo del presupuesto de Optuna (OPT-001).

Se usa como callback de ``study.optimize``. No cambia el sampler ni la función
objetivo: decide si el estudio debe parar antes del presupuesto máximo. La
ampliación es implícita (sigue hasta ``max_trials``) y solo se registra cuando
la evidencia aún la justifica.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping

import numpy as np

from inversion.optimization.budget_estimator import BudgetPlan
from inversion.optimization.convergence_monitor import (
    ConvergenceMonitor,
    TrialRecord,
    encode_params,
)
from inversion.optimization.stability_analyzer import analyze_stability
from inversion.optimization.uncertainty_estimator import (
    is_significant_improvement,
    minimum_detectable_effect,
)


@dataclass
class ControllerDecision:
    n_trials: int
    phase: str
    best: float | None
    marginal: float
    mde: float
    ei: float | None
    stability: float | None
    windows_without_improvement: int
    action: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_trials": self.n_trials,
            "phase": self.phase,
            "best": self.best,
            "marginal": round(self.marginal, 12),
            "mde": round(self.mde, 12),
            "ei": None if self.ei is None else round(self.ei, 12),
            "stability": self.stability,
            "windows_without_improvement": self.windows_without_improvement,
            "action": self.action,
            "reason": self.reason,
        }


def _sample_candidates(
    space: Mapping[str, Mapping[str, Any]], n: int, seed: int,
) -> np.ndarray:
    """Pool aleatorio de candidatos codificados, para el EI diagnóstico."""
    rng = np.random.default_rng(seed)
    rows: list[list[float]] = []
    keys = [k for k in space if not str(k).startswith("_")]
    for _ in range(n):
        row: list[float] = []
        for key in keys:
            spec = space[key]
            kind = str(spec.get("type", "float"))
            if kind == "int":
                int_lo, int_hi = int(spec["low"]), int(spec["high"])
                row.append((rng.integers(int_lo, int_hi + 1) - int_lo) / max(int_hi - int_lo, 1))
            elif kind == "float":
                lo, hi = float(spec["low"]), float(spec["high"])
                if spec.get("log") and lo > 0:
                    v = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
                    row.append((np.log(v) - np.log(lo)) / (np.log(hi) - np.log(lo)))
                else:
                    row.append(float(rng.uniform(lo, hi) - lo) / max(hi - lo, 1e-9))
            else:
                choices = list(spec.get("choices") or [])
                pick = int(rng.integers(0, len(choices))) if choices else 0
                row.extend(1.0 if i == pick else 0.0 for i in range(len(choices)))
        rows.append(row)
    return np.asarray(rows, dtype=float)


class AdaptiveController:
    """Callback de Optuna que decide parar/continuar con evidencia.

    ``max_trials`` nunca supera el presupuesto que pasó el usuario a
    ``study.optimize``; el controlador solo puede **parar antes**.
    """

    def __init__(
        self,
        space: Mapping[str, Mapping[str, Any]],
        plan: BudgetPlan,
        *,
        window: int = 20,
        patience: int = 5,
        min_trials: int | None = None,
        min_trials_for_stop: int | None = None,
        max_trials: int | None = None,
        ei_threshold: float | None = None,
        stability_min: float = 0.5,
        noise_std: float | None = None,
        time_budget_s: float | None = None,
        seed: int = 42,
        n_candidates: int = 256,
        ei_every: int = 10,
    ) -> None:
        self.space = dict(space)
        self.plan = plan
        self.window = int(window)
        self.patience = int(patience)
        self.min_trials = int(min_trials if min_trials is not None else plan.initial_trials)
        # No se para por EI/estancamiento antes de explorar lo suficiente: en
        # objetivos con mesetas, un GP plano puede devolver EI=0 y llevarnos a
        # parar sin haber encontrado la región buena.
        self.min_trials_for_stop = int(
            min_trials_for_stop if min_trials_for_stop is not None
            else max(self.plan.phase_c, 150)
        )
        self.max_trials = int(max_trials if max_trials is not None else plan.max_trials)
        self.ei_threshold = ei_threshold
        self.stability_min = float(stability_min)
        # Ruido del objetivo (std de repeticiones/folds). Si no se conoce, se
        # usa un suelo relativo a la escala (1e-6), no la std cruda de todos
        # los trials: esa std mezcla señal con exploración y disparaba paradas
        # prematuras (un objetivo que aún mejoraba se veía como "sin mejora").
        self.noise_std = None if noise_std is None else float(noise_std)
        self.last_mde = 0.0
        self.time_budget_s = time_budget_s
        self.seed = int(seed)
        self.n_candidates = int(n_candidates)
        self.ei_every = max(1, int(ei_every))
        self._last_ei: float | None = None
        self._last_ei_n = -10**9

        self.monitor = ConvergenceMonitor(self.space)
        self.decisions: list[ControllerDecision] = []
        self.stop_reason: str | None = None
        self._t0: float | None = None
        self._stopped = False

    # -- Optuna callback ----------------------------------------------------
    def __call__(self, study: Any, trial: Any) -> None:
        import time

        if self._t0 is None:
            self._t0 = time.time()
        try:
            state = trial.state.name
        except Exception:
            state = ""
        if state != "COMPLETE":
            return
        duration = None
        try:
            if trial.datetime_complete and trial.datetime_start:
                duration = (trial.datetime_complete - trial.datetime_start).total_seconds()
        except Exception:
            duration = None
        # Ruido del objetivo si el trial lo declara (p. ej. std entre folds en
        # tune.py); si no, se mantiene el suelo 1e-6*escala.
        try:
            _trial_noise = trial.user_attrs.get("brier_fold_std")
        except Exception:
            _trial_noise = None
        if _trial_noise is not None and np.isfinite(_trial_noise) and _trial_noise > 0:
            self.noise_std = float(_trial_noise)
        self.monitor.add(TrialRecord(
            number=int(getattr(trial, "number", self.monitor.n)),
            value=float(trial.value),
            params=dict(trial.params),
            duration_s=duration,
        ))
        n = self.monitor.n
        if n < self.min_trials or self._stopped:
            return

        elapsed = time.time() - (self._t0 or time.time())
        vals = self.monitor.values()
        _scale = max(abs(self.monitor.best() or 0.0), 1e-6)
        _noise = max(self.noise_std or 0.0, 1e-6 * _scale)
        mde = float(1.96 * _noise / np.sqrt(max(1, min(self.window, len(vals)))))
        self.last_mde = mde
        marginal = self.monitor.marginal_improvement(self.window)
        no_improve = self.monitor.windows_without_improvement(self.window, tol=mde)
        if n - self._last_ei_n >= self.ei_every:
            candidates = _sample_candidates(self.space, self.n_candidates, self.seed + n)
            self._last_ei = self.monitor.expected_improvement_diagnostic(
                candidates,
                f_best=self.monitor.best_curve()[-1] if self.monitor.best_curve() else None,
            )
            self._last_ei_n = n
        ei = self._last_ei
        # Umbral económico relativo a la escala del objetivo (no un épsilon
        # arbitrario): 1e-4 de la escala observada. Se puede sobrescribir.
        ei_thr = (
            float(self.ei_threshold) if self.ei_threshold is not None
            else max(1e-9, 1e-4 * _scale)
        )
        stability = analyze_stability(self.monitor.records, self.space)
        stab = stability.get("stability_score")

        action, reason = "continue", "evidencia insuficiente para parar"
        if self.time_budget_s is not None and elapsed >= self.time_budget_s:
            action, reason = "stop", f"presupuesto de tiempo agotado ({elapsed:.0f}s)"
        elif n >= self.max_trials:
            action, reason = "stop", f"max_trials alcanzado ({self.max_trials})"
        elif n < self.min_trials_for_stop:
            action, reason = "continue", (
                f"exploración mínima ({n}/{self.min_trials_for_stop})"
            )
        elif self.monitor.unique_fraction() < 0.2 and n < self.plan.phase_c:
            # Objetivo con muchos empates (meseta/discreto): el GP no es
            # fiable y EI=0 no significa convergencia. Explorar hasta fase C.
            action, reason = "continue", (
                f"objetivo con pocos valores distintos "
                f"({self.monitor.unique_fraction():.2f}); explorar hasta fase C"
            )
        elif no_improve >= self.patience and marginal <= mde:
            # La decisión se basa en la mejora marginal frente al ruido del
            # objetivo (MDE), no en la EI de un GP que puede estar plano. La
            # EI queda como diagnóstico en el informe.
            action = "stop"
            reason = (
                f"{no_improve} ventanas sin mejora, marginal={marginal:.3e}"
                f"<=MDE={mde:.3e}, EI={ei if ei is None else f'{ei:.3e}'}, "
                f"estabilidad={stab}"
            )
        elif marginal > mde:
            action = "expand"
            reason = (
                f"mejora marginal={marginal:.3e}>MDE={mde:.3e}"
                if marginal > mde else
                f"EI={ei:.3e}>{ei_thr:.3e}"
            )

        self.decisions.append(ControllerDecision(
            n_trials=n,
            phase=self.plan.phase_for(n),
            best=self.monitor.best(),
            marginal=marginal,
            mde=mde,
            ei=ei,
            stability=stab,
            windows_without_improvement=no_improve,
            action=action,
            reason=reason,
        ))
        if action == "stop":
            self._stopped = True
            self.stop_reason = reason
            try:
                study.stop()
            except Exception:
                pass

    # -- resumen -------------------------------------------------------------
    def report(self) -> dict[str, Any]:
        decisions = [d.to_dict() for d in self.decisions]
        return {
            "initial_trials": self.plan.initial_trials,
            "max_trials": self.max_trials,
            "n_completed": self.monitor.n,
            "stop_reason": self.stop_reason,
            "phase": self.plan.phase_for(self.monitor.n),
            "decisions": decisions,
            "monitor": self.monitor.status(window=self.window, tol=self.last_mde),
        }
