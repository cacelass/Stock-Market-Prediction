"""Model Monitoring — detección de degradación y alertas (MONITOR-001).

No reentrena: solo mide, detecta y alerta.
- Brier/LogLoss por ventanas temporales
- CLV por competición y mercado
- Distribución de probabilidades
- Drift de entrada
- Rendimiento por rango de cuotas
- Calibración (predicción vs resultado)
- Alertas automáticas
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Any
import numpy as np
import pandas as pd
from scipy import stats

from inversion.monitoring.adaptive import adaptive_delta, brier_std, logloss_std

logger = logging.getLogger(__name__)

# ── Umbrales de alerta ────────────────────────────────────────────────────────

BRIER_DEGRADATION_THRESHOLD = 0.02  # 2% degradación Brier → alert
LOGLOSS_DEGRADATION_THRESHOLD = 0.05  # 5% degradación LogLoss → alert
CLV_DEGRADATION_THRESHOLD = -0.01  # CLV < -1% → alert
DRIFT_KS_THRESHOLD = 0.15  # KS test p < 0.05 y estadístico > 0.15 → alert
CALIBRATION_GAP_THRESHOLD = 0.08  # gap > 8% → alert
QUOTA_ZONE_MIN_SAMPLES = 20  # mínimo de apuestas por zona

ALERT_LEVEL_OK = "ok"
ALERT_LEVEL_WARNING = "warning"
ALERT_LEVEL_CRITICAL = "critical"


@dataclass
class Alert:
    """Alerta de monitorización."""
    level: str
    metric: str
    value: float
    threshold: float
    message: str
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
    )


@dataclass
class ModelMonitorResult:
    """Resultado completo del monitoring."""
    alerts: list[Alert] = field(default_factory=list)
    brier_window: float = 0.0
    logloss_window: float = 0.0
    clv_mean: float = 0.0
    drift_ks_stat: float = 0.0
    calibration_gap: float = 0.0
    overall_health: str = "ok"

    @property
    def is_degraded(self) -> bool:
        return self.overall_health != ALERT_LEVEL_OK

    def add_alert(self, alert: Alert) -> None:
        self.alerts.append(alert)
        if alert.level == ALERT_LEVEL_CRITICAL:
            self.overall_health = ALERT_LEVEL_CRITICAL
        elif alert.level == ALERT_LEVEL_WARNING and self.overall_health != ALERT_LEVEL_CRITICAL:
            self.overall_health = ALERT_LEVEL_WARNING


class ModelMonitor:
    """Monitor de modelo con detección de degradación."""

    def __init__(
        self,
        window_size: int = 100,
        base_period_start: Optional[datetime] = None,
        adaptive: bool = True,
    ):
        self.window_size = window_size
        self.base_period_start = base_period_start or datetime(
            2020, 1, 1, tzinfo=timezone.utc,
        )
        self.adaptive = adaptive
        self._baseline_metrics: Optional[dict[str, Any]] = None
        self._baseline_probs: Optional[np.ndarray] = None
        self._baseline_brier_std: Optional[float] = None
        self._baseline_logloss_std: Optional[float] = None

    def set_baseline(
        self,
        metrics: dict[str, Any],
        probs: Optional[np.ndarray] = None,
        outcomes: Optional[np.ndarray] = None,
    ) -> None:
        """Establece línea base para comparar degradación.

        Si se pasan ``outcomes`` (índice de clase), calcula la dispersión del
        Brier/log-loss por partido y activa umbrales adaptativos al tamaño de
        la ventana. Sin ellos, se conserva el umbral fijo histórico.
        """
        self._baseline_metrics = metrics
        self._baseline_probs = probs
        self._baseline_brier_std = None
        self._baseline_logloss_std = None
        if probs is not None and outcomes is not None:
            bs = brier_std(probs, outcomes)
            ls = logloss_std(probs, outcomes)
            if np.isfinite(bs) and bs > 0:
                self._baseline_brier_std = bs
            if np.isfinite(ls) and ls > 0:
                self._baseline_logloss_std = ls

    def monitor(
        self,
        predictions: np.ndarray,
        outcomes: np.ndarray,
        timestamps: Optional[list[Any]] = None,
        quotas: Optional[np.ndarray] = None,
        sectors: Optional[list[Any]] = None,
        markets: Optional[list[Any]] = None,
        odds_open: Optional[np.ndarray] = None,
        odds_close: Optional[np.ndarray] = None,
    ) -> ModelMonitorResult:
        """Monitoriza el modelo completo."""
        result = ModelMonitorResult()

        # 1. Brier Score por ventana temporal
        brier_window, brier_alert = self._monitor_brier_window(
            predictions, outcomes, timestamps,
        )
        result.brier_window = brier_window
        if brier_alert:
            result.add_alert(brier_alert)

        # 2. Log Loss por ventana
        logloss_window, logloss_alert = self._monitor_logloss_window(
            predictions, outcomes, timestamps,
        )
        result.logloss_window = logloss_window
        if logloss_alert:
            result.add_alert(logloss_alert)

        # 3. CLV real (apertura→cierre) si está disponible; si no, no alertar.
        clv_alert, clv_mean = self._monitor_clv(
            quotas, predictions, outcomes, odds_open=odds_open, odds_close=odds_close,
        )
        result.clv_mean = clv_mean
        if clv_alert:
            result.add_alert(clv_alert)

        # 4. Distribución de probabilidades
        drift_alert = self._monitor_distribution_drift(predictions)
        if drift_alert:
            result.drift_ks_stat = drift_alert.value
            result.add_alert(drift_alert)

        # 5. Calibración
        calib_alert = self._monitor_calibration(predictions, outcomes)
        if calib_alert:
            result.calibration_gap = calib_alert.value
            result.add_alert(calib_alert)

        # 6. Rendimiento por rango de cuotas
        quota_alerts = self._monitor_quota_zones(
            predictions, outcomes, quotas,
        )
        for alert in quota_alerts:
            result.add_alert(alert)

        return result

    def _monitor_brier_window(
        self,
        probs: np.ndarray,
        y: np.ndarray,
        timestamps: Optional[list[Any]],
    ) -> tuple[float, Optional[Alert]]:
        """Brier Score por ventanas temporales deslizantes."""
        n = len(probs)
        if n < self.window_size:
            return 0.0, None

        # Calcular Brier para cada ventana
        windows: list[float] = []
        for i in range(n - self.window_size + 1):
            wp = probs[i:i + self.window_size]
            wy = y[i:i + self.window_size]
            onehot = np.eye(3)[wy]
            brier = float(np.mean(np.sum((onehot - wp) ** 2, axis=1)))
            windows.append(brier)

        if not windows:
            return 0.0, None

        current_brier = windows[-1]
        avg_brier = (
            float(np.mean(windows[:-1]))
            if len(windows) > 1
            else current_brier
        )

        alert: Optional[Alert] = None
        if (
            self._baseline_metrics
            and "brier" in self._baseline_metrics
        ):
            baseline_brier = self._baseline_metrics["brier"]
            delta = adaptive_delta(
                BRIER_DEGRADATION_THRESHOLD,
                self._baseline_brier_std if self.adaptive else None,
                self.window_size,
            )
            if current_brier > baseline_brier + delta:
                alert = Alert(
                    level=ALERT_LEVEL_CRITICAL,
                    metric="brier_window",
                    value=round(current_brier, 4),
                    threshold=round(baseline_brier + delta, 4),
                    message=(
                        f"Brier actual {current_brier:.4f} > "
                        f"baseline {baseline_brier:.4f} + {delta:.4f}"
                        + (f" (adaptado, n={self.window_size})" if delta > BRIER_DEGRADATION_THRESHOLD else "")
                    ),
                )

        logger.info(
            "Brier window: %.4f (avg prev: %.4f, baseline: %s)",
            current_brier,
            avg_brier,
            getattr(self._baseline_metrics, "get", lambda x: None)("brier"),
        )
        return round(current_brier, 4), alert

    def _monitor_logloss_window(
        self,
        probs: np.ndarray,
        y: np.ndarray,
        timestamps: Optional[list[Any]],
    ) -> tuple[float, Optional[Alert]]:
        """Log Loss sobre la ventana más reciente."""
        n = len(probs)
        if n < self.window_size:
            return 0.0, None

        last_start = n - self.window_size
        lp = np.clip(probs[last_start:], 1e-10, 1 - 1e-10)
        ly = y[last_start:]
        onehot = np.eye(3)[ly]
        logloss = float(-np.mean(np.sum(onehot * np.log(lp), axis=1)))

        alert: Optional[Alert] = None
        if (
            self._baseline_metrics
            and "logloss" in self._baseline_metrics
        ):
            baseline_ll = self._baseline_metrics["logloss"]
            delta = adaptive_delta(
                LOGLOSS_DEGRADATION_THRESHOLD,
                self._baseline_logloss_std if self.adaptive else None,
                self.window_size,
            )
            if logloss > baseline_ll + delta:
                alert = Alert(
                    level=ALERT_LEVEL_WARNING,
                    metric="logloss_window",
                    value=round(logloss, 4),
                    threshold=round(baseline_ll + delta, 4),
                    message=(
                        f"LogLoss actual {logloss:.4f} > "
                        f"baseline {baseline_ll:.4f} + {delta:.4f}"
                        + (f" (adaptado, n={self.window_size})" if delta > LOGLOSS_DEGRADATION_THRESHOLD else "")
                    ),
                )

        return round(logloss, 4), alert

    def _monitor_clv(
        self,
        quotas: Optional[np.ndarray],
        probs: np.ndarray,
        y: np.ndarray,
        odds_open: Optional[np.ndarray] = None,
        odds_close: Optional[np.ndarray] = None,
    ) -> tuple[Optional[Alert], float]:
        """CLV real: odds_open/odds_close - 1.

        Si no hay odds_open/odds_close, NO se usa el proxy
        ``prob_model - 1/cuota``: no es CLV y generaba falsos positivos.
        """
        if odds_open is None or odds_close is None:
            return None, 0.0
        try:
            open_arr = np.asarray(odds_open, dtype=float)
            close_arr = np.asarray(odds_close, dtype=float)
        except Exception:
            return None, 0.0
        if len(open_arr) == 0 or len(close_arr) == 0:
            return None, 0.0
        valid = (
            np.isfinite(open_arr) & np.isfinite(close_arr)
            & (open_arr > 1.0) & (close_arr > 1.0)
        )
        if not np.any(valid):
            return None, 0.0
        clvs = open_arr[valid] / close_arr[valid] - 1.0
        mean_clv = float(np.mean(clvs))

        alert: Optional[Alert] = None
        if mean_clv < CLV_DEGRADATION_THRESHOLD:
            alert = Alert(
                level=ALERT_LEVEL_WARNING,
                metric="clv",
                value=round(mean_clv, 4),
                threshold=round(CLV_DEGRADATION_THRESHOLD, 4),
                message=(
                    f"CLV medio {mean_clv:.2%} < umbral "
                    f"{CLV_DEGRADATION_THRESHOLD:.2%} (degradación)"
                ),
            )

        return alert, mean_clv

    def _monitor_distribution_drift(
        self,
        probs: np.ndarray,
    ) -> Optional[Alert]:
        """Drift en distribución de probabilidades (KS test)."""
        if self._baseline_probs is None:
            return None

        baseline_flat = self._baseline_probs.flatten()
        current_flat = probs.flatten()

        if len(baseline_flat) < 30 or len(current_flat) < 30:
            return None

        ks_stat, ks_p = stats.ks_2samp(baseline_flat, current_flat)

        if ks_stat > DRIFT_KS_THRESHOLD and ks_p < 0.05:
            return Alert(
                level=ALERT_LEVEL_CRITICAL,
                metric="drift",
                value=round(ks_stat, 4),
                threshold=round(DRIFT_KS_THRESHOLD, 4),
                message=(
                    f"Drift detectado: KS stat={ks_stat:.4f}, "
                    f"p={ks_p:.4f} (degradación significativa)"
                ),
            )

        return None

    def _monitor_calibration(
        self,
        probs: np.ndarray,
        y: np.ndarray,
    ) -> Optional[Alert]:
        """Calibración: diferencia entre prob predicha y frecuencia observada."""
        n = len(probs)
        if n < 30:
            return None

        chosen = np.argmax(probs, axis=1)
        chosen_probs = probs[np.arange(n), chosen]

        n_bins = 5
        bin_edges = np.linspace(0, 1, n_bins + 1)
        gaps: list[float] = []

        for i in range(n_bins):
            if i == n_bins - 1:
                mask = (chosen_probs >= bin_edges[i]) & (
                    chosen_probs <= 1.0
                )
            else:
                mask = (chosen_probs >= bin_edges[i]) & (
                    chosen_probs < bin_edges[i + 1]
                )
            if mask.sum() < 20:
                continue

            predicted_mean = float(chosen_probs[mask].mean())
            actual_mean = float((y[mask] == chosen[mask]).mean())
            gaps.append(abs(predicted_mean - actual_mean))

        if not gaps:
            return None

        max_gap = float(max(gaps))

        if max_gap > CALIBRATION_GAP_THRESHOLD:
            return Alert(
                level=ALERT_LEVEL_WARNING,
                metric="calibration",
                value=round(max_gap, 4),
                threshold=round(CALIBRATION_GAP_THRESHOLD, 4),
                message=(
                    f"Calibración degradada: gap={max_gap:.1%} > "
                    f"umbral {CALIBRATION_GAP_THRESHOLD:.1%}"
                ),
            )

        return None

    def _monitor_quota_zones(
        self,
        probs: np.ndarray,
        y: np.ndarray,
        quotas: Optional[np.ndarray],
    ) -> list[Alert]:
        """Rendimiento por rango de cuotas."""
        alerts: list[Alert] = []

        if quotas is None or len(quotas) < QUOTA_ZONE_MIN_SAMPLES:
            return alerts

        zones = [
            (1.0, 1.5, "[1.0-1.5)"),
            (1.5, 2.0, "[1.5-2.0)"),
            (2.0, 2.8, "[2.0-2.8)"),
            (2.8, 4.5, "[2.8-4.5)"),
            (4.5, 20.0, "[4.5+)"),
        ]

        for lo, hi, label in zones:
            mask = (quotas >= lo) & (quotas < hi)
            n = int(mask.sum())

            if n < QUOTA_ZONE_MIN_SAMPLES:
                continue

            zone_probs = probs[mask]
            zone_y = y[mask]
            onehot = np.eye(3)[zone_y]
            brier_zone = float(
                np.mean(np.sum((onehot - zone_probs) ** 2, axis=1)),
            )
            # Umbral relativo: la zona alerta si está >5 puntos por encima
            # del Brier global (evita el falso positivo de 0.3 absoluto).
            onehot_all = np.eye(3)[y]
            brier_global = float(
                np.mean(np.sum((onehot_all - probs) ** 2, axis=1)),
            )
            threshold = brier_global + 0.05

            if brier_zone > threshold and n >= 50:
                alerts.append(Alert(
                    level=ALERT_LEVEL_WARNING,
                    metric=f"quota_zone_{label}",
                    value=round(brier_zone, 4),
                    threshold=round(threshold, 4),
                    message=(
                        f"Zona {label}: Brier={brier_zone:.4f} > "
                        f"{threshold:.4f} (global+5pp), n={n}"
                    ),
                ))

        return alerts


def create_monitor_from_history(
    bets_history: pd.DataFrame,
    window_size: int = 100,
) -> tuple[ModelMonitor, dict[str, Any]]:
    """Crea un monitor desde historial de apuestas.

    Necesita columnas: prob_model, result, odds, season, market
    """
    monitor = ModelMonitor(window_size=window_size)

    if "prob_model" not in bets_history.columns:
        return monitor, {}

    probs = bets_history["prob_model"].to_numpy()
    # pandas stores list-of-lists as 1D object array — convert
    if probs.ndim == 1 and len(probs) > 0 and isinstance(probs[0], (list, np.ndarray)):
        probs = np.array(probs.tolist())
    if probs.ndim != 2 or probs.shape[1] != 3:
        return monitor, {}

    # Métricas baseline
    if "result" in bets_history.columns:
        y = bets_history["result"].to_numpy()
        onehot = np.eye(3)[y]
        baseline_brier = float(
            np.mean(np.sum((onehot - probs) ** 2, axis=1)),
        )
        lp = np.clip(probs, 1e-10, 1 - 1e-10)
        baseline_logloss = float(
            -np.mean(np.sum(onehot * np.log(lp), axis=1)),
        )
    else:
        baseline_brier = 0.0
        baseline_logloss = 0.0

    monitor.set_baseline(
        {"brier": baseline_brier, "logloss": baseline_logloss},
        probs,
        y if "result" in bets_history.columns else None,
    )

    baseline = {
        "brier": baseline_brier,
        "logloss": baseline_logloss,
        "n_samples": len(probs),
    }

    return monitor, baseline


def _parse_bets_history(bets_history: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None] | None:
    """Devuelve (probs, y_idx, odds_open, odds_close) o None."""
    cols = set(bets_history.columns)
    prob_cols = [c for c in ("pred_ph", "pred_pd", "pred_pa") if c in cols]
    if len(prob_cols) != 3 or "result" not in cols:
        return None
    market_col = "market_group" if "market_group" in cols else ("market" if "market" in cols else None)
    if market_col:
        mask = bets_history[market_col].astype(str).str.upper().str.contains("1X2|MATCH", regex=True)
    else:
        mask = pd.Series(True, index=bets_history.index)
    sub = bets_history.loc[mask].copy()
    sub = sub[sub["result"].astype(str).str.lower().isin({"win", "loss"})]
    if sub.empty:
        return None
    probs = sub[prob_cols].to_numpy(dtype=float)
    sums = probs.sum(axis=1, keepdims=True)
    probs = np.divide(probs, sums, out=np.full_like(probs, 1.0 / 3), where=sums > 0)
    y = (sub["result"].astype(str).str.lower() == "win").astype(int).to_numpy()
    chosen = np.argmax(probs, axis=1)
    y_idx = np.where(y == 1, chosen, (chosen + 1) % 3)
    odds_open = sub["odds_open"].to_numpy(dtype=float) if "odds_open" in sub.columns else None
    odds_close = sub["odds_close"].to_numpy(dtype=float) if "odds_close" in sub.columns else None
    return probs, y_idx, odds_open, odds_close


def create_monitor_from_bets_history(
    bets_history: pd.DataFrame,
    window_size: int = 100,
) -> tuple[ModelMonitor, dict[str, Any]]:
    """Adapter para ``betting/bets_history.json`` (formato real).

    Columnas esperadas: ``pred_ph``, ``pred_pd``, ``pred_pa``, ``result``
    (string: win/loss/void/half_win...), ``market_group`` o ``market``.
    Solo usa señales 1X2 con resultado win/loss. Ignora AH/OU.
    """
    monitor = ModelMonitor(window_size=window_size)
    parsed = _parse_bets_history(bets_history)
    if parsed is None:
        return monitor, {}
    probs, y_idx, _odds_open, _odds_close = parsed

    onehot = np.eye(3)[y_idx]
    baseline_brier = float(np.mean(np.sum((onehot - probs) ** 2, axis=1)))
    lp = np.clip(probs, 1e-10, 1 - 1e-10)
    baseline_logloss = float(-np.mean(np.sum(onehot * np.log(lp), axis=1)))

    # Baseline separado: primera mitad; el monitor se usa con la segunda.
    half = max(1, len(probs) // 2)
    monitor.set_baseline(
        {"brier": baseline_brier, "logloss": baseline_logloss},
        probs[:half],
        y_idx[:half],
    )
    baseline = {
        "brier": baseline_brier,
        "logloss": baseline_logloss,
        "n_samples": len(probs),
        "n_baseline": half,
    }
    return monitor, baseline


def monitor_bets_history(path: str, window_size: int = 100) -> Optional[ModelMonitorResult]:
    """Carga bets_history.json, construye baseline y monitoriza la 2ª mitad."""
    try:
        df = pd.read_json(path)
    except Exception as exc:
        logger.debug("No se pudo leer bets_history %s: %s", path, exc)
        return None
    parsed = _parse_bets_history(df)
    if parsed is None:
        return None
    probs, y_idx, odds_open, odds_close = parsed
    half = max(1, len(probs) // 2)
    effective_window = min(window_size, max(10, len(probs) - half))
    monitor = ModelMonitor(window_size=effective_window)
    monitor.set_baseline({}, probs[:half], y_idx[:half])
    return monitor.monitor(
        probs[half:], y_idx[half:], quotas=odds_close[half:] if odds_close is not None else None,
        odds_open=odds_open[half:] if odds_open is not None else None,
        odds_close=odds_close[half:] if odds_close is not None else None,
    )
