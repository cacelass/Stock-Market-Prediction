"""Estimación del presupuesto de trials (OPT-001).

No pretende ser un óptimo matemático: es un punto de partida basado en
dimensionalidad, tamaño de muestra, ruido y coste, que el controlador adaptativo
puede ampliar o recortar con evidencia. Las fases A-D son las de la
especificación; los números son cotas de trabajo, no constantes óptimas.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Mapping

import numpy as np

#: Techo operativo de trials en el PC de desarrollo (decisión del usuario,
#: 2026-11-19). No es un default: `tune.py` sigue con su `n_trials` (500) y
#: solo el controlador adaptativo puede llegar hasta este techo si el usuario
#: pide un presupuesto mayor.
PC_MAX_TRIALS = 2000


@dataclass(frozen=True)
class BudgetPlan:
    """Plan de presupuesto con fases acumuladas."""

    phase_a: int
    phase_b: int
    phase_c: int
    phase_d: int
    max_trials: int
    initial_trials: int
    rationale: dict[str, Any]

    def with_max_trials(self, max_trials: int) -> "BudgetPlan":
        """Recorta el plan sin superar el presupuesto del usuario."""
        cap = max(int(max_trials), self.initial_trials)
        return replace(
            self,
            max_trials=cap,
            phase_d=min(self.phase_d, cap),
            phase_c=min(self.phase_c, cap),
            phase_b=min(self.phase_b, cap),
        )

    def phase_for(self, n_trials: int) -> str:
        if n_trials <= self.phase_a:
            return "A"
        if n_trials <= self.phase_b:
            return "B"
        if n_trials <= self.phase_c:
            return "C"
        return "D"

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase_a": self.phase_a,
            "phase_b": self.phase_b,
            "phase_c": self.phase_c,
            "phase_d": self.phase_d,
            "max_trials": self.max_trials,
            "initial_trials": self.initial_trials,
            "rationale": self.rationale,
        }


def _dimension(space: Mapping[str, Mapping[str, Any]]) -> int:
    return sum(1 for k in space if not str(k).startswith("_"))


def estimate_budget(
    space: Mapping[str, Mapping[str, Any]],
    *,
    n_obs: int = 0,
    noise_cv: float | None = None,
    cost_per_trial_s: float | None = None,
    time_budget_s: float | None = None,
    max_trials: int = 500,
    pc_max_trials: int = PC_MAX_TRIALS,
) -> BudgetPlan:
    """Estima fases y presupuesto máximo a partir del problema.

    - ``space``: dict de hiperparámetros (tipo Optuna o ``{type, low, high}``).
    - ``n_obs``: tamaño del dataset de entrenamiento (más datos → menos ruido).
    - ``noise_cv``: coeficiente de variación del objetivo entre evaluaciones;
      si se desconoce, ``None`` (sin penalización).
    - ``cost_per_trial_s``: coste medio por trial; si hay ``time_budget_s``,
      el presupuesto se recorta para no excederlo.
    """
    d = max(1, _dimension(space))
    base = 30 + 4 * int(np.ceil(np.sqrt(d)))          # 30–60
    noise_factor = 1.0 if noise_cv is None else 1.0 + float(np.clip(noise_cv, 0.0, 1.0))
    data_factor = 1.0
    if n_obs:
        # Con pocos datos el ruido manda: se explora más. Con >3k, se recorta.
        data_factor = float(np.clip(1.25 - 0.25 * min(n_obs, 3000) / 3000.0, 0.9, 1.25))

    phase_a = int(np.clip(round(base * data_factor), 30, 60))
    phase_b = phase_a + int(np.clip(round((20 + 3 * d) * noise_factor), 40, 100))
    phase_c = phase_b + int(np.clip(round((30 + 4 * d) * noise_factor), 60, 140))
    phase_d = phase_c + int(np.clip(round((50 + 8 * d) * noise_factor), 100, 320))

    # Coste: si un trial es caro y hay un presupuesto de tiempo, no planificar
    # más de los que caben; el controlador seguirá decidiendo con evidencia.
    if cost_per_trial_s and cost_per_trial_s > 0 and time_budget_s:
        affordable = int(max(phase_a, time_budget_s // cost_per_trial_s))
        phase_d = min(phase_d, affordable)
        phase_c = min(phase_c, phase_d)
        phase_b = min(phase_b, phase_c)

    pc_cap = max(int(pc_max_trials), phase_a)
    phase_d = min(phase_d, pc_cap)
    phase_c = min(phase_c, phase_d)
    phase_b = min(phase_b, phase_c)
    plan = BudgetPlan(
        phase_a=phase_a,
        phase_b=phase_b,
        phase_c=phase_c,
        phase_d=phase_d,
        max_trials=min(int(max_trials), phase_d),
        initial_trials=phase_a,
        rationale={
            "dimension": d,
            "n_obs": int(n_obs),
            "noise_cv": None if noise_cv is None else round(float(noise_cv), 4),
            "cost_per_trial_s": cost_per_trial_s,
            "time_budget_s": time_budget_s,
            "pc_max_trials": int(pc_cap),
            "note": "Fases A-D orientativas; el controlador decide con evidencia.",
        },
    )
    return plan
