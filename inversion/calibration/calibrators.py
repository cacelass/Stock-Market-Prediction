"""edgebet/calibration/calibrators.py — Métricas y calibradores de probabilidad.

Extraído de ``calibrate.py`` (ISSUE-035) sin cambios de lógica: métricas de
calibración (Brier/ECE), calibradores Platt/Isotónica/Vector/Tail, cross-fit y
la calibración principal. Los meta-modelos de stacking viven en
``meta_models.py``; ``calibrate`` re-exporta todo (compatibilidad de pickle).
"""

from __future__ import annotations
from contextlib import contextmanager
from typing import Any, Callable, Optional, cast
from collections.abc import Iterator

import logging
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

logger = logging.getLogger(__name__)

CalibrationMethod = Literal["platt", "isotonic", "auto"]

DRIFT_BRIER_THRESHOLD: float = 0.015  # Degradación máxima tolerable del Brier Score

# Segmentos de cuota para calibración condicional (basados en auditoría empírica).
# Los sesgos varían por rango — una calibración global puede empeorar segmentos.
ODD_SEGMENTS: list[tuple[float, float]] = [
    (1.00, 1.50),  # Favorito extremo
    (1.50, 2.00),  # Favorito claro
    (2.00, 2.80),  # Ligeramente favorito
    (2.80, 4.50),  # Neutral / underdog
    (4.50, 20.0),  # Underdog fuerte
]


def odds_zone_label(odds: float) -> str:
    """Etiqueta de zona de cuota según ODD_SEGMENTS — compartida entre el fit
    de ConformalCalibrator (Mondrian groups) y la inferencia, para que el
    grupo usado al predecir sea idéntico al usado al calibrar.

    OJO (skew cierre vs pre-match): el fit en train_clean particiona con la
    cuota de CIERRE de cada OOF (`mkt_close_h`), mientras que la inferencia
    del scan usa la cuota ejecutable/pre-match del partido. Cerca de los
    límites (1.50/2.00/2.80/4.50) un mismo partido puede caer en grupos
    distintos → el τ Mondrian aplicado difiere del calibrado. Sin leakage
    temporal, pero medible con `zone_flip_rate`."""
    for lo, hi in ODD_SEGMENTS:
        if lo <= odds < hi:
            return f"{lo}-{hi}"
    return "oob"


def zone_flip_rate(odds_a: np.ndarray, odds_b: np.ndarray) -> float:
    """Fracción de partidos cuya etiqueta `odds_zone_label` difiere entre dos
    fuentes de cuota (p.ej. cuota de cierre vs cuota pre-match/ejecutable).

    Cuantifica el skew del Mondrian conformal cuando el fit usa una fuente
    (train_clean: `mkt_close_h`) y la inferencia otra (scan: cuotas
    ejecutables): flip ≈ 0 indica particiones coherentes; flip alto avisa de
    que los τ por grupo se aplican a partidos mal encuadrados.
    """
    a = np.asarray(odds_a, dtype=float)
    b = np.asarray(odds_b, dtype=float)
    n = min(a.size, b.size)
    if n == 0:
        return 0.0
    flips = sum(odds_zone_label(float(a[i])) != odds_zone_label(float(b[i])) for i in range(n))
    return round(flips / n, 5)


# ── Métricas ──────────────────────────────────────────────────────────────────


def brier_score(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    # EDGEBET-MODEL-002: esta es la versión POR PARTIDO (una fila one-hot por
    # partido, sin /3). El panel canónico es
    # ``edgebet.models.benchmark_metrics.brier_1x2`` (vectorizada, y = índice).
    # Misma escala, distinto uso: no son intercambiables fila a fila.
    return float(np.mean((y_prob - y_true) ** 2))


def expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 20) -> float:
    """Expected Calibration Error (ECE) con bins uniformes.

    ISSUE-009: fix — último bin incluye 1.0 (hi = 1.0 + 1e-10) para capturar
    predicciones exactas de 1.0. Default n_bins=20 (Walsh & Joshi 2024).
    """
    bins = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for j, (lo, hi) in enumerate(zip(bins[:-1], bins[1:])):
        if j == n_bins - 1:
            hi = 1.0 + 1e-10  # incluir 1.0 en el último bin
        mask = (y_prob >= lo) & (y_prob < hi)
        if mask.sum() == 0:
            continue
        ece += (mask.sum() / n) * abs(y_true[mask].mean() - y_prob[mask].mean())
    return float(ece)


def classwise_expected_calibration_error(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = 20,
    n_classes: Optional[int] = None,
) -> float:
    """
    Classwise Expected Calibration Error (Walsh & Joshi, 2024).

    ISSUE-009: fix — último bin incluye 1.0 (hi = 1.0 + 1e-10) para capturar
    predicciones exactas de 1.0 en cada clase.

    A diferencia del ECE estándar, el classwise-ECE calcula el error
    de calibración POR CLASE y lo promedia. Esto evita el problema de
    que un modelo pueda obtener un ECE bajo prediciendo la distribución
    marginal para todas las instancias (Kull et al., 2019).

    Fórmula (Ecuación 3, Walsh & Joshi 2024):
      classwise-ECE = (1/k) * Σ_k (1/n) * Σ_j |y_i(B_j,i) - p̄_i(B_j,i)|

    donde B_j,i es el j-ésimo bin para la clase i, y p̄_i(B_j,i) es la
    tasa promedio de la clase i en ese bin.

    Usar n_bins=20 como recomienda Walsh & Joshi (2024).

    Args:
        y_true: etiquetas verdaderas (n,)
        y_prob: probabilidades predichas (n,) — para clase binaria
        n_bins: número de bins (default 20, como en Walsh & Joshi)
        n_classes: número de clases (para multiclase; si None, se infiere)

    Returns:
        Classwise-ECE como float (menor = mejor calibración)
    """
    y_true = np.asarray(y_true, dtype=float)
    y_prob = np.asarray(y_prob, dtype=float)

    if len(y_true) != len(y_prob):
        raise ValueError("classwise_expected_calibration_error: y_true e y_prob deben tener la misma longitud.")

    # Para clase binaria: calcular ECE por cada clase
    if n_classes is None:
        n_classes = int(max(y_true.max(), y_prob.max()) + 1)
        n_classes = max(n_classes, 2)

    bins = np.linspace(0, 1, n_bins + 1)
    total_ece = 0.0

    for k in range(n_classes):
        bin_counts = np.zeros(n_bins)
        bin_freqs = np.zeros(n_bins)

        for j in range(n_bins):
            lo, hi = bins[j], bins[j + 1]
            if j == n_bins - 1:
                hi = 1.0 + 1e-10  # incluir 1.0 en el último bin
            mask_bin = (y_prob >= lo) & (y_prob < hi)
            bin_count = int(mask_bin.sum())
            bin_counts[j] = bin_count

            if bin_count > 0:
                # Mejor: calcular la desviación promedio de la predicción de la realidad
                bin_freqs[j] = abs(y_true[mask_bin].mean() - y_prob[mask_bin].mean())
            else:
                bin_freqs[j] = 0.0

        if bin_counts.sum() == 0:
            continue

        # ECE para clase k
        ece_k = float(np.sum(bin_counts * bin_freqs) / len(y_true))
        total_ece += ece_k

    return float(total_ece / n_classes)


def calibration_based_model_selection(
    models: dict[str, Any],
    X_val: np.ndarray,
    y_val: np.ndarray,
    n_bins: int = 20,
    X_train: np.ndarray | None = None,
    y_train: np.ndarray | None = None,
) -> tuple[str, dict[str, Any]]:
    """
    Selección de modelo basada en calibración (Walsh & Joshi, 2024).

    Ajusta los modelos en ``X_train/y_train`` y selecciona el que tenga el
    menor classwise-ECE en ``X_val/y_val``. Si no se proporciona un train
    explícito, reserva el primer 80% de ``X_val/y_val`` para ajustar y evalúa
    únicamente el 20% restante; esto mantiene compatibilidad con el API
    anterior sin evaluar sobre las mismas filas usadas para entrenar.

    También evalúa Brier Score como métrica secundaria.

    Args:
        models: dict {nombre: modelo} donde cada modelo tiene .predict_proba()
        X_val: features de validación (n_samples, n_features)
        y_val: etiquetas verdaderas (n_samples,)
        n_bins: número de bins para ECE (default 20)
        X_train: features de entrenamiento opcionales.
        y_train: etiquetas de entrenamiento opcionales.

    Returns:
        (mejor_nombre, dict_de_resultados) donde resultados contiene
        ECE, Brier Score, y accuracy para cada modelo.
    """
    X_val = np.asarray(X_val)
    y_val = np.asarray(y_val)
    if len(X_val) != len(y_val) or len(X_val) < 2:
        raise ValueError("X_val e y_val deben tener la misma longitud (>= 2)")
    if (X_train is None) != (y_train is None):
        raise ValueError("X_train e y_train deben proporcionarse juntos")
    if X_train is None:
        split = max(1, int(len(X_val) * 0.8))
        if split >= len(X_val):
            split = len(X_val) - 1
        X_train, y_train = X_val[:split], y_val[:split]
        X_eval, y_eval = X_val[split:], y_val[split:]
    else:
        X_train = np.asarray(X_train)
        y_train = np.asarray(y_train)
        if len(X_train) != len(y_train) or len(X_train) == 0:
            raise ValueError("X_train e y_train deben tener la misma longitud")
        X_eval, y_eval = X_val, y_val

    results: dict[str, dict[str, Any]] = {}

    for name, model in models.items():
        model.fit(X_train, y_train)

        try:
            y_prob = model.predict_proba(X_eval)
            if y_prob.ndim == 2:
                y_prob = y_prob[:, 1]  # tomar probabilidad de clase positiva
            y_prob = np.clip(y_prob, 1e-6, 1 - 1e-6)
        except (AttributeError, ValueError):
            # Si el modelo no tiene predict_proba o no está ajustado, usar predict
            try:
                y_pred = model.predict(X_eval)
                y_prob = np.asarray(y_pred, dtype=float)
                y_prob = np.clip(y_prob, 1e-6, 1 - 1e-6)
            except (AttributeError, TypeError, RuntimeError):
                # Modelo no usable — registrar valores por defecto
                results[name] = {
                    "classwise_ece": float("inf"),
                    "brier_score": float("inf"),
                    "accuracy": 0.0,
                    "y_prob": np.zeros(len(y_eval)),
                }
                continue

        ece = classwise_expected_calibration_error(y_eval, y_prob, n_bins=n_bins)
        brier = float(np.mean((y_prob - y_eval) ** 2))

        # Accuracy
        y_pred_class = (y_prob >= 0.5).astype(int)
        accuracy = float(np.mean(y_pred_class == y_eval))

        results[name] = {
            "classwise_ece": ece,
            "brier_score": brier,
            "accuracy": accuracy,
            "y_prob": y_prob,
        }

    # Seleccionar el modelo con menor classwise-ECE
    best_name = min(results, key=lambda n: results[n]["classwise_ece"])

    return best_name, results


# ── Control de hilos ──────────────────────────────────────────────────────────


@contextmanager
def _single_threaded_blas() -> Iterator[None]:
    """Limita OpenMP a 1 hilo mientras se entrenan los blenders HGBC.

    Medido el 2026-07-14 en esta máquina (6 núcleos): un fit de
    HistGradientBoostingClassifier sobre 720 filas × 5 columnas tarda ~41 s con
    los hilos por defecto y ~0.03 s con uno solo — x1370. El coste no escala con
    los datos (200 filas tardan lo mismo que 720), así que es overhead de
    sincronización de OpenMP, no cálculo: con datasets tan pequeños, repartir
    cada nodo del árbol entre 6 hilos cuesta mucho más que evaluarlo.

    Afecta a `make audit` (un StackingMetaModel por liga = 4 HGBC).
    """
    try:
        from threadpoolctl import threadpool_limits
    except ImportError:  # threadpoolctl viene con scikit-learn; si falta, seguir
        yield
        return
    with threadpool_limits(limits=1, user_api="openmp"):
        yield


def cross_fit_calibrate(
    p_raw: np.ndarray,
    y_true: np.ndarray,
    fit_fn: Callable[[np.ndarray, np.ndarray], Any],
    n_splits: int = 5,
) -> np.ndarray:
    """Calibra por cross-fitting: cada fila la predice un calibrador que NO la vio.

    El patrón `cal.fit(p, y)` seguido de `cal.predict(p)` mide el calibrador
    sobre las mismas filas que lo entrenaron. La isotónica es muy flexible (puede
    ajustar cualquier función monótona), así que eso infla la precisión aparente
    — es el mismo error que el stacking in-sample del audit (TRACKING Pasada 10).
    El propio código ya lo intuía: el calibrador de empate usa Platt "porque la
    isotónica overfit en OOF (0.187 vs 0.188) pero pierde en OOS real"; Platt solo
    tiene 2 parámetros y apenas puede sobreajustar. Esto ataca la causa.

    El calibrador que va a PRODUCCIÓN debe seguir ajustándose con todas las filas
    (aplicará a partidos nuevos, no a estos). Esta función es para las
    probabilidades OOF que se usan para MEDIR y para alimentar otros ajustes
    (stacking, peso de blend, brier_vs_market, oof_preds exportados).

    Se usa KFold sin shuffle: preserva el orden y elimina el sesgo de auto-ajuste,
    que es el bug real. Un split puramente temporal sería más estricto pero dejaría
    las primeras filas sin calibrar.

    Args:
        p_raw: probabilidades crudas OOF (N,)
        y_true: outcomes binarios (N,)
        fit_fn: callable(p_tr, y_tr) -> objeto con .predict(p). Se llama una vez
            por fold, así que debe construir un calibrador NUEVO en cada llamada.
        n_splits: número de folds.

    Returns:
        (N,) probabilidades calibradas fuera de muestra.
    """
    from sklearn.model_selection import KFold

    p_raw = np.asarray(p_raw, dtype=float)
    y_true = np.asarray(y_true, dtype=float)
    n = len(p_raw)
    if n < n_splits * 20:
        logger.info(
            "cross_fit_calibrate: n=%d insuficiente para %d folds — se devuelve la calibración in-sample (sesgo optimista conocido).",
            n,
            n_splits,
        )
        return np.asarray(fit_fn(p_raw, y_true).predict(p_raw), dtype=float)

    out = np.empty(n, dtype=float)
    for tr_idx, va_idx in KFold(n_splits=n_splits, shuffle=False).split(p_raw):
        cal = fit_fn(p_raw[tr_idx], y_true[tr_idx])
        out[va_idx] = cal.predict(p_raw[va_idx])
    return out


# ── Calibradores ──────────────────────────────────────────────────────────────


class PlattCalibrator:
    def __init__(self) -> None:
        self._lr: Optional[LogisticRegression] = None

    def fit(self, p_raw: np.ndarray, y_true: np.ndarray) -> "PlattCalibrator":
        p = np.clip(p_raw, 1e-6, 1 - 1e-6)
        logit = np.log(p / (1 - p)).reshape(-1, 1)
        self._lr = LogisticRegression(C=1e10, solver="lbfgs")
        self._lr.fit(logit, y_true)
        return self

    def predict(self, p_raw: np.ndarray) -> np.ndarray:
        if self._lr is None:
            raise RuntimeError("PlattCalibrator: llamar a fit() primero.")
        p = np.clip(p_raw, 1e-6, 1 - 1e-6)
        logit = np.log(p / (1 - p)).reshape(-1, 1)
        return cast(np.ndarray, self._lr.predict_proba(logit)[:, 1])


class VectorScalingCalibrator:
    """Calibración multiclase nativa: ``softmax(A·log p + b)`` con A diagonal.

    Es el caso diagonal de la calibración de Dirichlet (Kull et al., 2019) y la
    alternativa que la literatura reciente de fútbol 1X2 encuentra ligeramente
    mejor que Platt one-vs-rest: 6 parámetros, salida coherente por
    construcción (no hay que renormalizar) y contiene la identidad
    (A=1, b=0), así que no descalibra un modelo ya calibrado.

    Se ajusta minimizando log-loss con L-BFGS y una L2 pequeña sobre ``b`` y
    ``A−1``. Con miles de partidos los 6 parámetros están bien determinados;
    la L2 solo estabiliza folds pequeños.
    """

    def __init__(self, l2: float = 1e-3) -> None:
        self.l2 = float(l2)
        self._a: Optional[np.ndarray] = None
        self._b: Optional[np.ndarray] = None

    def _softmax(self, logp: np.ndarray) -> np.ndarray:
        z = logp * self._a + self._b
        z = z - z.max(axis=1, keepdims=True)
        p = np.exp(z)
        return cast(np.ndarray, p / p.sum(axis=1, keepdims=True))

    def fit(self, probs: np.ndarray, y_true: np.ndarray) -> "VectorScalingCalibrator":
        from scipy.optimize import minimize

        p = np.clip(np.asarray(probs, dtype=float), 1e-6, 1.0)
        y = np.asarray(y_true, dtype=int).ravel()
        if p.ndim != 2 or p.shape[1] != 3 or len(p) != len(y):
            raise ValueError("VectorScalingCalibrator espera probs (n,3) e y (n,)")
        logp = np.log(p)
        n = len(y)
        onehot = np.eye(3)[y]
        l2 = self.l2

        def objective(theta: np.ndarray) -> tuple[float, np.ndarray]:
            a, b = theta[:3], theta[3:]
            z = logp * a + b
            z = z - z.max(axis=1, keepdims=True)
            p_hat = np.exp(z)
            p_hat /= p_hat.sum(axis=1, keepdims=True)
            chosen = np.clip(p_hat[np.arange(n), y], 1e-15, 1.0)
            loss = float(-np.mean(np.log(chosen)))
            # dNLL/dz = (p_hat − onehot)/n
            g = (p_hat - onehot) / n
            grad = np.empty(6, dtype=float)
            grad[:3] = np.sum(g * logp, axis=0) + l2 * (a - 1.0)
            grad[3:] = np.sum(g, axis=0) + l2 * b
            loss += 0.5 * l2 * (float(np.sum((a - 1.0) ** 2)) + float(np.sum(b**2)))
            return loss, grad

        res = minimize(
            objective,
            np.array([1.0, 1.0, 1.0, 0.0, 0.0, 0.0]),
            jac=True,
            method="L-BFGS-B",
            options={"maxiter": 500},
        )
        self._a = np.asarray(res.x[:3], dtype=float)
        self._b = np.asarray(res.x[3:], dtype=float)
        return self

    def predict(self, probs: np.ndarray) -> np.ndarray:
        if self._a is None or self._b is None:
            raise RuntimeError("VectorScalingCalibrator: llamar a fit() primero.")
        p = np.clip(np.asarray(probs, dtype=float), 1e-6, 1.0)
        return self._softmax(np.log(p))


class IsotonicCalibrator:
    def __init__(self) -> None:
        self._iso: Optional[IsotonicRegression] = None

    def fit(self, p_raw: np.ndarray, y_true: np.ndarray) -> "IsotonicCalibrator":
        self._iso = IsotonicRegression(out_of_bounds="clip")
        self._iso.fit(p_raw, y_true)
        return self

    def predict(self, p_raw: np.ndarray) -> np.ndarray:
        if self._iso is None:
            raise RuntimeError("IsotonicCalibrator: llamar a fit() primero.")
        return cast(np.ndarray, self._iso.predict(p_raw))


class SegmentedIsotonicCalibrator:
    """
    Calibración isotónica por segmento de cuota de mercado.

    Justificación: los sesgos del modelo varían por rango de cuota.
    Una calibración global puede corregir bien el segmento [2.0-2.5) pero
    introducir sesgo en [1.0-1.5) o viceversa. Calibrar por segmento
    minimiza la ECE en cada rango de forma independiente.

    Si un segmento tiene menos de `min_samples` muestras, cae en el
    calibrador global para evitar overfitting.

    Args:
        segments:    lista de (lo, hi) en espacio de probabilidad (0-1).
                     Se interpretan como P_modelo, no cuota de mercado.
        min_samples: mínimo de muestras para ajustar un segmento propio.
    """

    def __init__(
        self,
        segments: Optional[list[tuple[float, float]]] = None,
        min_samples: int = 30,
    ) -> None:
        # Convertir límites de cuota a probabilidad (inversión)
        if segments is None:
            # ODD_SEGMENTS convertidos a espacio de probabilidad
            self._seg_bounds = [(1 / hi, 1 / lo) for lo, hi in ODD_SEGMENTS]
        else:
            self._seg_bounds = segments
        self._min_samples = min_samples
        self.n_segments = 0  # 0 = AutoScale (fit() lo recalcula según n); fix 2026-06-27:
        # nunca se inicializaba -> AttributeError en cada llamada a fit()
        self._global_iso: Optional[IsotonicRegression] = None
        self._seg_isos: dict[int, IsotonicRegression] = {}

    def fit(self, p_raw: np.ndarray, y_true: np.ndarray) -> "SegmentedIsotonicCalibrator":
        p_raw = np.asarray(p_raw, dtype=float)
        y_true = np.asarray(y_true, dtype=float)
        # Auto n_segments: 3 si n<500, 7 si n>=2000, else 5
        if self.n_segments == 0:
            n = len(p_raw)
            self.n_segments = 3 if n < 500 else (7 if n >= 2000 else 5)
            # Recompute segment bounds
            self._seg_bounds = [(i / self.n_segments, (i + 1) / self.n_segments) for i in range(self.n_segments)]
        # Calibrador global (fallback)
        self._global_iso = IsotonicRegression(out_of_bounds="clip")
        self._global_iso.fit(p_raw, y_true)

        # Calibradores por segmento
        self._seg_isos = {}
        for idx, (lo, hi) in enumerate(self._seg_bounds):
            mask = (p_raw >= lo) & (p_raw < hi)
            n = mask.sum()
            if n < self._min_samples:
                logger.debug(
                    "Segmento [%.2f, %.2f): solo %d muestras — usando global.",
                    lo,
                    hi,
                    n,
                )
                continue
            iso = IsotonicRegression(out_of_bounds="clip")
            iso.fit(p_raw[mask], y_true[mask])
            self._seg_isos[idx] = iso
            brier_seg = float(np.mean((iso.predict(p_raw[mask]) - y_true[mask]) ** 2))
            logger.info("Segmento [%.2f, %.2f): n=%d  Brier_seg=%.5f", lo, hi, n, brier_seg)

        logger.info(
            "SegmentedIsotonicCalibrator: %d/%d segmentos con calibrador propio.",
            len(self._seg_isos),
            len(self._seg_bounds),
        )
        return self

    def predict(self, p_raw: np.ndarray) -> np.ndarray:
        if self._global_iso is None:
            raise RuntimeError("SegmentedIsotonicCalibrator: llamar a fit() primero.")
        p_raw = np.asarray(p_raw, dtype=float)
        result = self._global_iso.predict(p_raw).copy()

        for idx, (lo, hi) in enumerate(self._seg_bounds):
            if idx not in self._seg_isos:
                continue
            mask = (p_raw >= lo) & (p_raw < hi)
            if mask.any():
                result[mask] = self._seg_isos[idx].predict(p_raw[mask])

        return cast(np.ndarray, result)


class TailOnlyCalibrator:
    """Calibración isotónica limitada a la COLA de cuota del local (underdogs).

    Motivación (MODEL-042): el modelo pierde sistemáticamente en el segmento
    home_odds >= 2.5 (p.ej. laliga [2.5-3.5) ΔBrier=+0.0077 y [3.5-99)
    +0.0091 en reports/edge_config.json). CAL-002 demostró que la isotónica
    GLOBAL empeora el Brier OOF (+1.2 miliBrier en LaLiga) y está desactivada
    en producción. Esta variante ajusta la isotónica SOLO con las muestras de
    la cola (home_odds >= lo) y en predict solo transforma esas mismas filas;
    fuera de la cola devuelve p_raw intacto. El resto del simplex (draw/away)
    y la renormalización con el cap 0.45 los gestiona el llamador
    (_dc_probs_calibrated en edgebet/models/dixon_coles.py).

    A diferencia de SegmentedIsotonicCalibrator (que segmenta por probabilidad
    del modelo), este calibrador segmenta por CUOTA DE MERCADO del local, que
    es la variable ex-ante con la que el audit mide la pérdida.

    Args:
        lo:           umbral de cuota del local (default 2.5). La cola es
                      home_odds >= lo.
        min_samples:  mínimo de muestras en la cola para ajustar la isotónica;
                      por debajo, predict() devuelve p_raw sin cambio (evita
                      overfitting de calibración con muestras diminutas).

    Uso:
        cal = TailOnlyCalibrator(lo=2.5).fit(ph_oof, y_home_oof, odds_h=oh_oof)
        ph_cal = cal.predict(ph_new, odds_h=oh_new)  # solo cambia la cola
    """

    def __init__(self, lo: float = 2.5, min_samples: int = 30) -> None:
        if lo <= 1.0:
            raise ValueError(f"TailOnlyCalibrator: lo={lo} debe ser > 1.0 (cuota).")
        self.lo = float(lo)
        self.min_samples = int(min_samples)
        self._iso: Optional[IsotonicRegression] = None
        self.n_fit_: int = 0

    def fit(
        self,
        p_raw: np.ndarray,
        y_true: np.ndarray,
        odds_h: Optional[np.ndarray] = None,
    ) -> "TailOnlyCalibrator":
        """Ajusta la isotónica usando SOLO las muestras con home_odds >= lo.

        Si odds_h es None (partidos sin cuota de mercado) no se puede decidir
        la cola: no se ajusta nada y predict() devuelve p_raw intacto.
        """
        p_raw = np.asarray(p_raw, dtype=float)
        y_true = np.asarray(y_true, dtype=float)
        self._iso = None
        self.n_fit_ = 0
        if odds_h is None:
            logger.warning("TailOnlyCalibrator: sin odds_h en fit — no se ajusta nada (la cola no es decidible).")
            return self
        odds_h = np.asarray(odds_h, dtype=float)
        mask = odds_h >= self.lo
        n = int(mask.sum())
        if n < self.min_samples:
            logger.info(
                "TailOnlyCalibrator: cola home_odds>=%.2f con n=%d < %d — sin calibrador (predict devuelve p_raw).",
                self.lo,
                n,
                self.min_samples,
            )
            return self
        self.n_fit_ = n
        self._iso = IsotonicRegression(out_of_bounds="clip")
        self._iso.fit(p_raw[mask], y_true[mask])
        logger.info(
            "TailOnlyCalibrator: isotónica ajustada con n=%d (home_odds>=%.2f).",
            n,
            self.lo,
        )
        return self

    def predict(
        self,
        p_raw: np.ndarray,
        odds_h: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """Aplica la isotónica solo a las filas con home_odds >= lo.

        Si no hay calibrador ajustado (n < min_samples o sin odds_h en fit)
        o odds_h es None en predict, devuelve p_raw sin cambios.
        """
        p_raw = np.asarray(p_raw, dtype=float)
        if self._iso is None or odds_h is None:
            return p_raw.copy()
        odds_h = np.asarray(odds_h, dtype=float)
        if len(p_raw) != len(odds_h):
            raise ValueError(f"TailOnlyCalibrator.predict: p_raw y odds_h deben tener la misma longitud (got {len(p_raw)} vs {len(odds_h)}).")
        result = p_raw.copy()
        mask = odds_h >= self.lo
        if mask.any():
            result[mask] = self._iso.predict(p_raw[mask])
        return result

    def is_fitted(self) -> bool:
        return self._iso is not None


def cross_fit_tail_calibrate(
    p_raw: np.ndarray,
    y_true: np.ndarray,
    odds_h: np.ndarray,
    lo: float = 2.5,
    n_splits: int = 5,
    min_samples: int = 30,
) -> np.ndarray:
    """Calibración tail-only por cross-fitting (mismo patrón que
    cross_fit_calibrate): cada fila de la cola la predice un calibrador que NO
    la vio; las filas fuera de la cola se devuelven sin cambios.

    KFold sin shuffle, preservando el orden temporal. Si la cola tiene menos
    de `min_samples` filas, devuelve p_raw copiado sin cambios (evita medir
    un calibrador sobre las filas que lo entrenaron — mismo sesgo optimista
    que cross_fit_calibrate documenta).
    """
    p_raw = np.asarray(p_raw, dtype=float)
    y_true = np.asarray(y_true, dtype=float)
    odds_h = np.asarray(odds_h, dtype=float)

    out = p_raw.copy()
    loc = np.where(odds_h >= lo)[0]
    if len(loc) < min_samples:
        logger.info(
            "cross_fit_tail_calibrate: cola con n=%d < %d — sin calibrar.",
            len(loc),
            min_samples,
        )
        return out

    from sklearn.model_selection import KFold

    for tr_pos, va_pos in KFold(n_splits=n_splits, shuffle=False).split(loc):
        cal = TailOnlyCalibrator(lo=lo, min_samples=min_samples).fit(
            p_raw[loc[tr_pos]],
            y_true[loc[tr_pos]],
            odds_h=odds_h[loc[tr_pos]],
        )
        out[loc[va_pos]] = cal.predict(p_raw[loc[va_pos]], odds_h=odds_h[loc[va_pos]])
    return out


def resolve_tail_calibrator(
    edge_config: dict[str, Any],
    model_meta: dict[str, Any],
    sector: str,
) -> Optional["TailOnlyCalibrator"]:
    """Devuelve el TailOnlyCalibrator que debe usar el scan para una liga.

    La activación es estrictamente opt-in (MODEL-042, gate MODEL-001):
      - edge_config[sector].tail_calibration_enabled == true (default false)
      - Y el modelo guardado expone ``iso_tail_home`` (un TailOnlyCalibrator
        real, p.ej. entrenado por train_clean con el flag activo).

    En cualquier otro caso devuelve None → el scan produce exactamente las
    mismas probs raw que hoy (regresión garantizada).
    """
    cfg = edge_config.get(sector, {}) if isinstance(edge_config, dict) else {}
    if not isinstance(cfg, dict) or not cfg.get("tail_calibration_enabled"):
        return None
    tail = model_meta.get("iso_tail_home")
    if isinstance(tail, TailOnlyCalibrator) and tail.is_fitted():
        logger.info(
            "[%s] tail_calibration_enabled=true y iso_tail_home presente — aplicando TailOnlyCalibrator(lo=%.2f, n=%d).",
            sector,
            tail.lo,
            tail.n_fit_,
        )
        return tail
    logger.warning(
        "[%s] tail_calibration_enabled=true pero sin TailOnlyCalibrator ajustado en el modelo — se ignora (probs raw).",
        sector,
    )
    return None


# ── Calibración principal ─────────────────────────────────────────────────────


def calibrate(
    p_raw: np.ndarray,
    y_true: np.ndarray,
    method: CalibrationMethod = "auto",
    val_p_raw: Optional[np.ndarray] = None,
    val_y_true: Optional[np.ndarray] = None,
    segmented: bool = False,
) -> tuple[PlattCalibrator | IsotonicCalibrator | SegmentedIsotonicCalibrator, dict[str, Any]]:
    """
    Calibra probabilidades crudas del modelo.

    IMPORTANTE: p_raw y y_true deben ser del conjunto de VALIDACIÓN,
    nunca del mismo conjunto que se usó para entrenar el modelo.
    De lo contrario, la calibración estará sesgada (overfitting de calibración).

    Args:
        segmented: si True, usa SegmentedIsotonicCalibrator en lugar de
                   IsotonicCalibrator global. Recomendado cuando el
                   conjunto de validación tiene >= 300 muestras y se
                   observan sesgos distintos por rango de cuota.
    """
    calibrator: PlattCalibrator | IsotonicCalibrator | SegmentedIsotonicCalibrator
    iso: IsotonicCalibrator | SegmentedIsotonicCalibrator
    if method == "auto":
        if val_p_raw is None or val_y_true is None:
            logger.warning("'auto' sin val set — usando Platt.")
            method = "platt"
            calibrator = PlattCalibrator().fit(p_raw, y_true)
            method_used = "platt"
        else:
            platt = PlattCalibrator().fit(p_raw, y_true)
            if segmented:
                iso = SegmentedIsotonicCalibrator().fit(p_raw, y_true)
            else:
                iso = IsotonicCalibrator().fit(p_raw, y_true)
            bs_p = brier_score(val_y_true, platt.predict(val_p_raw))
            bs_i = brier_score(val_y_true, iso.predict(val_p_raw))
            logger.info("Brier Platt=%.5f | Isotónica%s=%.5f", bs_p, " (segmentada)" if segmented else "", bs_i)
            calibrator = platt if bs_p <= bs_i else iso
            method_used = "platt" if bs_p <= bs_i else ("isotonic_segmented" if segmented else "isotonic")
    else:
        method_used = method
        if method == "platt":
            calibrator = PlattCalibrator().fit(p_raw, y_true)
        elif segmented:
            calibrator = SegmentedIsotonicCalibrator().fit(p_raw, y_true)
            method_used = "isotonic_segmented"
        else:
            calibrator = IsotonicCalibrator().fit(p_raw, y_true)

    p_cal = calibrator.predict(p_raw)
    metrics = {
        "method": method_used,
        "brier_score_raw": brier_score(y_true, p_raw),
        "brier_score_calibrated": brier_score(y_true, p_cal),
        "ece_raw": expected_calibration_error(y_true, p_raw),
        "ece_calibrated": expected_calibration_error(y_true, p_cal),
        "segmented": segmented,
    }

    logger.info(
        "Calibración: Brier %.5f→%.5f | ECE %.5f→%.5f", metrics["brier_score_raw"], metrics["brier_score_calibrated"], metrics["ece_raw"], metrics["ece_calibrated"]
    )
    return calibrator, metrics


def get_calibration_curve(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> pd.DataFrame:
    frac, mean_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="uniform")
    bins = np.linspace(0, 1, n_bins + 1)
    counts = [int(((y_prob >= lo) & (y_prob < hi)).sum()) for lo, hi in zip(bins[:-1], bins[1:])]
    return pd.DataFrame(
        {
            "mean_predicted_prob": mean_pred,
            "fraction_of_positives": frac,
            "bin_count": counts[: len(mean_pred)],
        }
    )


# ── Monitor de drift de calibración ──────────────────────────────────────────


def monitor_calibration_drift(
    calibrator: PlattCalibrator | IsotonicCalibrator | SegmentedIsotonicCalibrator,
    y_true_new: np.ndarray,
    p_raw_new: np.ndarray,
    baseline_brier: float,
) -> dict[str, Any]:
    """
    Detecta si la calibración se ha degradado en datos recientes.

    Si el Brier Score actual supera baseline + DRIFT_BRIER_THRESHOLD,
    emite una advertencia: el modelo puede necesitar recalibración
    o reentrenamiento completo.

    Llamar periódicamente (e.g., al final de cada jornada) para detectar
    data drift en la calibración de forma temprana.
    """
    p_cal_new = calibrator.predict(p_raw_new)
    current_brier = brier_score(y_true_new, p_cal_new)
    degradation = current_brier - baseline_brier

    result = {
        "baseline_brier": baseline_brier,
        "current_brier": current_brier,
        "degradation": degradation,
        "drift_detected": degradation > DRIFT_BRIER_THRESHOLD,
        "recommendation": ("RECALIBRAR o REENTRENAR el modelo — Brier Score degradado." if degradation > DRIFT_BRIER_THRESHOLD else "Calibración estable."),
    }

    if result["drift_detected"]:
        logger.warning(
            "DRIFT DE CALIBRACIÓN detectado: Brier %.5f → %.5f (+%.5f > umbral %.5f). %s",
            baseline_brier,
            current_brier,
            degradation,
            DRIFT_BRIER_THRESHOLD,
            result["recommendation"],
        )
    else:
        logger.info("Calibración estable: Brier=%.5f (Δ=%.5f)", current_brier, degradation)

    return result


# ── Meta-modelo de stacking (modelo + mercado) ────────────────────────────────
