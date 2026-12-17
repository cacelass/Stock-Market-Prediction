"""Calibración multimarca para edgebet.

Sobre calibrate.py (que solo calibra 1X2), este módulo añade:
- O/U 2.5
- BTTS (ambos marcan)
- Retornos de activo (0-1, 2+)
- Calibración condicional por cuota/competición

Los datos esperados vienen de parquet con columnas como:
  - O/U 2.5: over25 (0/1), mkt_pinn_over25, mkt_pinn_under25
  - BTTS: btts (0/1), mkt_pinn_btts (opcional)
  - Retornos: return_actual, return_expected
  - 1X2: mkt_pinn_h, mkt_pinn_d, mkt_pinn_a
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, Any, cast
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss

logger = logging.getLogger(__name__)

# Segmentos de cuota para calibración condicional
QUOTA_SEGMENTS = [
    (1.00, 1.50, "favorito_extremo"),
    (1.50, 2.00, "favorito_claro"),
    (2.00, 2.80, "ligeramente_favorito"),
    (2.80, 4.50, "neutral_underdog"),
    (4.50, 20.0, "underdog_fuerte"),
]


@dataclass
class MarketCalibrator:
    """Calibrador por mercado (1X2, O/U, BTTS, goles equipo).

    Soporta tres métodos:
      - isotonic: regresión isotónica (flexible, mejor con n grande)
      - platt: regresión logística sobre logit(p) (robusto, n pequeño)
      - auto: elige por Brier Score en validación
    """

    method: str = "auto"
    min_samples: int = 100
    reg_c: float = 1.0

    _models: dict[str, Any] = field(default_factory=dict, repr=False)
    _fitted: dict[str, bool] = field(default_factory=dict)

    def fit(
        self,
        probs: np.ndarray,
        y: np.ndarray,
        market: str = "1x2",
        val_probs: Optional[np.ndarray] = None,
        val_y: Optional[np.ndarray] = None,
    ) -> "MarketCalibrator":
        """Ajusta el calibrador para un mercado específico.

        Si val_probs/val_y se proporcionan y method="auto", se elige el
        método con menor Brier Score en validación.
        """
        probs = np.asarray(probs, dtype=float)
        y = np.asarray(y, dtype=float)
        if len(probs) < self.min_samples:
            logger.warning(
                "  %s: solo %d muestras (< %d), calibración saltada.",
                market, len(probs), self.min_samples,
            )
            self._fitted[market] = False
            return self

        if self.method == "isotonic":
            model = IsotonicRegression(out_of_bounds="clip")
            model.fit(probs, y)
        elif self.method == "platt":
            lr = LogisticRegression(C=self.reg_c, max_iter=1000)
            lr.fit(probs.reshape(-1, 1), y)
            model = lr
        else:  # auto
            iso = IsotonicRegression(out_of_bounds="clip")
            iso.fit(probs, y)

            lr = LogisticRegression(C=self.reg_c, max_iter=1000)
            lr.fit(probs.reshape(-1, 1), y)

            if val_probs is not None and val_y is not None:
                v = np.asarray(val_probs, dtype=float)
                lv = np.asarray(val_y, dtype=float)
                b_iso = brier_score_loss(lv, iso.predict(v))
                b_lr = brier_score_loss(lv, lr.predict(v.reshape(-1, 1)))
                model = iso if b_iso <= b_lr else lr
                logger.info(
                    "  %s auto: Brier iso=%.5f lr=%.5f → %s",
                    market, b_iso, b_lr, "isotonic" if b_iso <= b_lr else "platt",
                )
            else:
                # Sin validación: Platt por defecto (más estable)
                model = lr

        self._models[market] = model
        self._fitted[market] = True
        return self

    def predict(self, probs: np.ndarray, market: str = "1x2") -> np.ndarray:
        """Devuelve probabilidades calibradas para un mercado."""
        probs = np.asarray(probs, dtype=float)
        if market not in self._models:
            logger.warning("Mercado %s no calibrado, retorno probs originales.", market)
            return probs.copy()
        model = self._models[market]
        if isinstance(model, IsotonicRegression):
            return cast(np.ndarray, model.predict(probs))
        else:
            return cast(np.ndarray, model.predict(probs.reshape(-1, 1)))

    def brier_before_after(
        self, probs: np.ndarray, y: np.ndarray, market: str = "1x2"
    ) -> dict[str, Any]:
        """Brier Score antes y después de calibración."""
        probs = np.asarray(probs, dtype=float)
        y = np.asarray(y, dtype=float)
        b_before = brier_score_loss(y, probs)
        if market not in self._models:
            return {"brier_before": round(b_before, 4), "brier_after": round(b_before, 4), "improvement": 0}
        cal_probs = self.predict(probs, market)
        b_after = brier_score_loss(y, cal_probs)
        return {
            "brier_before": round(b_before, 4),
            "brier_after": round(b_after, 4),
            "improvement": round(b_before - b_after, 4),
        }


@dataclass
class ConditionalCalibrator:
    """Calibración condicionada por cuota, competición, antigüedad.

    Divide los datos en grupos y ajusta un MarketCalibrator por grupo.
    Los grupos sin min_samples de respaldo caen en el calibrador "all".
    """

    market_cal: MarketCalibrator = field(default_factory=MarketCalibrator)
    _group_col: str = field(init=False, default="")

    def fit(
        self,
        df: pd.DataFrame,
        prob_col: str,
        outcome_col: str,
        group_by: str = "quota_segment",
        odds_col: str = "mkt_pinn_h",
    ) -> "ConditionalCalibrator":
        """Ajusta calibradores por grupo.

        group_by: "quota_segment" | "season" | "sector" | "all"
        odds_col: columna con cuota del local para segmentar por cuota.
        """
        if group_by == "all":
            self.market_cal.fit(
                df[prob_col].to_numpy(),
                df[outcome_col].to_numpy(),
                market="all",
            )
            return self

        df = df.copy()
        self._group_col = "_group"
        if group_by == "quota_segment":
            df[self._group_col] = df[odds_col].apply(self._quota_segment_label)
        else:
            df[self._group_col] = df[group_by].astype(str)

        # Calibrador "all" con todos los datos (fallback para grupos pequeños)
        self.market_cal.fit(
            df[prob_col].to_numpy(),
            df[outcome_col].to_numpy(),
            market="all",
        )

        # Calibradores por grupo (solo si tienen muestras suficientes)
        for group, grp_df in df.groupby(self._group_col):
            if grp_df.shape[0] >= self.market_cal.min_samples:
                self.market_cal.fit(
                    grp_df[prob_col].to_numpy(),
                    grp_df[outcome_col].to_numpy(),
                    market=str(group),
                )
        n_groups = sum(
            1 for g in df[self._group_col].unique()
            if len(df[df[self._group_col] == g]) >= self.market_cal.min_samples
        )
        logger.info(
            "ConditionalCalibrator: %d grupos calibrados + all", n_groups,
        )
        return self

    @staticmethod
    def _quota_segment_label(odds: float) -> str:
        for lo, hi, label in QUOTA_SEGMENTS:
            if lo <= odds < hi:
                return label
        return "oob"

    def predict(
        self,
        df: pd.DataFrame,
        prob_col: str,
        group_by: str = "quota_segment",
        odds_col: str = "mkt_pinn_h",
    ) -> np.ndarray:
        """Predice probabilidades calibradas por grupo."""
        probs = df[prob_col].to_numpy()

        if group_by == "all" or "all" in self.market_cal._fitted and self.market_cal._fitted["all"]:
            return self.market_cal.predict(probs, market="all")

        result = np.zeros(len(probs), dtype=float)
        for i, (_, row) in enumerate(df.iterrows()):
            odds_val = float(row.get(odds_col, np.nan))
            if np.isnan(odds_val):
                group = "all"
            elif group_by == "quota_segment":
                group = self._quota_segment_label(odds_val)
            else:
                group = str(row.get(group_by, "all"))
            result[i] = self.market_cal.predict(
                np.array([probs[i]]), market=group
            )[0]
        return result


# ── Funciones helper de alto nivel ────────────────────────────────────────────


def calibrate_ou25(
    probs: np.ndarray,
    outcomes: np.ndarray,
    method: str = "auto",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Calibra O/U 2.5.

    Args:
        probs: probabilidades crudas de que haya más de 2.5 goles (0-1).
        outcomes: 1 si over25, 0 si under25.
        method: "platt", "isotonic", "auto".

    Returns:
        (probs_calibradas, dict con brier_before/brier_after/improvement).
    """
    cal = MarketCalibrator(method=method)
    cal.fit(probs, outcomes, market="ou25")
    cal_probs = cal.predict(probs, market="ou25")
    metrics = cal.brier_before_after(probs, outcomes, market="ou25")
    return cal_probs, metrics


def calibrate_btts(
    probs: np.ndarray,
    outcomes: np.ndarray,
    method: str = "auto",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Calibra BTTS (ambos equipos marcan).

    Args:
        probs: probabilidad cruda de BTTS (1).
        outcomes: 1 si ambos marcaron, 0 si no.
    """
    cal = MarketCalibrator(method=method)
    cal.fit(probs, outcomes, market="btts")
    cal_probs = cal.predict(probs, market="btts")
    metrics = cal.brier_before_after(probs, outcomes, market="btts")
    return cal_probs, metrics


def calibrate_asset_returns(
    probs: np.ndarray,
    outcomes: np.ndarray,
    method: str = "auto",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Calibra retornos de activo (resultado binario).

    Args:
        probs: probabilidad cruda del evento positivo de retorno.
        outcomes: 1 si ocurre el evento positivo, 0 si no.
    """
    cal = MarketCalibrator(method=method)
    cal.fit(probs, outcomes, market="returns")
    cal_probs = cal.predict(probs, market="returns")
    metrics = cal.brier_before_after(probs, outcomes, market="returns")
    return cal_probs, metrics


# Alias retrocompatible: nombre anterior a calibrate_asset_returns.
calibrate_team_goals = calibrate_asset_returns


def calibrate_conditional(
    df: pd.DataFrame,
    prob_col: str,
    outcome_col: str,
    group_by: str = "quota_segment",
    odds_col: str = "mkt_pinn_h",
) -> tuple[np.ndarray, dict[str, Any]]:
    """Calibración condicional por cuota/competición/antigüedad.

    Args:
        df: DataFrame con columnas prob, outcome y la columna de agrupación.
        prob_col: nombre de la columna con probabilidades crudas.
        outcome_col: nombre de la columna con el resultado (0/1).
        group_by: "quota_segment", "season", "sector", "all".
        odds_col: columna con cuota del local para segmentación por cuota.

    Returns:
        (probs_calibradas, dict con métricas globales y por grupo).
    """
    cc = ConditionalCalibrator()
    cc.fit(df, prob_col, outcome_col, group_by, odds_col)
    cal_probs = cc.predict(df, prob_col, group_by, odds_col)

    metrics: dict[str, Any] = {}
    if group_by == "all":
        metrics = cc.market_cal.brier_before_after(
            df[prob_col].to_numpy(),
            df[outcome_col].to_numpy(),
            market="all",
        )
    else:
        grp_col = cc._group_col if cc._group_col else (
            "_group" if group_by == "quota_segment" else group_by
        )
        for group in df[grp_col].unique():
            grp = df[df[grp_col] == group]
            if len(grp) >= 30:
                metrics[str(group)] = cc.market_cal.brier_before_after(
                    grp[prob_col].to_numpy(),
                    grp[outcome_col].to_numpy(),
                    market=str(group),
                )

    return cal_probs, metrics
