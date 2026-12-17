"""
Monitor de drift del modelo — detección automática de degradación.

PROBLEMA QUE RESUELVE:
  El modelo se entrena con datos históricos. Con el tiempo, el mercado de fútbol
  cambia (nuevos entrenadores, reglas, estilos de juego) y el modelo pierde
  precisión. Sin detección automática, el sistema sigue apostando con un modelo
  degradado silenciosamente.

MÉTRICAS MONITORIZADAS:
  1. Brier Score OOF vs baseline     → calibración general
  2. Brier por segmento de cuota     → detecta si el modelo pierde precisión
                                       en rangos específicos (favoritos vs underdogs)
  3. Yield por ventana temporal      → rendimiento de los últimos N partidos
  4. Tasa de señales (bet rate)      → si cambia mucho, el modelo estima edge
                                       de forma diferente al entrenamiento

UMBRALES (empiricamente calibrados para LaLiga):
  BRIER_CRITICAL:     +0.010  → reentrenar inmediatamente
  BRIER_WARNING:      +0.005  → vigilar, considerar update
  YIELD_WINDOW:       -0.05   → yield negativo en última ventana → alerta
  BET_RATE_CHANGE:    ±0.15   → cambio de >15% en tasa de señales → revisar

INTEGRACIÓN:
  - `make audit`  → llama check_drift() y guarda snapshot en drift_history.json
  - `make update` → llama check_drift() antes y después del update
  - Salida al terminal con código de color (✅/⚠️/🔴)
  - Exit code 2 si hay drift crítico (permite `make audit && make train`)

USO:
  from inversion.monitoring.drift import DriftMonitor

  monitor = DriftMonitor()
  report  = monitor.check(brier_new=0.218, brier_baseline=0.201, bets_df=bets_df)
  print(report.summary())
  if report.is_critical:
      sys.exit(2)
"""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Any
import pandas as pd

from inversion.betting.oos_zones import OOS_ZONES, format_oos_zones, in_oos_zone
from inversion.monitoring.adaptive import adaptive_delta
from inversion.utils.paths import REPORTS_DIR as _REPORTS
from inversion.utils.report_integrity import (
    append_jsonl,
    read_json_history,
    seal_entry,
    write_json_history,
)

logger = logging.getLogger(__name__)

# ── Umbrales ──────────────────────────────────────────────────────────────────
BRIER_CRITICAL:      float = 0.010   # degradación absoluta → reentrenar YA
BRIER_WARNING:       float = 0.005   # degradación → vigilar, considerar update
YIELD_WINDOW_ALERT:  float = -0.05   # yield negativo en última ventana
YIELD_WINDOW_SIZE:   int   = 50      # últimas N apuestas para yield reciente
BET_RATE_CHANGE_THR: float = 0.15    # cambio relativo en tasa de señales

# Umbrales por liga (v0.5.22): ligas donde beats_global=False tienen umbrales
# más sensibles — cualquier degradación adicional es crítica.
_BRIER_CRITICAL_BY_LEAGUE: dict[str, float] = {
    "seriea":       0.010,
    "premier":      0.010,
    "laliga":       0.010,
    "bundesliga2":  0.008,
    "bundesliga":   0.004,   # beats=False → degradación de 4 puntos ya es crítica
    "ligue1":       0.003,   # beats=False
    "laliga2":      0.003,   # beats=False
    "championship": 0.004,   # beats=False
}
_BRIER_WARNING_BY_LEAGUE: dict[str, float] = {
    "seriea":       0.005,
    "premier":      0.005,
    "laliga":       0.005,
    "bundesliga2":  0.004,
    "bundesliga":   0.002,
    "ligue1":       0.002,
    "laliga2":      0.002,
    "championship": 0.002,
}

def get_drift_thresholds(sector: str = "") -> tuple[float, float]:
    """Devuelve (critical, warning) thresholds para la liga dada."""
    lg = sector.lower()
    return (
        _BRIER_CRITICAL_BY_LEAGUE.get(lg, BRIER_CRITICAL),
        _BRIER_WARNING_BY_LEAGUE.get(lg, BRIER_WARNING),
    )

# ── Detector de persistencia del edge por zona ────────────────────────────────
# Si el yield rolling de las últimas N apuestas en una zona cae por debajo
# de EDGE_PERSISTENCE_ALERT, la zona se desactiva automáticamente.
EDGE_PERSISTENCE_WINDOW: int   = 50    # apuestas recientes por zona
EDGE_PERSISTENCE_ALERT:  float = -0.05 # yield rolling mínimo tolerable
EDGE_PERSISTENCE_PVALUE: float = 0.10  # umbral de significancia estadística


def _odds_column(df: pd.DataFrame) -> Optional[str]:
    """Columna de cuota de un DataFrame de apuestas.

    El audit emite la columna ``odd`` (edgebet/cli/audit.py, backtest del
    audit); el resto del pipeline usa ``odds``. DRIFT-001: sin esta
    normalización, ``_compute_oos_zone_yield`` y
    ``_check_edge_zone_persistence`` devolvían None/[] con el bdf del audit
    (señales OOS muertas).
    """
    if "odds" in df.columns:
        return "odds"
    if "odd" in df.columns:
        return "odd"
    return None

# Rutas ABSOLUTAS: el comentario anterior decía "relativa a la raíz del proyecto"
# y era falso — `Path("reports/x")` es relativa al CWD y escribe donde estés parado.
DRIFT_HISTORY_PATH  = _REPORTS / "drift_history.json"
SIGNALS_LOG_PATH    = _REPORTS / "signals_log.jsonl"

# ISSUE-032: informes de producción versionados y auditables. Cada entrada
# nueva lleva schema_version + checksum SHA256 de su contenido canónico.
DRIFT_HISTORY_SCHEMA_VERSION = 1
SIGNALS_LOG_SCHEMA_VERSION = 1


# ── Dataclasses ───────────────────────────────────────────────────────────────

@dataclass
class DriftSignal:
    """Una señal individual de drift con su nivel de severidad."""
    metric:      str
    value:       float
    threshold:   float
    severity:    str    # "ok" | "warning" | "critical"
    message:     str
    action:      str


@dataclass
class EdgeZoneStatus:
    """Estado de persistencia del edge en una zona de cuotas."""
    zone:           tuple[float, float]
    n_bets:         int
    yield_rolling:  Optional[float]
    p_value:        Optional[float]
    is_active:      bool      # False = zona desactivada automáticamente
    reason:         str


@dataclass
class DriftReport:
    """Informe completo de drift para un punto temporal."""
    timestamp:       str
    is_ok:           bool
    is_warning:      bool
    is_critical:     bool
    signals:         list[DriftSignal]
    brier_new:       Optional[float]
    brier_baseline:  Optional[float]
    brier_delta:     Optional[float]
    brier_market:    Optional[float]
    yield_recent:    Optional[float]
    yield_oos_zone:  Optional[float]
    n_bets_oos_zone: int
    n_bets_recent:   int
    edge_zones:      list[EdgeZoneStatus] = field(default_factory=list)
    context:         dict[str, Any] = field(default_factory=dict)

    def summary(self) -> str:
        """Reporte formateado para consola."""
        lines = [
            "",
            "═" * 65,
            "  MONITOR DE DRIFT — SALUD DEL MODELO",
            "═" * 65,
        ]

        if self.brier_new is not None and self.brier_baseline is not None:
            delta_str = f"{self.brier_delta:+.5f}" if self.brier_delta else "N/A"
            flag = "✅" if not self.is_warning else ("⚠️ " if not self.is_critical else "🔴")
            lines.append(
                f"  {flag} Brier actual:   {self.brier_new:.5f}  "
                f"(baseline: {self.brier_baseline:.5f},  Δ={delta_str})"
            )

        if self.yield_recent is not None:
            flag = "✅" if self.yield_recent > 0 else ("⚠️ " if self.yield_recent > YIELD_WINDOW_ALERT else "🔴")
            lines.append(
                f"  {flag} Yield reciente: {self.yield_recent*100:+.2f}%  "
                f"(últimas {self.n_bets_recent} apuestas)"
            )

        lines.append("")
        lines.append("  SEÑALES:")

        if not self.signals:
            lines.append("  ✅  Sin señales de drift — modelo estable.")
        else:
            for s in self.signals:
                icon = {"ok": "✅", "warning": "⚠️ ", "critical": "🔴"}.get(s.severity, "❓")
                lines.append(f"  {icon} {s.metric}: {s.message}")
                if s.severity != "ok":
                    lines.append(f"      → {s.action}")

        # Estado de persistencia por zona
        if self.edge_zones:
            lines.append("")
            lines.append("  PERSISTENCIA DEL EDGE POR ZONA:")
            for ez in self.edge_zones:
                lo, hi = ez.zone
                icon = "✅" if ez.is_active else "🔴"
                y_str = f"{ez.yield_rolling*100:+.1f}%" if ez.yield_rolling is not None else "N/A"
                p_str = f"p={ez.p_value:.3f}" if ez.p_value is not None else ""
                lines.append(
                    f"  {icon} [{lo:.1f},{hi:.1f})  n={ez.n_bets:3d}  "
                    f"yield_rolling={y_str}  {p_str}  {'ACTIVA' if ez.is_active else 'DESACTIVADA'}"
                )
                if not ez.is_active:
                    lines.append(f"      → {ez.reason}")

        lines.append("")
        if self.is_critical:
            lines += [
                "  🔴 ACCIÓN REQUERIDA: degradación crítica detectada.",
                "     Ejecuta:  make train    (reentrenamiento completo)",
                "     O prueba: make update   (reentrenamiento incremental)",
            ]
        elif self.is_warning:
            lines += [
                "  ⚠️  ATENCIÓN: ligera degradación. Monitorizar.",
                "     Ejecuta:  make update   (reentrenamiento incremental)",
                "     O espera más datos y reevalúa en la próxima auditoría.",
            ]
        else:
            lines.append("  ✅  Modelo estable. Sin acción requerida.")

        lines.append("═" * 65)
        return "\n".join(lines)

    def exit_code(self) -> int:
        """0 = ok, 1 = warning, 2 = critical."""
        if self.is_critical:
            return 2
        if self.is_warning:
            return 1
        return 0


# ── Monitor principal ─────────────────────────────────────────────────────────

class DriftMonitor:
    """
    Monitor central de drift del modelo.

    Mantiene un historial de snapshots en reports/drift_history.json
    para detectar tendencias de degradación a lo largo del tiempo.
    """

    def __init__(self, history_path: Path | None = None, sector: str = "") -> None:
        # `None` y no `DRIFT_HISTORY_PATH` como default: un default se evalúa al
        # IMPORTAR, así que quedaba clavado y la constante del módulo dejaba de
        # ser la fuente de verdad (los tests la redirigían y este __init__ seguía
        # escribiendo en el reports/ real). Con late-binding se resuelve al llamar.
        if history_path is None:
            history_path = DRIFT_HISTORY_PATH
        # Use per-sector history file to avoid trend contamination across sectors
        if sector and history_path == DRIFT_HISTORY_PATH:
            history_path = DRIFT_HISTORY_PATH.parent / f"drift_history_{sector.lower()}.json"
        self.history_path = history_path
        self._sector = sector
        self._history: list[dict[str, Any]] = self._load_history()

    # ── API pública ───────────────────────────────────────────────────────────

    def check(
        self,
        brier_new:      Optional[float] = None,
        brier_baseline: Optional[float] = None,
        brier_market:   Optional[float] = None,
        bets_df:        Optional[pd.DataFrame] = None,
        bet_rate_new:   Optional[float] = None,
        bet_rate_baseline: Optional[float] = None,
        clv_metrics:    Optional[dict[str, Any]] = None,
        context:        Optional[dict[str, Any]] = None,
        save_snapshot:  bool = True,
        n_new:          Optional[int] = None,
        brier_std:      Optional[float] = None,
    ) -> DriftReport:
        """
        Ejecuta todas las comprobaciones de drift y devuelve un DriftReport.

        Parameters
        ----------
        brier_new:          Brier Score actual del modelo en datos recientes
        brier_baseline:     Brier Score del modelo en entrenamiento (meta.json)
        bets_df:            DataFrame de apuestas para yield reciente
        bet_rate_new:       Fracción de partidos con señal actualmente
        bet_rate_baseline:  Fracción de partidos con señal al entrenar
        clv_metrics:        Métricas de Closing Line Value (dict emitido por
                            edgebet.betting.clv: clv_mean, significance.p_value,
                            n_bets_with_clv). DRIFT-001: si el CLV está presente
                            pero NO es significativamente positivo (clv_mean>0
                            y p<0.05), un yield muy negativo (< -0.10) se
                            degrada a WARNING — el yield mide la selección del
                            audit, no una degradación del modelo cuando no hay
                            edge demostrable. Si es None (monitor sin datos de
                            CLV), se conserva el comportamiento histórico
                            (CRÍTICO permitido) para no debilitar la señal
                            cuando faltan datos.
        context:            Metadatos extra (temporada, n_partidos, etc.)
        save_snapshot:      Si True, guarda el snapshot en drift_history.json
        n_new:              Partidos de la ventana evaluada. Si se pasa junto a
                            ``brier_std``, el umbral se ensancha con
                            ``max(umbral_liga, 2·σ/√n)`` (ISSUE-030).
        brier_std:          Desviación típica del Brier por partido en el
                            baseline. Sin ambos, se usan los umbrales fijos.
        """
        signals: list[DriftSignal] = []

        # 1. Brier Score
        brier_delta = None
        if brier_new is not None and brier_baseline is not None:
            brier_delta = brier_new - brier_baseline
            _sector_ctx = (context or {}).get("sector", (context or {}).get("sector", ""))
            signals.append(self._check_brier(
                brier_new, brier_baseline, brier_delta,
                sector=_sector_ctx, n_new=n_new, brier_std=brier_std,
            ))

        # 2. Yield reciente
        yield_recent = None
        n_recent     = 0
        if bets_df is not None and not bets_df.empty:
            yield_recent, n_recent = self._compute_recent_yield(bets_df)
            if yield_recent is not None:
                signals.append(self._check_yield(yield_recent, n_recent, clv_metrics=clv_metrics))

        # 3. Brier vs mercado
        if brier_new is not None and brier_market is not None:
            signals.append(self._check_brier_vs_market(brier_new, brier_market))

        # 4. Yield OOS zones
        yield_oos, n_oos = None, 0
        if bets_df is not None and not bets_df.empty:
            yield_oos, n_oos = self._compute_oos_zone_yield(bets_df)
            if yield_oos is not None and n_oos >= 10:
                signals.append(self._check_oos_yield(yield_oos, n_oos, clv_metrics=clv_metrics))

        # 5. Tasa de señales
        if bet_rate_new is not None and bet_rate_baseline is not None:
            signals.append(self._check_bet_rate(bet_rate_new, bet_rate_baseline))

        # 6. Persistencia del edge por zona (detector walk-forward)
        edge_zones: list[EdgeZoneStatus] = []
        if bets_df is not None and not bets_df.empty:
            edge_zones = self._check_edge_zone_persistence(bets_df)
            # Si alguna zona se desactiva, añadir warning
            inactive = [ez for ez in edge_zones if not ez.is_active]
            for ez in inactive:
                lo, hi = ez.zone
                signals.append(DriftSignal(
                    metric    = f"Persistencia zona [{lo:.1f},{hi:.1f})",
                    value     = ez.yield_rolling if ez.yield_rolling is not None else 0.0,
                    threshold = EDGE_PERSISTENCE_ALERT,
                    severity  = "warning",
                    message   = ez.reason,
                    action    = (
                        f"Desactivar zona [{lo:.1f},{hi:.1f}) en ev_calculator.OOS_ZONES "
                        "hasta que el yield rolling recupere > -5% en >= 50 apuestas."
                    ),
                ))

        # 7. Tendencia Brier en snapshots recientes (requiere historial)
        trend_signal = self._detect_trend()
        if trend_signal is not None:
            signals.append(trend_signal)

        # Severidad global
        severities   = {s.severity for s in signals}
        is_critical  = "critical" in severities
        is_warning   = "warning"  in severities and not is_critical
        is_ok        = not is_critical and not is_warning

        report = DriftReport(
            timestamp       = datetime.now(timezone.utc).isoformat(),
            is_ok           = is_ok,
            is_warning      = is_warning,
            is_critical     = is_critical,
            signals         = signals,
            brier_new       = brier_new,
            brier_baseline  = brier_baseline,
            brier_delta     = brier_delta,
            brier_market    = brier_market,
            yield_recent    = yield_recent,
            yield_oos_zone  = yield_oos,
            n_bets_oos_zone = n_oos,
            n_bets_recent   = n_recent,
            edge_zones      = edge_zones,
            context         = {**(context or {}), **self._clv_context(clv_metrics)},
        )

        if save_snapshot:
            self._save_snapshot(report)
            self._append_signals_log(report)

        return report

    def load_last_baseline(self, model_name: str = "edgebet_model_clean") -> dict[str, Any]:
        """
        Carga el Brier baseline del meta.json del modelo especificado.
        Devuelve dict con brier_baseline y otros metadatos.
        """
        from ..utils.paths import MODELS_DIR
        # Intentar meta.json del modelo específico, luego fallback al legacy
        candidates = [
            MODELS_DIR / f"{model_name}_meta.json",
            MODELS_DIR / "edgebet_model_clean_meta.json",
            MODELS_DIR / "edgebet_model_meta.json",
        ]
        for meta_path in candidates:
            if not meta_path.exists():
                continue
            try:
                meta = json.loads(meta_path.read_text())
                cv   = meta.get("cv_scores", {})
                return {
                    "brier_baseline":    cv.get("brier_cal") or cv.get("brier_score_calibrated"),
                    "rho":               meta.get("rho"),
                    "n_features":        cv.get("n_features"),
                    "trained_seasons":   meta.get("trained_seasons", []),
                    "model_name":        model_name,
                }
            except Exception as e:
                logger.warning("No se pudo cargar %s: %s", meta_path, e)
        return {}

    def trend_summary(self, last_n: int = 5) -> str:
        """Resumen de tendencia histórica del Brier Score."""
        if not self._history:
            return "Sin historial previo."
        recent = [
            h for h in self._history[-last_n:]
            if h.get("brier_new") is not None
        ]
        # Extra filter: if sector is set, only include same-sector entries
        if self._sector:
            _lg_recent = [
                h for h in recent
                if (h.get("context") or {}).get("sector", self._sector) == self._sector
            ]
            if _lg_recent:
                recent = _lg_recent
        if not recent:
            return "Sin datos de Brier en el historial."
        briers = [h["brier_new"] for h in recent]
        trend  = briers[-1] - briers[0] if len(briers) > 1 else 0.0
        direction = "↑ empeorando" if trend > 0.002 else ("↓ mejorando" if trend < -0.002 else "→ estable")
        lines = ["  Tendencia Brier (últimas auditorías):"]
        for h in recent:
            ts_short = h["timestamp"][:10]
            lines.append(f"    {ts_short}  {h['brier_new']:.5f}")
        lines.append(f"  Tendencia: {direction}  (Δ={trend:+.5f})")
        return "\n".join(lines)

    # ── Checks internos ───────────────────────────────────────────────────────

    def _check_brier(
        self, brier_new: float, brier_baseline: float, delta: float,
        sector: str = "",
        n_new: Optional[int] = None,
        brier_std: Optional[float] = None,
    ) -> DriftSignal:
        _crit, _warn = get_drift_thresholds(sector)
        crit = adaptive_delta(_crit, brier_std, n_new)
        warn = adaptive_delta(_warn, brier_std, n_new)
        # El warning nunca puede quedar por encima del crítico.
        warn = min(warn, crit)
        adaptive_note = (
            f" [adaptado a n={n_new}: σ={brier_std:.3f} → Δ={crit:.4f}]"
            if n_new is not None and brier_std is not None and crit > _crit
            else ""
        )
        if delta >= crit:
            return DriftSignal(
                metric    = "Brier Score",
                value     = brier_new,
                threshold = brier_baseline + crit,
                severity  = "critical",
                message   = (
                    f"degradación crítica: {brier_new:.5f} vs baseline {brier_baseline:.5f} "
                    f"(Δ={delta:+.5f} ≥ {crit:.4f})"
                    + (f" [umbral reducido para {sector} (beats=False)]" if _crit < BRIER_CRITICAL else "")
                    + adaptive_note
                ),
                action    = "make train  — reentrenamiento completo desde cero.",
            )
        elif delta >= warn:
            return DriftSignal(
                metric    = "Brier Score",
                value     = brier_new,
                threshold = brier_baseline + warn,
                severity  = "warning",
                message   = (
                    f"degradación leve: {brier_new:.5f} vs baseline {brier_baseline:.5f} "
                    f"(Δ={delta:+.5f} ≥ {warn:.4f})"
                    + adaptive_note
                ),
                action    = "make update  — reentrenamiento incremental.",
            )
        else:
            return DriftSignal(
                metric    = "Brier Score",
                value     = brier_new,
                threshold = brier_baseline + warn,
                severity  = "ok",
                message   = f"estable: {brier_new:.5f} (Δ={delta:+.5f})" + adaptive_note,
                action    = "",
            )

    def _check_yield(
        self, yield_recent: float, n_bets: int,
        clv_metrics: Optional[dict[str, Any]] = None,
    ) -> DriftSignal:
        if n_bets < 20:
            return DriftSignal(
                metric    = "Yield reciente",
                value     = yield_recent,
                threshold = YIELD_WINDOW_ALERT,
                severity  = "ok",
                message   = f"{yield_recent*100:+.2f}% (solo {n_bets} apuestas, muestra pequeña)",
                action    = "",
            )
        if yield_recent < YIELD_WINDOW_ALERT:
            critical = yield_recent < YIELD_WINDOW_ALERT * 2
            if critical and self._clv_supports_edge(clv_metrics) is False:
                # DRIFT-001: yield < -10% SIN CLV positivo significativo → la
                # señal mide la selección del audit (que puede ser perdedora por
                # diseño tras AUDIT-001), no una degradación reciente del modelo.
                # El CRÍTICO queda reservado a degradación demostrable (CLV real).
                return DriftSignal(
                    metric    = "Yield reciente",
                    value     = yield_recent,
                    threshold = YIELD_WINDOW_ALERT,
                    severity  = "warning",
                    message   = (
                        f"{yield_recent*100:+.2f}% en últimas {n_bets} apuestas "
                        f"(umbral: {YIELD_WINDOW_ALERT*100:.0f}%) — yield negativo "
                        "sin soporte de CLV → posible artefacto de selección, "
                        "no degradación confirmada; monitorizar"
                    ),
                    action    = "Monitorizar. Si persiste, ejecutar make update.",
                )
            return DriftSignal(
                metric    = "Yield reciente",
                value     = yield_recent,
                threshold = YIELD_WINDOW_ALERT,
                severity  = "critical" if critical else "warning",
                message   = (
                    f"{yield_recent*100:+.2f}% en últimas {n_bets} apuestas "
                    f"(umbral: {YIELD_WINDOW_ALERT*100:.0f}%)"
                ),
                action    = (
                    "make train  — el rendimiento reciente es muy negativo."
                    if critical
                    else "Monitorizar. Si persiste, ejecutar make update."
                ),
            )
        return DriftSignal(
            metric    = "Yield reciente",
            value     = yield_recent,
            threshold = YIELD_WINDOW_ALERT,
            severity  = "ok",
            message   = f"{yield_recent*100:+.2f}% en últimas {n_bets} apuestas",
            action    = "",
        )

    @staticmethod
    def _clv_supports_edge(clv_metrics: Optional[dict[str, Any]]) -> Optional[bool]:
        """¿El CLV respalda un CRÍTICO por yield muy negativo?

        Devuelve:
          True  → CLV significativamente positivo (clv_mean > 0 y p < 0.05):
                  hay edge demostrable; un yield < -10% es degradación real.
          False → hay métricas CLV pero NO soportan edge (clv_mean <= 0 o
                  p >= 0.05): el yield negativo es probable artefacto de
                  selección, no degradación confirmada.
          None  → sin métricas CLV (o sin observaciones válidas): se conserva
                  el comportamiento histórico (el CRÍTICO por yield sigue
                  permitido) para no debilitar la señal cuando faltan datos.
        """
        if not clv_metrics:
            return None
        if not clv_metrics.get("clv_available", False):
            return None
        if clv_metrics.get("n_bets_with_clv") in (None, 0):
            return None
        clv_mean = clv_metrics.get("clv_mean")
        p_value  = (clv_metrics.get("significance") or {}).get("p_value")
        if clv_mean is None or p_value is None:
            return None
        return bool(clv_mean > 0 and p_value < 0.05)

    @staticmethod
    def _clv_context(clv_metrics: Optional[dict[str, Any]]) -> dict[str, Any]:
        """Resumen compacto del CLV para el snapshot (decisión documentada)."""
        if not clv_metrics:
            return {}
        sig = clv_metrics.get("significance") or {}
        return {
            "clv": {
                "clv_mean":       clv_metrics.get("clv_mean"),
                "clv_pvalue":     sig.get("p_value"),
                "n_bets_with_clv": clv_metrics.get("n_bets_with_clv"),
            }
        }

    def _check_bet_rate(self, rate_new: float, rate_baseline: float) -> DriftSignal:
        change = abs(rate_new - rate_baseline) / (rate_baseline + 1e-9)
        if change > BET_RATE_CHANGE_THR:
            direction = "aumentó" if rate_new > rate_baseline else "bajó"
            return DriftSignal(
                metric    = "Tasa de señales",
                value     = rate_new,
                threshold = rate_baseline * (1 + BET_RATE_CHANGE_THR),
                severity  = "warning",
                message   = (
                    f"{direction} {change*100:.0f}%: "
                    f"actual={rate_new:.1%}  baseline={rate_baseline:.1%}"
                ),
                action    = (
                    "Revisar MIN_EDGE. El mercado puede haberse ajustado "
                    "o el modelo estima edge de forma diferente."
                ),
            )
        return DriftSignal(
            metric    = "Tasa de señales",
            value     = rate_new,
            threshold = rate_baseline * (1 + BET_RATE_CHANGE_THR),
            severity  = "ok",
            message   = f"estable: {rate_new:.1%} (baseline: {rate_baseline:.1%})",
            action    = "",
        )

    def _check_brier_vs_market(self, brier_new: float, brier_market: float) -> DriftSignal:
        delta = brier_new - brier_market
        if delta >= 0.010:
            return DriftSignal(
                metric="Brier vs Mercado", value=brier_new, threshold=brier_market,
                severity="warning",
                message=(
                    f"modelo ({brier_new:.5f}) peor que mercado ({brier_market:.5f}, "
                    f"delta={delta:+.5f}). Edge probablemente estructural."
                ),
                action="Aplicar filtro OOS ([1.0-1.5) y [2.0-2.5)). No bajar MIN_EDGE de 7%%.",
            )
        return DriftSignal(
            metric="Brier vs Mercado", value=brier_new, threshold=brier_market,
            severity="ok",
            message=f"modelo {'mejor' if delta<0 else 'similar'} al mercado (delta={delta:+.5f})",
            action="",
        )

    def _check_oos_yield(
        self, yield_oos: float, n_bets: int,
        clv_metrics: Optional[dict[str, Any]] = None,
    ) -> DriftSignal:
        if yield_oos < -0.10:
            severity, action = "critical", "make train — yield negativo en zonas OOS."
            clv_cap = self._clv_supports_edge(clv_metrics) is False
            if clv_cap:
                # DRIFT-001: mismo criterio que _check_yield — sin CLV positivo
                # significativo, el yield negativo de zonas OOS es artefacto de
                # selección (la zona OOS mide el backtest del audit), no
                # degradación confirmada del modelo.
                severity, action = "warning", "make update — monitorizar yield OOS."
            message = (
                f"{yield_oos*100:+.2f}% en zonas {format_oos_zones()} (n={n_bets})"
                + (" — yield negativo sin soporte de CLV → posible artefacto de "
                   "selección, no degradación confirmada; monitorizar" if clv_cap else "")
            )
        elif yield_oos < -0.05:
            severity, action = "warning", "make update — monitorizar yield OOS."
            message = f"{yield_oos*100:+.2f}% en zonas {format_oos_zones()} (n={n_bets})"
        else:
            severity, action = "ok", ""
            message = f"{yield_oos*100:+.2f}% en zonas {format_oos_zones()} (n={n_bets})"
        return DriftSignal(
            metric="Yield OOS", value=yield_oos, threshold=-0.05, severity=severity,
            message=message,
            action=action,
        )

    @staticmethod
    def _compute_oos_zone_yield(bets_df: pd.DataFrame) -> tuple[Any, ...]:
        odds_col = _odds_column(bets_df)
        if odds_col is None or not all(c in bets_df.columns for c in ["pnl", "stake"]):
            return None, 0
        odds = bets_df[odds_col]
        mask = odds.map(in_oos_zone)
        sub = bets_df[mask]
        if len(sub) < 5:
            return None, 0
        ts = float(sub["stake"].sum())
        return (float(sub["pnl"].sum())/ts if ts>0 else None), len(sub)

    def _check_edge_zone_persistence(
        self, bets_df: pd.DataFrame
    ) -> list[EdgeZoneStatus]:
        """
        Evalúa si el edge sigue siendo persistente en cada zona OOS.

        Para cada zona en OOS_ZONES:
        1. Filtra las últimas EDGE_PERSISTENCE_WINDOW apuestas de esa zona.
        2. Calcula el yield rolling.
        3. Realiza un t-test de una cola (H0: yield <= 0) para detectar si
           el yield es significativamente negativo.
        4. Desactiva la zona si yield < EDGE_PERSISTENCE_ALERT Y p > EDGE_PERSISTENCE_PVALUE.

        Retorna lista de EdgeZoneStatus, una por zona.
        """
        from scipy import stats as _stats

        results: list[EdgeZoneStatus] = []

        odds_col = _odds_column(bets_df)
        if odds_col is None or not all(c in bets_df.columns for c in ["pnl", "stake"]):
            return results

        df_sorted = bets_df.sort_values("date") if "date" in bets_df.columns else bets_df

        for zone in OOS_ZONES:
            lo, hi = zone
            mask = (df_sorted[odds_col] >= lo) & (df_sorted[odds_col] < hi)
            zone_df = df_sorted[mask].tail(EDGE_PERSISTENCE_WINDOW)
            n = len(zone_df)

            if n < 10:
                results.append(EdgeZoneStatus(
                    zone=zone, n_bets=n, yield_rolling=None,
                    p_value=None, is_active=True,
                    reason=f"Muestra insuficiente (n={n} < 10) — zona activa por defecto.",
                ))
                continue

            total_stake = float(zone_df["stake"].sum())
            if total_stake <= 0:
                results.append(EdgeZoneStatus(
                    zone=zone, n_bets=n, yield_rolling=None,
                    p_value=None, is_active=True,
                    reason="Stake total = 0 — zona activa por defecto.",
                ))
                continue

            yields_per_bet = (zone_df["pnl"] / zone_df["stake"].clip(lower=0.01)).values
            yield_rolling  = float(zone_df["pnl"].sum() / total_stake)

            # T-test de una cola: H0: yield_medio <= 0
            # p_value alto (p > 0.10) + yield negativo → no hay evidencia de edge
            t_stat, p_two = _stats.ttest_1samp(yields_per_bet, 0.0)
            p_value = float(p_two / 2) if t_stat > 0 else float(1.0 - p_two / 2)

            # Zona desactivada si: yield rolling < umbral Y sin significancia
            is_degraded  = yield_rolling < EDGE_PERSISTENCE_ALERT
            not_sig      = p_value > EDGE_PERSISTENCE_PVALUE
            is_active    = not (is_degraded and not_sig)

            if not is_active:
                reason = (
                    f"Yield rolling {yield_rolling*100:+.1f}% < {EDGE_PERSISTENCE_ALERT*100:.0f}% "
                    f"en últimas {n} apuestas (p={p_value:.3f} > {EDGE_PERSISTENCE_PVALUE}). "
                    f"Edge no significativo — zona DESACTIVADA."
                )
                logger.warning(
                    "⚠️  Zona OOS [%.1f, %.1f) DESACTIVADA: yield=%.1f%%  p=%.3f  n=%d",
                    lo, hi, yield_rolling * 100, p_value, n,
                )
            else:
                reason = (
                    f"Edge activo: yield_rolling={yield_rolling*100:+.1f}%  "
                    f"p={p_value:.3f}  n={n}"
                )

            results.append(EdgeZoneStatus(
                zone=zone, n_bets=n, yield_rolling=yield_rolling,
                p_value=p_value, is_active=is_active, reason=reason,
            ))

        return results

    def get_active_oos_zones(
        self,
        bets_df: Optional[pd.DataFrame] = None,
        fallback_zones: Optional[list[Any]] = None,
    ) -> list[tuple[float, float]]:
        """
        Devuelve las zonas OOS actualmente activas según el último check.

        Cuando no hay historial de apuestas, usa ``fallback_zones`` si se
        proporciona (zonas configuradas para esa liga), o el global OOS_ZONES
        como último recurso. Así LaLiga no queda reducida al global
        [(2.50,3.50)] cuando el caller ya sabe que sus zonas son [(2.00,3.50)].
        """
        _fallback = fallback_zones if fallback_zones is not None else list(OOS_ZONES)
        if bets_df is None or bets_df.empty:
            return _fallback
        statuses = self._check_edge_zone_persistence(bets_df)
        active = [ez.zone for ez in statuses if ez.is_active]
        return active if active else _fallback

    def _append_signals_log(self, report: DriftReport) -> None:
        """
        Añade una entrada al log append-only de señales (JSONL).

        Almacena todas las señales y resultados para análisis posterior.
        Nunca sobreescribe — cada auditoría añade una línea al JSONL.
        """
        entry = {
            "timestamp":    report.timestamp,
            "is_ok":        report.is_ok,
            "is_warning":   report.is_warning,
            "is_critical":  report.is_critical,
            "brier_new":    report.brier_new,
            "brier_delta":  report.brier_delta,
            "yield_recent": report.yield_recent,
            "n_bets_recent": report.n_bets_recent,
            "edge_zones": [
                {
                    "zone":          list(ez.zone),
                    "n_bets":        ez.n_bets,
                    "yield_rolling": ez.yield_rolling,
                    "p_value":       ez.p_value,
                    "is_active":     ez.is_active,
                }
                for ez in report.edge_zones
            ],
            "signals": [
                {
                    "metric":   s.metric,
                    "severity": s.severity,
                    "value":    s.value,
                    "message":  s.message,
                }
                for s in report.signals if s.severity != "ok"
            ],
            "context": report.context,
        }
        try:
            append_jsonl(
                SIGNALS_LOG_PATH,
                entry,
                schema_version=SIGNALS_LOG_SCHEMA_VERSION,
            )
            logger.debug("Señal de drift añadida a %s", SIGNALS_LOG_PATH)
        except Exception as e:
            logger.warning("No se pudo escribir signals_log.jsonl: %s", e)

    # ── Tendencia Brier ─────────────────────────────────────────────────────────

    def _detect_trend(self) -> Optional[DriftSignal]:
        """Detecta tendencia creciente en los últimos 3 snapshots."""
        briers = [
            h["brier_new"] for h in self._history[-3:]
            if h.get("brier_new") is not None
        ]
        if len(briers) < 2:
            return None
        # Tendencia: todos los puntos son crecientes
        if all(b1 < b2 for b1, b2 in zip(briers, briers[1:])):
            total_increase = briers[-1] - briers[0]
            if total_increase > BRIER_WARNING:
                return DriftSignal(
                    metric    = "Tendencia Brier",
                    value     = total_increase,
                    threshold = BRIER_WARNING,
                    severity  = "warning",
                    message   = (
                        f"degradación sostenida en {len(briers)+1} auditorías consecutivas "
                        f"(Δ acumulado={total_increase:+.5f})"
                    ),
                    action    = "make update  — el modelo lleva varias auditorías degradándose.",
                )
        return None

    # ── Historial ─────────────────────────────────────────────────────────────

    def _load_history(self) -> list[dict[str, Any]]:
        """Carga el historial saltando entradas corruptas.

        Un fichero ilegible se respalda como ``*.corrupt-<timestamp>`` y el
        historial arranca vacío; las entradas antiguas sin checksum se aceptan.
        """
        return read_json_history(self.history_path)

    def _save_snapshot(self, report: DriftReport) -> None:
        snapshot = {
            "timestamp":      report.timestamp,
            "brier_new":      report.brier_new,
            "brier_baseline": report.brier_baseline,
            "brier_delta":    report.brier_delta,
            "yield_recent":    report.yield_recent,
            "yield_oos_zone":  report.yield_oos_zone,
            "n_bets_oos_zone": report.n_bets_oos_zone,
            "is_warning":      report.is_warning,
            "is_critical":    report.is_critical,
            "context":        report.context,
            "n_signals":      len([s for s in report.signals if s.severity != "ok"]),
        }
        self._history.append(seal_entry(snapshot, schema_version=DRIFT_HISTORY_SCHEMA_VERSION))
        try:
            write_json_history(self.history_path, self._history)
            logger.debug("Snapshot de drift guardado en %s", self.history_path)
        except Exception as e:
            logger.warning("No se pudo guardar drift_history.json: %s", e)

    @staticmethod
    def _compute_recent_yield(
        bets_df: pd.DataFrame,
        window: int = YIELD_WINDOW_SIZE,
    ) -> tuple[Optional[float], int]:
        if "pnl" not in bets_df.columns or "stake" not in bets_df.columns:
            return None, 0
        df_sorted = bets_df.sort_values("date") if "date" in bets_df.columns else bets_df
        recent    = df_sorted.tail(window)
        ts        = float(recent["stake"].sum())
        if ts <= 0 or len(recent) < 5:
            return None, 0
        return float(recent["pnl"].sum()) / ts, len(recent)


# ── Función de conveniencia ────────────────────────────────────────────────────

def run_drift_check(
    brier_new:   Optional[float] = None,
    bets_df:     Optional[pd.DataFrame] = None,
    context:     Optional[dict[str, Any]] = None,
    exit_on_critical: bool = False,
) -> DriftReport:
    """
    Función de conveniencia para usar desde tasks.py.

    Carga el baseline automáticamente desde meta.json, ejecuta el check
    y opcionalmente hace sys.exit(2) si hay drift crítico.

    Uso en tasks.py:
        from inversion.monitoring.drift import run_drift_check
        report = run_drift_check(brier_new=0.218, bets_df=bets_df)
        print(report.summary())
    """
    monitor  = DriftMonitor()
    baseline = monitor.load_last_baseline()
    report   = monitor.check(
        brier_new      = brier_new,
        brier_baseline = baseline.get("brier_baseline"),
        bets_df        = bets_df,
        context        = {**(context or {}), **baseline},
    )
    if exit_on_critical and report.is_critical:
        logger.error("Drift crítico detectado — exit 2. Ejecuta: make train")
        sys.exit(2)
    return report
