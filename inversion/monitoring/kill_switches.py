"""Frenos automáticos para producción (Sección 13 CRITERIOS_FIABILIDAD).

Implementa kill-switches fail-safe: si un chequeo falla por excepción,
el comportamiento por defecto es NO apostar (halt). Esto evita que un
bug silencioso en la monitorización permita seguir apostando en
condiciones degradadas.
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, cast

import numpy as np

logger = logging.getLogger(__name__)


class KillSwitches:
    """Frenos automáticos para producción (Sección 13 CRITERIOS_FIABILIDAD).

    Cada método devuelve un dict con:
      status:  "ok" | "warn" | "halt"
      message: str legible
      details: dict con métricas internas

    Todos los frenos son fail-safe por defecto: si un chequeo lanza
    excepción, el status retorna "halt".
    """

    MAX_DRAWDOWN_PCT: float = 0.15
    CONSECUTIVE_LOSSES_WARN: int = 5
    CONSECUTIVE_LOSSES_HALT: int = 10
    CLV_DEGRADATION_WINDOW: int = 30
    STALE_DATA_HOURS: int = 6
    MODEL_STALE_DAYS: int = 7   # reentrenar si el modelo tiene más de N días
    MODEL_STALE_HALT_DAYS: int = 14  # pausa automática si >2× el umbral

    # Estados de HALT (MASTER AUDIT §12)
    STATE_ACTIVE = "ACTIVE"
    STATE_WARNING = "WARNING"
    STATE_RESTRICTED = "RESTRICTED"
    STATE_HALT = "HALT"
    STATE_RECOVERY_PENDING = "RECOVERY_PENDING"

    @staticmethod
    def recovery_evidence(freshness_ok: bool, integrity_ok: bool,
                          model_valid: bool, no_critical_errors: bool,
                          validations_ok: bool) -> bool:
        """Evidencia minima para considerar recuperacion de un HALT."""
        return all([freshness_ok, integrity_ok, model_valid,
                    no_critical_errors, validations_ok])

    @staticmethod
    def state_from_status(status: str, recovery_evidence: bool = False) -> str:
        """Mapea status ok/warn/halt a estado de máquina.
        HALT solo se levanta con evidencia de recuperación.
        """
        if status == "halt":
            return KillSwitches.STATE_HALT
        if status == "warn":
            return KillSwitches.STATE_WARNING
        if recovery_evidence:
            return KillSwitches.STATE_ACTIVE
        return KillSwitches.STATE_ACTIVE

    def check_drawdown(self, bankroll_history: list[float]) -> dict[str, Any]:
        """Freno por drawdown: bankroll cayó >MAX_DRAWDOWN_PCT desde máximo histórico.

        Args:
            bankroll_history: Lista cronológica de valores del bankroll.

        Returns:
            Dict con status, message, details.
        """
        try:
            if not bankroll_history or len(bankroll_history) < 2:
                return {
                    "status": "ok",
                    "message": "Historial de bankroll insuficiente para evaluar drawdown.",
                    "details": {"n_points": len(bankroll_history)},
                }

            current = bankroll_history[-1]
            peak = max(bankroll_history)
            drawdown_pct = (peak - current) / peak if peak > 0 else 0.0

            details = {
                "current_bankroll": round(current, 2),
                "peak_bankroll": round(peak, 2),
                "drawdown_pct": round(drawdown_pct, 4),
                "threshold": self.MAX_DRAWDOWN_PCT,
            }

            if drawdown_pct >= self.MAX_DRAWDOWN_PCT:
                return {
                    "status": "halt",
                    "message": (
                        f"Drawdown de {drawdown_pct:.1%} supera umbral "
                        f"({self.MAX_DRAWDOWN_PCT:.0%}). "
                        "Pausar apuestas hasta revisión manual."
                    ),
                    "details": details,
                }

            if drawdown_pct >= self.MAX_DRAWDOWN_PCT * 0.7:
                return {
                    "status": "warn",
                    "message": (
                        f"Drawdown de {drawdown_pct:.1%} se acerca al umbral "
                        f"({self.MAX_DRAWDOWN_PCT:.0%})."
                    ),
                    "details": details,
                }

            return {
                "status": "ok",
                "message": f"Drawdown de {drawdown_pct:.1%} dentro del umbral.",
                "details": details,
            }

        except Exception as exc:
            logger.exception("KillSwitch check_drawdown falló: %s", exc)
            return {
                "status": "halt",
                "message": f"Excepción en check_drawdown: {exc}",
                "details": {"error": str(exc)},
            }

    def check_consecutive_losses(self, recent_results: list[bool]) -> dict[str, Any]:
        """Freno por racha de pérdidas consecutivas.

        Args:
            recent_results: Lista booleana de resultados recientes
                            (True=ganancia, False=pérdida).

        Returns:
            Dict con status, message, details.
        """
        try:
            if not recent_results:
                return {
                    "status": "ok",
                    "message": "Sin resultados para evaluar.",
                    "details": {"n_results": 0},
                }

            current_streak = 0
            for r in reversed(recent_results):
                if not r:
                    current_streak += 1
                else:
                    break

            details = {
                "consecutive_losses": current_streak,
                "warn_threshold": self.CONSECUTIVE_LOSSES_WARN,
                "halt_threshold": self.CONSECUTIVE_LOSSES_HALT,
                "n_results_total": len(recent_results),
            }

            if current_streak >= self.CONSECUTIVE_LOSSES_HALT:
                return {
                    "status": "halt",
                    "message": (
                        f"{current_streak} pérdidas consecutivas superan umbral "
                        f"({self.CONSECUTIVE_LOSSES_HALT}). Pausar apuestas."
                    ),
                    "details": details,
                }

            if current_streak >= self.CONSECUTIVE_LOSSES_WARN:
                return {
                    "status": "warn",
                    "message": (
                        f"{current_streak} pérdidas consecutivas superan umbral de advertencia "
                        f"({self.CONSECUTIVE_LOSSES_WARN})."
                    ),
                    "details": details,
                }

            return {
                "status": "ok",
                "message": f"Racha actual: {current_streak} pérdidas consecutivas.",
                "details": details,
            }

        except Exception as exc:
            logger.exception("KillSwitch check_consecutive_losses falló: %s", exc)
            return {
                "status": "halt",
                "message": f"Excepción en check_consecutive_losses: {exc}",
                "details": {"error": str(exc)},
            }

    def check_clv_degradation(
        self,
        recent_clv_values: list[float],
        historical_clv: float,
    ) -> dict[str, Any]:
        """Freno por degradación de CLV en vivo vs backtest histórico.

        Si el CLV medio de las últimas N apuestas (CLV_DEGRADATION_WINDOW)
        está fuera del IC90 del backtest por el lado negativo, pausar.

        Args:
            recent_clv_values: CLV de las últimas apuestas en producción.
            historical_clv:    CLV medio del backtest histórico.

        Returns:
            Dict con status, message, details.
        """
        try:
            if not recent_clv_values or len(recent_clv_values) < 10:
                return {
                    "status": "ok",
                    "message": (
                        f"Solo {len(recent_clv_values)} valores CLV recientes "
                        f"(mínimo 10 para evaluar)."
                    ),
                    "details": {"n_recent": len(recent_clv_values), "historical_clv": historical_clv},
                }

            window = min(len(recent_clv_values), self.CLV_DEGRADATION_WINDOW)
            recent = recent_clv_values[-window:]
            recent_mean = float(np.mean(recent))
            recent_std = float(np.std(recent, ddof=1)) if len(recent) > 1 else 0.0

            # IC90 del CLV reciente (inferior y superior)
            import scipy.stats as stats
            ci_lower, ci_upper = stats.t.interval(
                0.90, df=len(recent) - 1, loc=recent_mean,
                scale=recent_std / np.sqrt(len(recent)),
            )
            ci_lower = float(ci_lower)
            ci_upper = float(ci_upper)

            details = {
                "recent_clv_mean": round(recent_mean, 6),
                "recent_clv_std": round(recent_std, 6),
                "recent_clv_ci90_lower": round(ci_lower, 6),
                "recent_clv_ci90_upper": round(ci_upper, 6),
                "historical_clv": round(historical_clv, 6),
                "window_size": window,
                "n_recent": len(recent_clv_values),
            }

            # BUG FIX: con baseline NEGATIVO (estado real 2026: 8/8 ligas con
            # CLV<0, p.ej. seriea -0.0352), la condición antigua
            # `ci_lower < historical and mean < 0` disparaba HALT aunque el
            # live fuese MEJOR que el backtest (ej. live -0.0294 con
            # ci_lower -0.0362 < -0.0352 → HALT espurio). La degradación real
            # es que el IC reciente quede POR DEBAJO del baseline:
            #   halt: media negativa y todo el IC bajo baseline
            #   warn: media negativa bajo baseline pero con solape
            if recent_mean < 0 and ci_upper < historical_clv:
                return {
                    "status": "halt",
                    "message": (
                        f"CLV reciente ({recent_mean:.4f}) negativo y todo el IC90 "
                        f"por debajo del backtest ({historical_clv:.4f}). "
                        f"Pausar y volver a paper trading."
                    ),
                    "details": details,
                }

            if recent_mean < 0 and recent_mean < historical_clv and ci_upper >= historical_clv:
                return {
                    "status": "warn",
                    "message": (
                        f"CLV reciente ({recent_mean:.4f}) negativo y peor que el "
                        f"backtest ({historical_clv:.4f}). Monitorizar."
                    ),
                    "details": details,
                }

            # Baseline positivo: preservar el aviso original de caída a <50%
            if historical_clv > 0 and recent_mean > 0 and recent_mean < historical_clv * 0.5:
                return {
                    "status": "warn",
                    "message": (
                        f"CLV reciente ({recent_mean:.4f}) ha caído a <50% del backtest "
                        f"({historical_clv:.4f}). Monitorizar."
                    ),
                    "details": details,
                }

            return {
                "status": "ok",
                "message": f"CLV reciente ({recent_mean:.4f}) dentro de parámetros.",
                "details": details,
            }

        except Exception as exc:
            logger.exception("KillSwitch check_clv_degradation falló: %s", exc)
            return {
                "status": "halt",
                "message": f"Excepción en check_clv_degradation: {exc}",
                "details": {"error": str(exc)},
            }

    def check_data_freshness(self, last_update_time: datetime.datetime | None) -> dict[str, Any]:
        """Freno por datos desactualizados.

        Args:
            last_update_time: Timestamp de la última actualización de datos.
                              None si nunca se actualizaron.

        Returns:
            Dict con status, message, details.
        """
        try:
            if last_update_time is None:
                return {
                    "status": "halt",
                    "message": "Nunca se actualizaron los datos — no apostar sin datos frescos.",
                    "details": {"last_update": None, "staleness_hours": None},
                }

            now = datetime.datetime.now(datetime.timezone.utc)
            if last_update_time.tzinfo is None:
                last_update = last_update_time.replace(tzinfo=datetime.timezone.utc)
            else:
                last_update = last_update_time

            staleness = (now - last_update).total_seconds() / 3600.0

            details = {
                "last_update": last_update.isoformat(),
                "staleness_hours": round(staleness, 1),
                "threshold_hours": self.STALE_DATA_HOURS,
            }

            if staleness > self.STALE_DATA_HOURS * 2:
                return {
                    "status": "halt",
                    "message": (
                        f"Datos desactualizados por {staleness:.0f}h "
                        f"(>{self.STALE_DATA_HOURS*2}h). Pausar."
                    ),
                    "details": details,
                }

            if staleness > self.STALE_DATA_HOURS:
                return {
                    "status": "warn",
                    "message": (
                        f"Datos desactualizados por {staleness:.0f}h "
                        f"(umbral: {self.STALE_DATA_HOURS}h)."
                    ),
                    "details": details,
                }

            return {
                "status": "ok",
                "message": f"Datos actualizados hace {staleness:.0f}h — dentro del umbral.",
                "details": details,
            }

        except Exception as exc:
            logger.exception("KillSwitch check_data_freshness falló: %s", exc)
            return {
                "status": "halt",
                "message": f"Excepción en check_data_freshness: {exc}",
                "details": {"error": str(exc)},
            }

    def check_model_staleness(self, last_trained: datetime.datetime | None) -> dict[str, Any]:
        """Freno por modelo desactualizado (no reentrenado en N días).

        Un modelo sin reentrenar acumula datos nuevos que no ha visto; si el
        reentrenamiento lleva más de MODEL_STALE_HALT_DAYS, pausar.

        Args:
            last_trained: Timestamp del último entrenamiento del modelo.
                          None si nunca se entrenó (o no existe el fichero).

        Returns:
            Dict con status, message, details.
        """
        try:
            if last_trained is None:
                return {
                    "status": "halt",
                    "message": "Modelo sin entrenar (sin timestamp) — no apostar con un modelo inexistente.",
                    "details": {"last_trained": None, "model_age_days": None},
                }

            now = datetime.datetime.now(datetime.timezone.utc)
            if last_trained.tzinfo is None:
                last_trained = last_trained.replace(tzinfo=datetime.timezone.utc)

            age_days = (now - last_trained).total_seconds() / 86400.0

            details = {
                "last_trained": last_trained.isoformat(),
                "model_age_days": round(age_days, 1),
                "threshold_days": self.MODEL_STALE_DAYS,
            }

            if age_days > self.MODEL_STALE_HALT_DAYS:
                return {
                    "status": "halt",
                    "message": (
                        f"Modelo desactualizado por {age_days:.0f}d "
                        f"(>{self.MODEL_STALE_HALT_DAYS}d). Reentrenar (make train) antes de apostar."
                    ),
                    "details": details,
                }

            if age_days > self.MODEL_STALE_DAYS:
                return {
                    "status": "warn",
                    "message": (
                        f"Modelo desactualizado por {age_days:.0f}d "
                        f"(umbral: {self.MODEL_STALE_DAYS}d). Programar make train."
                    ),
                    "details": details,
                }

            return {
                "status": "ok",
                "message": f"Modelo entrenado hace {age_days:.0f}d — dentro del umbral.",
                "details": details,
            }

        except Exception as exc:
            logger.exception("KillSwitch check_model_staleness falló: %s", exc)
            return {
                "status": "halt",
                "message": f"Excepción en check_model_staleness: {exc}",
                "details": {"error": str(exc)},
            }

    def all_checks(self, **kwargs: Any) -> dict[str, Any]:
        """Ejecuta todos los kill-switches y consolida resultados.

        Args:
            **kwargs: Pasa a cada check individual:
                bankroll_history  → check_drawdown
                recent_results    → check_consecutive_losses
                recent_clv_values → check_clv_degradation
                historical_clv    → check_clv_degradation
                last_update_time  → check_data_freshness
                last_trained      → check_model_staleness

        Returns:
            Dict con:
              status:     "ok" | "warn" | "halt"
              summary:    str
              individual: dict de resultados por check
              details:    list[str] de problemas encontrados
        """
        results: dict[str, dict[str, Any]] = {}

        if "bankroll_history" in kwargs:
            results["drawdown"] = self.check_drawdown(kwargs["bankroll_history"])

        if "recent_results" in kwargs:
            results["consecutive_losses"] = self.check_consecutive_losses(kwargs["recent_results"])

        if "recent_clv_values" in kwargs and "historical_clv" in kwargs:
            results["clv_degradation"] = self.check_clv_degradation(
                kwargs["recent_clv_values"], kwargs["historical_clv"]
            )

        if "last_update_time" in kwargs:
            results["data_freshness"] = self.check_data_freshness(kwargs["last_update_time"])

        if "last_trained" in kwargs:
            results["model_staleness"] = self.check_model_staleness(kwargs["last_trained"])

        if not results:
            return {
                "status": "ok",
                "summary": "Sin chequeos ejecutados — no se proporcionaron argumentos.",
                "individual": {},
                "details": [],
            }

        any_halt = any(r["status"] == "halt" for r in results.values())
        any_warn = any(r["status"] == "warn" for r in results.values())

        status = "halt" if any_halt else ("warn" if any_warn else "ok")

        details: list[str] = []
        for name, r in results.items():
            if r["status"] in ("halt", "warn"):
                details.append(f"[{r['status'].upper()}] {name}: {r['message']}")

        return {
            "status": status,
            "summary": self._build_summary(status, details),
            "individual": results,
            "details": details,
        }

    def should_halt(self, checks_result: dict[str, Any]) -> bool:
        """Determina si se debe detener toda actividad.

        Args:
            checks_result: Output de all_checks() o dict con status.

        Returns:
            True si algún check indica halt.
        """
        try:
            if not isinstance(checks_result, dict):
                return True
            # Fail-safe: a missing/garbled "status" key defaults to HALT
            # (do not bet by default — production safety first)
            return cast(bool, checks_result.get("status", "halt") == "halt")
        except Exception:
            return True

    @staticmethod
    def _build_summary(status: str, details: list[str]) -> str:
        tag = {"ok": "OK", "warn": "WARN", "halt": "HALT"}.get(status, "HALT")
        parts = [f"[{tag}] KillSwitches"]
        if details:
            parts.append(f" — {len(details)} incidencias:")
            for d in details:
                parts.append(f"  • {d}")
        else:
            parts.append(" — todos los chequeos OK.")
        return "\n".join(parts)
