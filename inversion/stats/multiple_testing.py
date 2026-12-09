"""Corrección por comparaciones múltiples.

Evita que Edgebet termine seleccionando accidentalmente patrones históricos
que no se repetirán: registra las hipótesis *antes* de evaluarlas (anti
p-hacking) y aplica FDR (Benjamini-Hochberg) u otras correcciones.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

__all__ = [
    "HypothesisResult",
    "MultipleTestingReport",
    "MultipleTestingCorrector",
]

_VALID_METHODS = {"benjamini_hochberg", "bonferroni", "holm"}


@dataclass(frozen=True)
class HypothesisResult:
    """Resultado de una hipótesis tras corrección."""

    hypothesis_id: str
    p_value: float
    adjusted_p_value: float
    rejected: bool  # True si se rechaza la hipótesis nula
    rank: int


@dataclass(frozen=True)
class MultipleTestingReport:
    """Informe de corrección por comparaciones múltiples."""

    n_hypotheses: int
    n_rejected: int
    method: str  # "benjamini_hochberg", "bonferroni", "holm"
    alpha: float
    results: list[HypothesisResult]
    registered_before: bool  # True si las hipótesis se registraron antes de evaluar


class MultipleTestingCorrector:
    """Corrector de comparaciones múltiples con registro previo de hipótesis."""

    def __init__(self, alpha: float = 0.05, method: str = "benjamini_hochberg") -> None:
        if method not in _VALID_METHODS:
            raise ValueError(f"Método no soportado: {method!r}")
        if not (0.0 < float(alpha) <= 1.0):
            raise ValueError("alpha debe estar en (0, 1]")
        self.alpha = float(alpha)
        self.method = method
        self._registered: dict[str, str] = {}  # hypothesis_id -> description
        self._last_p_values: dict[str, float] = {}
        self._last_report: Optional[MultipleTestingReport] = None

    def register_hypothesis(self, hypothesis_id: str, description: str) -> None:
        """Registra una hipótesis ANTES de evaluarla (evita p-hacking)."""
        self._registered[str(hypothesis_id)] = str(description)

    def get_registered(self) -> list[str]:
        """Lista de hipótesis registradas."""
        return list(self._registered.keys())

    def evaluate(self, p_values: dict[str, float]) -> MultipleTestingReport:
        """Aplica la corrección seleccionada y devuelve el informe."""
        pv = {str(k): float(v) for k, v in (p_values or {}).items()}

        # registered_before: todas las hipótesis evaluadas se registraron antes
        if not pv:
            registered_before = len(self._registered) > 0
        else:
            registered_before = all(k in self._registered for k in pv)

        m = len(pv)
        if m == 0:
            report = MultipleTestingReport(
                n_hypotheses=0,
                n_rejected=0,
                method=self.method,
                alpha=self.alpha,
                results=[],
                registered_before=registered_before,
            )
            self._last_p_values = pv
            self._last_report = report
            return report

        # ordenar por p-value (y desempate por id)
        ordered = sorted(pv.items(), key=lambda kv: (kv[1], kv[0]))

        if self.method == "benjamini_hochberg":
            adjusted = self._bh_adjusted(ordered, m)
        elif self.method == "bonferroni":
            adjusted = [min(1.0, p * m) for _, p in ordered]
        else:  # holm
            adjusted = self._holm_adjusted(ordered, m)

        # rechazo: adjusted <= alpha
        rejected_flags = [a <= self.alpha + 1e-15 for a in adjusted]

        # BH: asegurar segmento inicial coherente (largest i con p_i <= i/m alpha)
        if self.method == "benjamini_hochberg":
            k = 0
            for i in range(1, m + 1):
                if ordered[i - 1][1] <= (i / m) * self.alpha:
                    k = i
            for i in range(m):
                if i < k:
                    rejected_flags[i] = True
                else:
                    rejected_flags[i] = False
            # ajustar adjusted para coherencia (ya lo está por monotonicidad)

        results_sorted: list[HypothesisResult] = []
        for idx, ((hid, p), adj) in enumerate(zip(ordered, adjusted), start=1):
            results_sorted.append(
                HypothesisResult(
                    hypothesis_id=hid,
                    p_value=float(p),
                    adjusted_p_value=float(adj),
                    rejected=bool(rejected_flags[idx - 1]),
                    rank=idx,
                )
            )

        n_rejected = sum(1 for r in results_sorted if r.rejected)
        report = MultipleTestingReport(
            n_hypotheses=m,
            n_rejected=n_rejected,
            method=self.method,
            alpha=self.alpha,
            results=results_sorted,
            registered_before=registered_before,
        )
        self._last_p_values = pv
        self._last_report = report
        return report

    @staticmethod
    def _bh_adjusted(ordered: list[tuple[str, float]], m: int) -> list[float]:
        raw = [min(1.0, p * m / i) for i, (_, p) in enumerate(ordered, start=1)]
        # monotonicidad de mayor a menor
        for i in range(m - 2, -1, -1):
            if raw[i] > raw[i + 1]:
                raw[i] = raw[i + 1]
        return raw

    @staticmethod
    def _holm_adjusted(ordered: list[tuple[str, float]], m: int) -> list[float]:
        raw = [min(1.0, p * (m - i + 1)) for i, (_, p) in enumerate(ordered, start=1)]
        # cumulative max para monotonicidad no decreciente
        out = [raw[0]]
        for i in range(1, m):
            out.append(min(1.0, max(out[-1], raw[i])))
        return out

    def is_significant(self, hypothesis_id: str, p_value: float) -> bool:
        """Verifica si una hipótesis registrada es significativa tras corrección."""
        hid = str(hypothesis_id)
        if hid not in self._registered:
            return False
        p = float(p_value)

        # si hay un informe cacheado con el mismo p-value, reutilizar su veredicto
        if self._last_report is not None:
            for r in self._last_report.results:
                if r.hypothesis_id == hid and abs(r.p_value - p) <= 1e-12:
                    return bool(r.rejected)

        # corrección conservadora con el tamaño de la familia registrada
        n = max(1, len(self._registered))
        if self.method == "benjamini_hochberg":
            adjusted = min(1.0, p * n)
        elif self.method == "bonferroni":
            adjusted = min(1.0, p * n)
        else:  # holm
            adjusted = min(1.0, p * n)
        return adjusted <= self.alpha + 1e-15
