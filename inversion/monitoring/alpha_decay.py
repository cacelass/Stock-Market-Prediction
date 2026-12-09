"""Alpha decay: cuánto tarda en desaparecer una ventaja tras detectarla.

`alpha(t) = EV_modelo(t) − EV_mercado(t)`. Si el mercado incorpora la
información, alpha decrece con el tiempo. El módulo ajusta una exponencial
`alpha(t) = alpha0 · exp(−λ·t)` y calcula la vida media.

Sin snapshots sincronizados (24h/12h/6h/1h) no se puede estimar λ; el módulo
está preparado para recibirlos, pero no inventa tiempos.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import log

import numpy as np

__all__ = ["AlphaPoint", "AlphaDecayFit", "fit_exponential_decay", "alpha_at", "half_life"]


@dataclass(frozen=True)
class AlphaPoint:
    t_hours: float
    ev_model: float
    ev_market: float = 0.0
    n: int = 0

    @property
    def alpha(self) -> float:
        return self.ev_model - self.ev_market


@dataclass(frozen=True)
class AlphaDecayFit:
    alpha0: float
    lam: float
    half_life_hours: float | None
    r2: float
    n_points: int

    def at(self, t_hours: float) -> float:
        return alpha_at(self, t_hours)


def fit_exponential_decay(points: list[AlphaPoint]) -> AlphaDecayFit | None:
    """Ajusta alpha0·exp(−λt) por mínimos cuadrados en log(alpha).

    Requiere al menos 3 puntos con alpha > 0. Si alpha no es positivo, la
    exponencial no aplica: devuelve None en lugar de inventar un ajuste.
    """
    pts = sorted((p for p in points if p.alpha > 0), key=lambda p: p.t_hours)
    if len(pts) < 3:
        return None
    t = np.array([p.t_hours for p in pts], dtype=float)
    y = np.log(np.array([p.alpha for p in pts], dtype=float))
    lam, intercept = np.polyfit(t, y, 1)
    pred = intercept + lam * t
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    lam = -float(lam)
    if lam <= 0:
        return None
    return AlphaDecayFit(
        alpha0=float(np.exp(intercept)),
        lam=lam,
        half_life_hours=log(2) / lam,
        r2=float(r2),
        n_points=len(pts),
    )


def alpha_at(fit: AlphaDecayFit, t_hours: float) -> float:
    return float(fit.alpha0 * np.exp(-fit.lam * float(t_hours)))


def half_life(points: list[AlphaPoint]) -> float | None:
    fit = fit_exponential_decay(points)
    return fit.half_life_hours if fit else None
