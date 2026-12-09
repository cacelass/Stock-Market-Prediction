"""Informe reproducible de una optimización (OPT-001)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import numpy as np

from inversion.optimization.adaptive_controller import AdaptiveController
from inversion.optimization.budget_estimator import BudgetPlan
from inversion.optimization.stability_analyzer import analyze_stability


def _diagnostic(
    *,
    n: int,
    plan: BudgetPlan,
    marginal: float,
    mde: float,
    stability: float | None,
    stop_reason: str | None,
    improvement_per_hour: float | None,
) -> tuple[str, str]:
    if n < 20:
        return "INSUFFICIENT_EVIDENCE", "menos de 20 trials completos"
    if n < plan.phase_a:
        return "UNDEREXPLORED", f"{n} < fase A ({plan.phase_a})"
    if stability is not None and stability < 0.25 and n >= plan.phase_b:
        return "OVERFITTING_RISK", (
            f"región top-k inestable (score={stability:.2f}) con {n} trials"
        )
    _evidence_stop = bool(
        stop_reason and "max_trials" not in stop_reason and "tiempo" not in stop_reason
    )
    if (
        _evidence_stop
        and stability is not None and stability >= 0.5
        and marginal <= mde
    ):
        return "STATISTICALLY_STABLE", (
            f"parada con mejora marginal ({marginal:.2e}) ≤ MDE ({mde:.2e}) "
            f"y estabilidad {stability:.2f}"
        )
    if (
        n >= plan.phase_b
        and improvement_per_hour is not None
        and improvement_per_hour <= 0
    ):
        return "COMPUTATIONALLY_INEFFICIENT", (
            "sin mejora por hora desde la fase A"
        )
    if marginal > mde:
        return "CONVERGING", f"mejora marginal {marginal:.2e} > MDE {mde:.2e}"
    return "INSUFFICIENT_EVIDENCE", "sin evidencia suficiente para clasificar"


def build_report(
    study: Any,
    controller: AdaptiveController,
    plan: BudgetPlan,
    space: Mapping[str, Mapping[str, Any]],
    *,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construye el informe JSON de la optimización."""
    trials = [t for t in getattr(study, "trials", []) if t.state.name == "COMPLETE"]
    values = np.asarray([float(t.value) for t in trials], dtype=float)
    durations = []
    for t in trials:
        try:
            if t.datetime_complete and t.datetime_start:
                durations.append((t.datetime_complete - t.datetime_start).total_seconds())
        except Exception:
            continue
    total_time = float(sum(durations)) if durations else None
    mean_time = float(np.mean(durations)) if durations else None

    best = float(values.min()) if len(values) else None
    first_best = float(np.minimum.accumulate(values)[0]) if len(values) else None
    final_best = float(np.minimum.accumulate(values)[-1]) if len(values) else None
    improvement = (first_best - final_best) if first_best is not None and final_best is not None else 0.0
    improvement_per_hour = (
        improvement / (total_time / 3600.0) if total_time and total_time > 0 else None
    )
    improvement_per_100 = (
        improvement / (len(values) / 100.0) if len(values) else None
    )

    stability = analyze_stability(controller.monitor.records, space)
    status = controller.monitor.status(
        window=controller.window, tol=controller.last_mde
    )
    marginal = float(status.get("marginal", 0.0))
    mde = float(status.get("mde", 0.0))
    diagnostic, diagnostic_reason = _diagnostic(
        n=len(values),
        plan=plan,
        marginal=marginal,
        mde=mde,
        stability=stability.get("stability_score"),
        stop_reason=controller.stop_reason,
        improvement_per_hour=improvement_per_hour,
    )

    return {
        "summary": {
            "sampler": type(getattr(study, "sampler", None)).__name__,
            "n_trials": len(values),
            "initial_budget": plan.initial_trials,
            "final_budget": controller.max_trials,
            "total_time_s": None if total_time is None else round(total_time, 2),
            "mean_trial_s": None if mean_time is None else round(mean_time, 2),
            "best_value": None if best is None else round(best, 8),
            "stop_reason": controller.stop_reason,
            "phase": plan.phase_for(len(values)),
            "metadata": metadata or {},
        },
        "convergence": {
            "best_curve": status.get("best_curve", []),
            "marginal_improvement": round(marginal, 12),
            "mde": round(mde, 12),
            "windows_without_improvement": status.get("windows_without_improvement", 0),
            "decisions": [d.to_dict() for d in controller.decisions],
        },
        "robustness": {
            "stability": stability,
            "n_complete": len(values),
        },
        "efficiency": {
            "improvement": round(improvement, 8),
            "improvement_per_hour": (
                None if improvement_per_hour is None else round(improvement_per_hour, 8)
            ),
            "improvement_per_100_trials": (
                None if improvement_per_100 is None else round(improvement_per_100, 8)
            ),
            "mean_trial_s": None if mean_time is None else round(mean_time, 2),
        },
        "diagnostic": {"status": diagnostic, "reason": diagnostic_reason},
    }


def to_markdown(report: dict[str, Any]) -> str:
    s = report.get("summary", {})
    c = report.get("convergence", {})
    r = report.get("robustness", {})
    e = report.get("efficiency", {})
    d = report.get("diagnostic", {})
    lines = [
        "# Informe de optimización adaptativa",
        "",
        f"- Sampler: {s.get('sampler')}",
        f"- Trials: {s.get('n_trials')} (inicial {s.get('initial_budget')}, "
        f"máx {s.get('final_budget')})",
        f"- Mejor valor: {s.get('best_value')}",
        f"- Tiempo total: {s.get('total_time_s')} s | medio/trial: {s.get('mean_trial_s')} s",
        f"- Parada: {s.get('stop_reason') or 'presupuesto agotado'}",
        f"- Diagnóstico: **{d.get('status')}** — {d.get('reason')}",
        "",
        "## Convergencia",
        f"- Mejora marginal: {c.get('marginal_improvement')} (MDE {c.get('mde')})",
        f"- Ventanas sin mejora: {c.get('windows_without_improvement')}",
        f"- Decisiones registradas: {len(c.get('decisions', []))}",
        "",
        "## Curva (últimos 20)",
        ", ".join(f"{v:.6g}" for v in c.get("best_curve", [])[-20:]) or "(sin datos)",
        "",
        "## Decisiones",
    ]
    for dec in c.get("decisions", [])[-5:]:
        lines.append(
            f"- n={dec.get('n_trials')} fase {dec.get('phase')}: {dec.get('action')} "
            f"({dec.get('reason')})"
        )
    lines += [
        "",
        "## Robustez",
        f"- Estabilidad top-k: {r.get('stability', {}).get('stability_score')}",
        f"- Distancia media top-k: {r.get('stability', {}).get('mean_top_distance')}",
        "",
        "## Eficiencia",
        f"- Mejora: {e.get('improvement')}",
        f"- Mejora/hora: {e.get('improvement_per_hour')}",
        f"- Mejora/100 trials: {e.get('improvement_per_100_trials')}",
    ]
    return "\n".join(lines) + "\n"


def save_report(
    report: dict[str, Any],
    *,
    json_path: str | Path,
    md_path: str | Path | None = None,
) -> None:
    jp = Path(json_path)
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str),
                  encoding="utf-8")
    if md_path is not None:
        mp = Path(md_path)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(to_markdown(report), encoding="utf-8")
