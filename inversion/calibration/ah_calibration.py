"""
edgebet/calibration/ah_calibration.py — MODEL-049

Capa de calibración de la probabilidad de Asian Handicap (p_ah) del pipeline
real, con GARANTÍA ANTI-INFLACIÓN.

Motivación (diagnóstico de MODEL-049, edgebet/backtest/eval_ah_calibration.py)
============================================================================
El diagnóstico OOF honesto de las 8 ligas (n=2615 señales AH) muestra que el
EV teórico del pipeline real está sistemáticamente sobreestimado:

  GLOBAL:  EV teórico +23.46%  vs  EV real -1.39%   (gap +24.85pp; CI95 del
           EV real [-4.8%, +2.0%], que NO cruza el EV teórico).
  Por zona de EV teórico: [0.15-0.20) gap +19.0pp, [0.20-0.30) +25.8pp,
           [0.30-0.50) +35.1pp, [0.50-1.00) +64.5pp.
  Por línea: el gap es positivo en las 8 agrupaciones (0, 0.25-0.75, 1, 1.5+,
  lado H/A); el peor es 1.5+ (hasta +54pp).

La causa es que p_modelo AH sobreestima la frecuencia real del desenlace. La
presente capa calibra p_ah (NO el EV) con una regresión logística de la
probabilidad de éxito AH sobre logit(p_modelo), ajustada SOLO con datos OOF.

ANTI-LEAKAGE
============
La adaptación se ajusta exclusivamente con probabilidades OOF (out-of-fold,
cross-fitted) del pipeline de producción, nunca con datos posteriores a la OOF
de cada fila. No usa result/odds de cierre como features.

GARANTÍA ANTI-INFLACIÓN
=======================
Por construcción, `calibrate_ah_probability` devuelve `min(p_calibrado, p_modelo)`:
nunca infla la probabilidad respecto al p_modelo del pipeline. Como el
diagnóstico mostró sobreestimación en todas las zonas de EV (pooled) y líneas,
esta regla es honesta y conservadora. Hay un test dedicado que verifica
p_calibrado <= p_modelo (+tol) en todo el rango crítico.

FALLBACK SEGURO
===============
Si una liga no tiene suficientes señales AH (n < MIN_N_FIT = 300, pooled) o no
hay modelo ajustado, la función devuelve p_modelo sin cambios (regresión
garantizada).

EXTENSIÓN FL-GLM (LIT-005, guard, NO activa nada)
==================================================
El devig AH (edgebet.betting.asian_handicap.devig_ah_odds / analyze_ah_ev)
acepta method="fl" (favorite-longshot bias, FLGLMConverter) desde LIT-005, pero
SOLO debe recibir un converter ajustado con n_segmento >= MIN_N_FL_SEGMENT en
el segmento de cuota objetivo; por debajo de ese umbral la convención es
devolver Shin (pivote honesto). Diagnóstico LIT-005: el segmento AH >2.5 tiene
n=66 pooled (máx 10/liga) y 0 observaciones en cierre; ninguna celda
liga×segmento >2.25 alcanza n=30. Hoy el default es shin inalterado.

CLAVE / EV FEDERADO
===================
El EV AH solo se recalcula con la capa si está habilitada explícitamente
(`ah_calibration_enabled=true` en `_betting_params` de reports/edge_config.json,
por defecto OFF). El cálculo de p 1X2 y de otras markets no cambia.
"""
from __future__ import annotations

import json
import logging
import pickle
from pathlib import Path
from typing import Optional, Any
import numpy as np
from numpy.typing import ArrayLike

from inversion.utils.paths import REPORTS_DIR, MODELS_DIR

logger = logging.getLogger(__name__)

# Mínimo de señales (pooled) para ajustar un calibrador por liga; por debajo,
# fallback seguro (devuelve p_modelo sin cambio).
MIN_N_FIT: int = 300
# LIT-005: umbral mínimo de observaciones en un segmento de cuota AH para
# poder ajustar un FL-GLM (favorite-longshot, edgebet.betting.odds_conversion.
# FLGLMConverter) y usarlo como devig *fl* en analyze_ah_ev/devig_ah_odds.
# Convención "sin n suficiente -> shin": por debajo de este umbral el devig AH
# vuelve a Shin (pivote honesto). Diagnóstico LIT-005 (8 parquets pooled,
# n=21.802 AH válidos): el segmento >2.5 — único donde el sesgo FL es relevante
# — tiene n=66 pooled (máx 10/liga) y 0 observaciones en cierre (AvgCAHA);
# ninguna celda liga×segmento por encima de 2.25 alcanza n=30. Hoy el default
# es shin y NO se activa FL; el guard solo documenta la condición de activación
# para cuando existan datos suficientes.
MIN_N_FL_SEGMENT: int = 300
# Umbral de regularización (equivalente a C alto -> ajuste casi libre del slope).
REG_C: float = 1e3
# Tolerancia para el test anti-inflación (numérica).
ANTI_INFLATION_TOL: float = 1e-6

# Ligas del pipeline real con diagnóstico AH (para cargar modelos por defecto).
AH_LEAGUES: list[str] = [
    "laliga", "laliga2", "bundesliga", "bundesliga2",
    "premier", "seriea", "ligue1", "championship",
]

# Fracción de éxito AH, EV-consistente con compute_ah_probabilities
# (win + 0.5*push, promediado en quarter lines):
#   win -> 1.0, void -> 0.5, half_win -> 0.75, half_loss -> 0.25, loss -> 0.0
SUCCESS_FRACTION: dict[str, float] = {
    "win": 1.0,
    "void": 0.5,
    "half_win": 0.75,
    "half_loss": 0.25,
    "loss": 0.0,
}


def success_fraction(result: str) -> float:
    """Fracción de éxito AH EV-consistente de un resultado resuelto."""
    return SUCCESS_FRACTION.get(result, 0.5)


class AhCalibrationModel:
    """Regresión logística (Platt) de la fracción de éxito AH sobre logit(p).

    Ajusta `sigmoide(a + b*logit(p))` minimizando el error cuadrático sobre la
    fracción de éxito. Paramétrico (2 parámetros), robusto a muestras pequeñas y
    determinista. La GARANTÍA ANTI-INFLACIÓN se aplica en predict() clipeando a
    p_modelo (p_cal = min(p_cal, p_model)).
    """

    def __init__(self, sector: str, reg_c: float = REG_C) -> None:
        self.sector = sector
        self.reg_c = reg_c
        self.a_: Optional[float] = None
        self.b_: Optional[float] = None
        self.n_fit_: int = 0
        self.brier_raw_: Optional[float] = None
        self.brier_cal_: Optional[float] = None

    @property
    def is_fitted(self) -> bool:
        return self.a_ is not None and self.b_ is not None

    # ── fit ─────────────────────────────────────────────────────────────
    def fit(self, p_model: np.ndarray, y: np.ndarray) -> "AhCalibrationModel":
        """Ajusta la logística sobre OOF. `y` es la fracción de éxito EO [0,1]."""
        p_model = np.asarray(p_model, dtype=float)
        y = np.asarray(y, dtype=float)
        n = len(p_model)
        p = np.clip(p_model, 1e-6, 1 - 1e-6)
        logit = np.log(p / (1 - p))
        reg = 1.0 / self.reg_c  # 1/C pequeño -> poca regularización

        # Error cuadrático con ridge leve sobre b.
        def loss(theta: np.ndarray) -> float:
            a, b = float(theta[0]), float(theta[1])
            pred = 1.0 / (1.0 + np.exp(-(a + b * logit)))
            return float(np.mean((pred - y) ** 2)) + reg * 0.5 * (a ** 2 + b ** 2)

        best = None
        for guess in [(0.0, 1.0), (np.log(np.clip(np.mean(p), 1e-6, 1 - 1e-6) / (1 - np.clip(np.mean(p), 1e-6, 1 - 1e-6))), 1.0)]:
            try:
                from scipy.optimize import minimize, OptimizeWarning
                res = minimize(loss, guess, method="Nelder-Mead",
                               options={"maxiter": 2000, "xatol": 1e-7, "fatol": 1e-8})
                if best is None or res.fun < best.fun:
                    best = res
            except (ValueError, RuntimeError, TypeError):
                continue
        if best is None or not np.isfinite(best.x).all():
            logger.warning("[%s] ah_calibration: no se pudo ajustar — sin modelo.",
                           self.sector)
            self.a_, self.b_ = None, None
            return self
        self.a_, self.b_ = float(best.x[0]), float(best.x[1])
        self.n_fit_ = n

        left, _ = self._predict_raw(p_model)
        self.brier_raw_ = float(np.mean((p_model - y) ** 2))
        self.brier_cal_ = float(np.mean((left - y) ** 2))
        logger.info(
            "[%s] ah_calibration: ajustado n=%d  a=%.3f b=%.3f  Brier raw=%.4f cal=%.4f",
            self.sector, n, self.a_, self.b_,
            self.brier_raw_, self.brier_cal_,
        )
        return self

    # ── predict ──────────────────────────────────────────────────────────
    def _predict_raw(self, p_model: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        p = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
        logit = np.log(p / (1 - p))
        if not self.is_fitted:
            return p.copy(), logit
        pred = 1.0 / (1.0 + np.exp(-(self.a_ + self.b_ * logit)))
        return pred, logit

    def predict(self, p_model: ArrayLike, anti_inflation: bool = True) -> np.ndarray:
        """Devuelve p_ah calibrado. Con anti_inflation=True (default) nunca
        supera p_modelo (garantía anti-inflación)."""
        p_model = np.asarray(p_model, dtype=float)
        if not self.is_fitted:
            return p_model.copy()
        pred, _ = self._predict_raw(p_model)
        if anti_inflation:
            pred = np.minimum(pred, p_model)
        return pred

    # ── persistence ──────────────────────────────────────────────────────
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Fijar el módulo canónico para que pickle guarde la ruta real de la
        # clase y no `__main__` (lo que ocurriría al guardar desde `python -m`),
        # garantizando que load() funcione desde cualquier proceso.
        self.__module__ = "edgebet.calibration.ah_calibration"
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path: Path) -> "AhCalibrationModel":
        with open(path, "rb") as f:
            obj = pickle.load(f)
        if not isinstance(obj, AhCalibrationModel):
            raise TypeError("El archivo no contiene un AhCalibrationModel")
        return obj


# ──────────────────────────────────────────────────────────────────────────────
# Integración: calibrar la probabilidad AH de una señal del scan/EV
# ──────────────────────────────────────────────────────────────────────────────
def _model_path(sector: str, models_dir: Path | None = None) -> Path:
    models_dir = models_dir or MODELS_DIR
    return models_dir / f"ah_calibration_{sector}.pkl"


def load_models_from_disk(
    models_dir: Path | None = None,
) -> dict[str, Any]:
    """Carga todos los modelos AH guardados; ligas sin modelo -> None.

    Devuelve un dict `{sector: AhCalibrationModel | None}`. Un modelo
    inexistente o no ajustado se representa como None (fallback).
    """
    models_dir = models_dir or MODELS_DIR
    models: dict[str, Any] = {}
    for sector in AH_LEAGUES:
        path = _model_path(sector, models_dir)
        try:
            model = AhCalibrationModel.load(path)
        except (FileNotFoundError, EOFError, pickle.UnpicklingError, AttributeError):
            model = None
        else:
            if model is None or not model.is_fitted:
                model = None
        models[sector] = model
    return models


def calibrate_ah_probability(
    p_modelo: float | np.ndarray,
    sector: str,
    *,
    models_dir: Path | None = None,
    enabled: bool = True,
    anti_inflation: bool = True,
) -> float | np.ndarray:
    """Devuelve p_ah calibrado para una liga (o p_modelo sin cambios).

    Fallback seguro:
      - si `enabled=False` -> p_modelo (capaz desactivada en edge_config).
      - si la liga no tiene modelo guardado o el modelo no está ajustado
        (n < MIN_N_FIT al ajustar) -> p_modelo sin cambios.
    GARANTÍA ANTI-INFLACIÓN: con anti_inflation=True (default) el resultado
    nunca supera p_modelo.
    """
    scalar = np.isscalar(p_modelo)
    arr = np.asarray([p_modelo]) if scalar else np.asarray(p_modelo, dtype=float)
    arr = np.clip(arr, 1e-6, 1 - 1e-6)
    if not enabled:
        out = arr
    else:
        path = _model_path(sector, models_dir)
        if not path.exists():
            logger.debug("[%s] ah_calibration: sin modelo (%s) — p sin cambio.",
                         sector, path)
            out = arr
        else:
            try:
                model = AhCalibrationModel.load(path)
            except (FileNotFoundError, EOFError, pickle.UnpicklingError, AttributeError) as e:
                logger.warning("[%s] ah_calibration: carga falló (%s) — p sin cambio.",
                               sector, e)
                out = arr
            else:
                out = model.predict(arr, anti_inflation=anti_inflation)
    return float(out[0]) if scalar else out


def _get_flag(edge_config: dict[str, Any], sector: str = "") -> bool:
    """Lee `ah_calibration_enabled` de _betting_params.

    Soporta flag global y por liga:
      - `_betting_params.ah_calibration_by_sector.{sector}` tiene prioridad.
      - Si no existe, usa `_betting_params.ah_calibration_enabled` (default True).
    Evidencia MODEL-050: gap 24.85->3.12pp en 6/8 ligas; en bundesliga2 y
    laliga2 no mejora (gap 17.54 y 23.02). Por eso el default por liga es:
    True en 6 ligas, False en bundesliga2 y laliga2.
    """
    params = edge_config.get("_betting_params", {}) if isinstance(edge_config, dict) else {}
    by_sector = params.get("ah_calibration_by_sector", {})
    if isinstance(by_sector, dict) and sector and sector in by_sector:
        return bool(by_sector[sector])
    return bool(params.get("ah_calibration_enabled", True))


# ──────────────────────────────────────────────────────────────────────────────
# Fit: construir los modelos por liga desde el diagnóstico OOF
# ──────────────────────────────────────────────────────────────────────────────
def fit_ah_calibration_models(
    sectors: list[str] | None = None,
    *,
    reports_dir: Path | None = None,
    models_dir: Path | None = None,
    ev_threshold: float = 0.15,
) -> dict[str, Any]:
    """Entrena y guarda un AhCalibrationModel por liga usando las señales OOF.

    Las señales se regeneran con `eval_ah_calibration.build_ah_signals` (el
    mismo pipeline que producción, ver anti-leakage). Las ligas con n <
    MIN_N_FIT se registran como sin modelo (fallback seguro). Devuelve un
    resumen con n, Brier raw/cal por liga.
    """
    reports_dir = reports_dir or REPORTS_DIR
    models_dir = models_dir or MODELS_DIR
    from inversion.backtest.eval_ah_calibration import build_ah_signals
    sectors = list(sectors or [])
    summary: dict[str, Any] = {}
    for lg in sectors:
        oof_path = reports_dir / f"oof_preds_{lg}.parquet"
        m_path = reports_dir.parent / "data" / "processed" / f"matches_{lg}.parquet"
        if not oof_path.exists() or not m_path.exists():
            logger.info("fit AH: sin datos para %s", lg)
            continue
        oof = __import__("pandas").read_parquet(oof_path)
        matches = __import__("pandas").read_parquet(m_path)
        signals = build_ah_signals(oof, matches, lg, ev_threshold=ev_threshold)
        if len(signals) < MIN_N_FIT:
            logger.info("[%s] fit AH: n=%d < %d — sin modelo (fallback).",
                        lg, len(signals), MIN_N_FIT)
            summary[lg] = {"fitted": False, "n": len(signals), "reason": f"n<{MIN_N_FIT}"}
            continue
        p_model = np.array([s["p_model"] for s in signals], dtype=float)
        y = np.array([success_fraction(s["result"]) for s in signals], dtype=float)
        model = AhCalibrationModel(sector=lg).fit(p_model, y)
        model.save(_model_path(lg, models_dir))
        summary[lg] = {
            "fitted": True,
            "n": len(signals),
            "a": model.a_, "b": model.b_,
            "brier_raw": model.brier_raw_, "brier_cal": model.brier_cal_,
            "path": str(_model_path(lg, models_dir)),
        }
    # Guardar manifest
    # Se fusionan con los modelos ya guardados en disco para no perder ligas
    # ajustadas en ejecuciones previas por lotes (la lista pasada puede ser un
    # subconjunto de las 8 ligas del pipeline real).
    for lg, model in load_models_from_disk(models_dir).items():
        if lg in summary or model is None:
            continue
        summary[lg] = {
            "fitted": True,
            "n": model.n_fit_,
            "a": model.a_, "b": model.b_,
            "brier_raw": model.brier_raw_, "brier_cal": model.brier_cal_,
            "path": str(_model_path(lg, models_dir)),
        }
        logger.info("[%s] ah_calibration: reusado modelo de disco (n=%d).",
                    lg, model.n_fit_)
    manifest = {
        "feature": "MODEL-049",
        "min_n_fit": MIN_N_FIT,
        "anti_inflation": "p_cal = min(p_cal, p_model) siempre",
        "sectors": summary,
    }
    (models_dir / "ah_calibration_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False)
    )
    return summary


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Fita modelos de calibración AH por liga")
    ap.add_argument("--sectors", default="laliga,laliga2,bundesliga,bundesliga2,premier,seriea,ligue1,championship")
    ap.add_argument("--ev-threshold", type=float, default=0.15)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    lg_list = [item.strip() for item in args.sectors.split(",") if item.strip()]
    res = fit_ah_calibration_models(lg_list, ev_threshold=args.ev_threshold)
    print(json.dumps(res, indent=2, ensure_ascii=False))
