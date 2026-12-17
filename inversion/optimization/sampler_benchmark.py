"""Benchmark de samplers de Optuna en funciones sintéticas (OPT-001).

No afirma que un sampler sea superior: mide en un espacio concreto y deja el
resultado en JSON. Los objetivos son baratos; no se entrena ningún modelo.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Callable, Mapping

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/sampler_benchmark.json"


# ── objetivos sintéticos (minimizar) ──────────────────────────────────────
def sphere(p: Mapping[str, float]) -> float:
    return float(sum(v ** 2 for v in p.values()))


def rosenbrock(p: Mapping[str, float]) -> float:
    x, y = p["x"], p["y"]
    return float((1 - x) ** 2 + 100 * (y - x ** 2) ** 2)


def noisy_quadratic(p: Mapping[str, float], seed: int = 0) -> float:
    base = float(sum((v - 0.3) ** 2 for v in p.values()))
    rng = np.random.default_rng(seed)
    return base + float(rng.normal(0, 0.01))


SPACES: dict[str, dict[str, dict[str, Any]]] = {
    "sphere_3d": {
        "x": {"type": "float", "low": -5.0, "high": 5.0},
        "y": {"type": "float", "low": -5.0, "high": 5.0},
        "z": {"type": "float", "low": -5.0, "high": 5.0},
    },
    "rosenbrock_2d": {
        "x": {"type": "float", "low": -2.0, "high": 2.0},
        "y": {"type": "float", "low": -1.0, "high": 3.0},
    },
    "noisy_quadratic_2d": {
        "x": {"type": "float", "low": -2.0, "high": 3.0},
        "y": {"type": "float", "low": -2.0, "high": 3.0},
    },
}


def _make_sampler(name: str, seed: int, n_trials: int) -> Any:
    import optuna

    if name == "random":
        return optuna.samplers.RandomSampler(seed=seed)
    if name == "tpe":
        return optuna.samplers.TPESampler(seed=seed, multivariate=True, group=True)
    if name == "gp":
        try:
            import torch  # noqa: F401 — GPSampler lo necesita
            return optuna.samplers.GPSampler(seed=seed)
        except Exception:
            # Sin torch no se puede usar GP; se registra el fallback, no se
            # presenta como si fuera GP.
            return optuna.samplers.TPESampler(seed=seed, multivariate=True)
    if name == "cmaes":
        try:
            import cmaes  # noqa: F401
            return optuna.samplers.CmaEsSampler(seed=seed)
        except Exception:
            return optuna.samplers.TPESampler(seed=seed, multivariate=True)
    raise ValueError(f"sampler desconocido: {name}")


def run_one(
    *,
    objective: Callable[[Mapping[str, float]], float],
    space: Mapping[str, Mapping[str, Any]],
    sampler_name: str,
    n_trials: int,
    seed: int,
) -> dict[str, Any]:
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(
        direction="minimize",
        sampler=_make_sampler(sampler_name, seed, n_trials),
    )

    def _objective(trial: Any) -> float:
        params = {}
        for key, spec in space.items():
            if spec["type"] == "int":
                params[key] = trial.suggest_int(key, spec["low"], spec["high"])
            else:
                params[key] = trial.suggest_float(
                    key, spec["low"], spec["high"], log=spec.get("log", False)
                )
        return float(objective(params))

    t0 = time.time()
    error = None
    try:
        study.optimize(_objective, n_trials=n_trials, show_progress_bar=False)
    except Exception as exc:  # p. ej. GP sin torch
        error = f"{type(exc).__name__}: {exc}"
    elapsed = time.time() - t0
    completed = [t for t in study.trials if t.state.name == "COMPLETE"]
    return {
        "sampler": sampler_name,
        "effective": type(study.sampler).__name__,
        "seed": seed,
        "n_trials": n_trials,
        "best": round(float(min(t.value for t in completed if t.value is not None)), 8) if completed else None,
        "time_s": round(elapsed, 3),
        "error": error,
    }


def benchmark(
    *,
    samplers: tuple[str, ...] = ("tpe", "gp", "random", "cmaes"),
    budgets: tuple[int, ...] = (25, 50),
    seeds: tuple[int, ...] = (0, 1),
) -> dict[str, Any]:
    objectives = {
        "sphere_3d": sphere,
        "rosenbrock_2d": rosenbrock,
        "noisy_quadratic_2d": noisy_quadratic,
    }
    out: dict[str, Any] = {
        "objectives": {},
        "note": "Funciones sintéticas; no modelos. Si un sampler no está instalado, effective lo indica.",
        "availability": {
            "gp": "requiere torch; si falta, cae a TPE y se etiqueta",
            "cmaes": "requiere paquete cmaes; si falta, cae a TPE y se etiqueta",
        },
    }
    for name, fn in objectives.items():
        rows = []
        for sampler in samplers:
            for budget in budgets:
                for seed in seeds:
                    rows.append(run_one(
                        objective=fn, space=SPACES[name], sampler_name=sampler,
                        n_trials=budget, seed=seed,
                    ))
        # Agregado por sampler × budget. Si un sampler no está disponible y
        # cae a TPE, la clave lo refleja (`gp[TPESampler]`) para no venderlo
        # como si fuera GP.
        agg: dict[str, dict[str, Any]] = {}
        for r in rows:
            if r.get("best") is None:
                continue
            eff = r.get("effective")
            label = r["sampler"] if (eff is None or r["sampler"] == "tpe") else f"{r['sampler']}[{eff}]"
            key = f"{label}@{r['n_trials']}"
            agg.setdefault(key, {"best": [], "time": []})
            agg[key]["best"].append(r["best"])
            agg[key]["time"].append(r["time_s"])
        for key, vals in agg.items():
            vals["best_mean"] = round(float(np.mean(vals["best"])), 8)
            vals["best_std"] = round(float(np.std(vals["best"])), 8)
            vals["time_mean_s"] = round(float(np.mean(vals["time"])), 3)
        out["objectives"][name] = {"rows": rows, "aggregate": agg}
    return out


def main() -> None:
    report = benchmark()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"escrito {OUT.relative_to(ROOT)}")
    for name, data in report["objectives"].items():
        print(name)
        for key, vals in sorted(data["aggregate"].items()):
            print(f"  {key:18s} best={vals['best_mean']:.5f} ± {vals['best_std']:.5f} "
                  f"t={vals['time_mean_s']:.2f}s")


if __name__ == "__main__":
    main()
