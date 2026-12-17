"""edgebet/calibration/meta_models.py — Meta-modelos de stacking y conformal.

Extraído de ``calibrate.py`` (ISSUE-035) sin cambios de lógica:
``StackingMetaModel``, ``StackingDrawModel``, ``ConformalCalibrator`` y
``StackingEnsembleV2``. ``calibrate`` re-exporta todo para que los joblib
antiguos que referencian ``edgebet.calibration.calibrate.<Clase>`` sigan
cargando.
"""

from __future__ import annotations
from contextlib import suppress
from typing import Optional, Any, cast
import logging

import numpy as np
from sklearn.metrics import brier_score_loss

from inversion.calibration.calibrators import _single_threaded_blas, brier_score

logger = logging.getLogger(__name__)


class StackingMetaModel:
    """
    Meta-modelo que combina la predicción del modelo de goles con la
    probabilidad implícita del mercado (Shin) para mejorar el Brier Score.

    Estrategia: stacking con HistGradientBoostingClassifier como blender.
    Ventajas sobre LogisticRegression:
    - Tolera NaN nativamente (crítico para ligas sin xG como LaLiga2).
    - Captura interacciones no lineales entre modelo y mercado.
    - Regularización implícita robusta sin tuning de C.

    El meta-modelo aprende el peso óptimo de cada fuente sin data leakage:
    - Los fold OOF del modelo base se usan como input del blender.
    - Las cuotas de mercado son observables ex-ante → no hay leakage.

    Resultado esperado: Brier 2-4% mejor que usar solo el modelo,
    especialmente en el segmento [1.5-2.5) donde el mercado es más eficiente.

    Args:
        alpha: regularización (learning_rate del HGBC, default 0.05).

    Uso:
        meta = StackingMetaModel()
        meta.fit(p_model_oof, p_market_oof, y_true_train)
        p_blend = meta.predict(p_model_test, p_market_test)
        brier_blend = brier_score(y_true_test, p_blend)
    """

    # Zonas base de cuota — se recomputan en fit() desde cuartiles reales del dataset.
    # Valor inicial conservador; fit() lo sobreescribe con los cuartiles de odds_h.
    ZONE_THRESHOLDS = [1.0, 1.8, 2.8, 100.0]

    def __init__(self, alpha: float = 1.0) -> None:
        from sklearn.ensemble import HistGradientBoostingClassifier

        lr = max(0.01, min(0.20, 0.05 / max(alpha, 0.1)))
        _params = dict(
            learning_rate=lr,
            max_depth=4,
            min_samples_leaf=12,
            l2_regularization=0.1,
            early_stopping=True,
            validation_fraction=0.15,
            n_iter_no_change=20,
            random_state=42,
        )
        # Modelo global (fallback + todos los datos)
        self._clf = HistGradientBoostingClassifier(max_iter=400, **_params)
        # Modelos por zona — menos árboles (subconjunto de datos)
        self._clf_low = HistGradientBoostingClassifier(max_iter=250, **_params)
        self._clf_mid = HistGradientBoostingClassifier(max_iter=250, **_params)
        self._clf_high = HistGradientBoostingClassifier(max_iter=250, **_params)
        self._zone_fitted = False
        self._zone_bounds_: list[Any] = list(self.ZONE_THRESHOLDS)  # actualizado en fit()
        self._alpha = alpha
        self.coef_model_: float = 0.5
        self.coef_market_: float = 0.5

    def fit(
        self,
        p_model: np.ndarray,
        p_market: np.ndarray,
        y_true: np.ndarray,
        odds_h: Optional[np.ndarray] = None,
        p_mkt_draw: Optional[np.ndarray] = None,
    ) -> "StackingMetaModel":
        """
        Ajusta el blender sobre probabilidades OOF del modelo y del mercado.

        IMPORTANTE: p_model debe ser OOF (out-of-fold), nunca in-sample.
        p_market puede ser in-sample porque es observable ex-ante.
        NaN en p_market (ligas sin cuotas) se gestiona nativamente.

        v0.5.14: añade odds_h como feature al blender para pesos adaptativos
        por zona de cuota. El modelo aprende que en [1.0-1.5) tiene más peso
        que en [2.0-2.5) sin necesidad de hardcodear las zonas.

        v0.5.18: añade p_mkt_draw (prob empate Shin) como feature de equilibrio.
        Cuando la prob de empate del mercado es alta, el partido es equilibrado
        y el mercado tiene más información que los stats rolling — el modelo
        aprende a ceder más peso al mercado en esos casos.
        """
        p_model = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
        p_market = np.asarray(p_market, dtype=float)  # NaN permitido

        # Riesgo bajo documentado (CORE-CLI-DATA-001): con pocas muestras el
        # meta-learner (HGBC con CV implícita de 5/early-stopping) es poco
        # fiable y el split por zona reparte aún menos datos por clf. Con
        # n < 200 se avisa explícitamente (no se aborta: los datasets OOF
        # reales cumplen de sobra; esto es guarda para usos de test).
        if len(p_model) < 200:
            logger.warning(
                "StackingMetaModel.fit con n=%d < 200: el blend puede ser poco fiable (zonas con MIN_N=60 reducen aún más el soporte).",
                len(p_model),
            )

        # Logits del modelo; mercado en escala probabilidad directa (NaN-safe)
        logit_model = np.log(p_model / (1 - p_model))
        logit_market = np.where(
            np.isnan(p_market) | (p_market <= 0) | (p_market >= 1), np.nan, np.log(np.clip(p_market, 1e-6, 1 - 1e-6) / (1 - np.clip(p_market, 1e-6, 1 - 1e-6)))
        )
        # diff entre modelo y mercado — señal directa del desacuerdo
        diff = logit_model - np.where(np.isnan(logit_market), logit_model, logit_market)

        # Zona de cuota: log(odds_h) captura si es favorito/neutro/underdog
        if odds_h is not None and not np.all(np.isnan(odds_h)):
            log_odds = np.log(np.clip(np.asarray(odds_h, dtype=float), 1.01, 20.0))
        else:
            log_odds = np.full(len(p_model), np.log(2.0))  # prior neutro

        self._odds_h_mean_ = float(np.nanmean(log_odds))
        self._odds_h_std_ = float(np.nanstd(log_odds) + 1e-6)
        log_odds_norm = (log_odds - self._odds_h_mean_) / self._odds_h_std_
        # Actualizar ZONE_THRESHOLDS desde cuartiles reales de odds_h del dataset
        # Esto permite que el stacking zone-split sea adaptativo por liga/competición
        try:
            _raw_odds = np.exp(log_odds)
            q33, q66 = float(np.nanpercentile(_raw_odds, 33)), float(np.nanpercentile(_raw_odds, 66))
            self._zone_bounds_ = [1.0, round(q33, 2), round(q66, 2), 100.0]
        except (ValueError, TypeError, FloatingPointError):
            self._zone_bounds_ = list(self.ZONE_THRESHOLDS)

        # p_mkt_draw: señal de equilibrio del partido (v0.5.18)
        # Alta prob de empate → partido equilibrado → mercado más informativo
        # Se normaliza respecto a la media histórica (≈0.25 en LaLiga)
        if p_mkt_draw is not None and not np.all(np.isnan(p_mkt_draw)):
            _pd = np.asarray(p_mkt_draw, dtype=float)
            self._pd_mean_ = float(np.nanmean(_pd))
            self._pd_std_ = float(np.nanstd(_pd) + 1e-6)
            pd_norm = (_pd - self._pd_mean_) / self._pd_std_
        else:
            self._pd_mean_ = 0.27
            self._pd_std_ = 1.0
            pd_norm = np.zeros(len(p_model))

        X = np.column_stack([logit_model, p_market, diff, log_odds_norm, pd_norm])
        # Rellenar NaN con media de columna (HGBC tolera NaN pero mejor no).
        # Caso límite: una columna ENTERAMENTE NaN (p.ej. p_market todo NaN, y
        # por tanto también diff) → np.nanmean da NaN ("Mean of empty slice") y
        # el relleno no hacía nada: la columna llegaba toda-NaN al binning de
        # HistGradientBoosting, que filtra los NaN y se queda con 0 valores →
        # sliding_window_view sobre array vacío revienta ("window shape cannot
        # be larger than input array shape") en numpy reciente. Se rellena con
        # 0.0 (constante finita = feature no informativa) para esas columnas.
        for col in range(X.shape[1]):
            nan_m = np.isnan(X[:, col])
            if nan_m.any():
                fill = np.nanmean(X[:, col]) if not nan_m.all() else 0.0
                X[nan_m, col] = fill

        self._fit_X_cols_ = 5  # logit_model, p_market, diff, log_odds_norm, pd_norm
        with _single_threaded_blas():
            self._clf.fit(X, y_true)

        # ── Ensemble por zona (v0.5.17 → v0.5.22: zonas adaptativas) ─────────
        # Los cortes se calculan como percentiles P33 y P67 de la distribución
        # real de odds_h en el dataset, en lugar de fijos [1.8, 2.8].
        # Así championship (distribución más plana) usa cortes distintos a LaLiga.
        MIN_N = 60
        if odds_h is not None:
            _oh_raw = np.asarray(odds_h, dtype=float)
            _oh_valid = _oh_raw[~np.isnan(_oh_raw) & (_oh_raw > 1.0)]
            if len(_oh_valid) >= MIN_N * 3:
                _p33 = float(np.percentile(_oh_valid, 33))
                _p67 = float(np.percentile(_oh_valid, 67))
                # Anclar mínimo y máximo razonables
                _p33 = max(1.40, min(_p33, 2.20))
                _p67 = max(_p33 + 0.40, min(_p67, 4.00))
                self._zone_bounds_ = [1.0, _p33, _p67, 100.0]
                logger.debug("StackingMetaModel zonas adaptativas: [1.0, %.2f, %.2f, ∞]", _p33, _p67)
            else:
                self._zone_bounds_ = list(self.ZONE_THRESHOLDS)
            lo1, lo2, lo3 = self._zone_bounds_[:3]
            for clf_z, (a, b) in [
                (self._clf_low, (lo1, lo2)),
                (self._clf_mid, (lo2, lo3)),
                (self._clf_high, (lo3, 1e6)),
            ]:
                zmask = (_oh_raw >= a) & (_oh_raw < b)
                if zmask.sum() >= MIN_N:
                    with _single_threaded_blas():
                        clf_z.fit(X[zmask], y_true[zmask])
            self._zone_fitted = True

        # Estimar pesos aproximados por permutation importance (rápido)
        p_blend = self.predict(p_model, p_market)
        bs_blend = brier_score(y_true, p_blend)
        bs_model = brier_score(y_true, p_model)
        # Brier mercado solo sobre filas con cuota disponible
        mkt_mask = ~np.isnan(p_market)
        bs_market = brier_score(y_true[mkt_mask], p_market[mkt_mask]) if mkt_mask.any() else float("nan")

        # Peso aproximado: ganancia de Brier al quitar cada fuente
        def _bs_without(col_idx: int) -> float:
            X2 = X.copy()
            _col = X2[:, col_idx]
            X2[:, col_idx] = np.nanmean(_col) if not np.all(np.isnan(_col)) else 0.0  # neutralizar
            return brier_score(y_true, self._clf.predict_proba(X2)[:, 1])

        gain_model = _bs_without(0) - bs_blend
        gain_market = _bs_without(1) - bs_blend
        total_gain = abs(gain_model) + abs(gain_market) + 1e-9
        self.coef_model_ = float(abs(gain_model) / total_gain)
        self.coef_market_ = float(abs(gain_market) / total_gain)

        logger.info(
            "StackingMetaModel: Brier modelo=%.5f  mercado=%.5f  blend=%.5f  | pesos aprox: modelo=%.2f  mercado=%.2f",
            bs_model,
            bs_market,
            bs_blend,
            self.coef_model_,
            self.coef_market_,
        )
        return self

    def predict(
        self,
        p_model: np.ndarray,
        p_market: np.ndarray,
        odds_h: Optional[np.ndarray] = None,
        p_mkt_draw: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """Devuelve la probabilidad blend del meta-modelo. Tolera NaN en p_market."""
        p_model = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
        p_market = np.asarray(p_market, dtype=float)
        logit_model = np.log(p_model / (1 - p_model))
        logit_market = np.where(
            np.isnan(p_market) | (p_market <= 0) | (p_market >= 1), np.nan, np.log(np.clip(p_market, 1e-6, 1 - 1e-6) / (1 - np.clip(p_market, 1e-6, 1 - 1e-6)))
        )
        diff = logit_model - np.where(np.isnan(logit_market), logit_model, logit_market)

        _mean = getattr(self, "_odds_h_mean_", np.log(2.0))
        _std = getattr(self, "_odds_h_std_", 1.0)
        if odds_h is not None and not np.all(np.isnan(odds_h)):
            log_odds = np.log(np.clip(np.asarray(odds_h, dtype=float), 1.01, 20.0))
        else:
            log_odds = np.full(len(p_model), _mean)
        log_odds_norm = (log_odds - _mean) / _std

        # p_mkt_draw: señal de equilibrio (v0.5.18) — backward compatible
        _n_cols = getattr(self, "_fit_X_cols_", 4)
        _pd_mean = getattr(self, "_pd_mean_", 0.27)
        _pd_std = getattr(self, "_pd_std_", 1.0)
        if _n_cols >= 5:
            if p_mkt_draw is not None and not np.all(np.isnan(p_mkt_draw)):
                pd_norm = (np.asarray(p_mkt_draw, dtype=float) - _pd_mean) / _pd_std
            else:
                pd_norm = np.zeros(len(p_model))  # neutro = media histórica
            X = np.column_stack([logit_model, p_market, diff, log_odds_norm, pd_norm])
        else:
            X = np.column_stack([logit_model, p_market, diff, log_odds_norm])

        for col in range(X.shape[1]):
            nan_m = np.isnan(X[:, col])
            if nan_m.any():
                # Columna enteramente NaN (p.ej. market todo NaN) → nanmean daría
                # NaN; se rellena con 0.0 (misma guarda que en fit()).
                X[nan_m, col] = np.nanmean(X[:, col]) if not nan_m.all() else 0.0

        # ── Predicción por zona (v0.5.17 → v0.5.22: usa _zone_bounds_ adaptativo) ──
        if self._zone_fitted and odds_h is not None:
            _oh_raw = np.asarray(odds_h, dtype=float)
            preds = self._clf.predict_proba(X)[:, 1].copy()
            lo1, lo2, lo3 = getattr(self, "_zone_bounds_", self.ZONE_THRESHOLDS)[:3]
            for clf_z, (a, b) in [
                (self._clf_low, (lo1, lo2)),
                (self._clf_mid, (lo2, lo3)),
                (self._clf_high, (lo3, 1e6)),
            ]:
                zmask = (_oh_raw >= a) & (_oh_raw < b)
                if zmask.sum() > 0:
                    try:
                        preds[zmask] = clf_z.predict_proba(X[zmask])[:, 1]
                    except (AttributeError, RuntimeError, ValueError):
                        pass  # fallback al modelo global para esta zona
            return cast(np.ndarray, preds)

        return cast(np.ndarray, self._clf.predict_proba(X)[:, 1])

    def brier_improvement(
        self,
        p_model: np.ndarray,
        p_market: np.ndarray,
        y_true: np.ndarray,
    ) -> dict[str, Any]:
        """Compara Brier del blend contra modelo puro y mercado puro."""
        p_blend = self.predict(p_model, p_market)
        return {
            "brier_model": brier_score(y_true, p_model),
            "brier_market": brier_score(y_true, p_market),
            "brier_blend": brier_score(y_true, p_blend),
            "gain_vs_model": brier_score(y_true, p_model) - brier_score(y_true, p_blend),
            "coef_model": self.coef_model_,
            "coef_market": self.coef_market_,
        }


# ── Meta-modelo de stacking para el EMPATE (modelo + mercado) ─────────────────


class StackingDrawModel:
    """
    Meta-modelo que combina la predicción de empate de Dixon-Coles (blend XGB+DC)
    con la probabilidad implícita de empate del mercado (Shin) para mejorar el
    Brier Score del empate.

    Motivación: el mercado Pinnacle tiene sesgos sistemáticos en el empate por
    zona de cuota home (±3pp según auditoría empírica):
      - [1.0-1.4):  mkt sobreestima draw +3.3pp  →  modelo debe infraponderar mkt
      - [1.8-2.8):  mkt subestima draw -3.0pp     →  modelo debe sobreponderar mkt
      - [2.8-4.0):  mkt subestima draw -3.4pp     →  modelo debe sobreponderar mkt

    Un HGBC aprende estos pesos adaptativos por zona, igual que StackingMetaModel
    hace para home/away.

    Features del blender:
      - logit(p_dc_draw):   probabilidad DC blended (señal del modelo)
      - p_mkt_draw:         prob Shin del mercado (señal del mercado)
      - diff:               desacuerdo modelo-mercado en logit space
      - log_odds_h_norm:    zona de favorito (determina sesgo de mercado)
      - log_odds_d_norm:    zona de cuota empate (señal adicional)

    No-leakage: p_dc_draw debe ser OOF. p_mkt son observables ex-ante.
    """

    # Zonas base — se actualizan desde cuartiles de odds_h en fit()
    ZONE_THRESHOLDS = [1.0, 1.8, 2.8, 100.0]

    def __init__(self) -> None:
        from sklearn.ensemble import HistGradientBoostingClassifier

        _params = dict(
            learning_rate=0.05,
            max_depth=3,
            min_samples_leaf=15,
            l2_regularization=0.2,
            early_stopping=True,
            validation_fraction=0.15,
            n_iter_no_change=20,
            random_state=42,
        )
        self._clf = HistGradientBoostingClassifier(max_iter=300, **_params)
        self._clf_low = HistGradientBoostingClassifier(max_iter=200, **_params)
        self._clf_mid = HistGradientBoostingClassifier(max_iter=200, **_params)
        self._clf_high = HistGradientBoostingClassifier(max_iter=200, **_params)
        self._zone_fitted = False
        self._zone_bounds_: list[Any] = list(self.ZONE_THRESHOLDS)
        self._oh_mean_: float = float(np.log(2.0))
        self._oh_std_: float = 1.0
        self._od_mean_: float = float(np.log(3.4))
        self._od_std_: float = 1.0
        self.coef_model_: float = 0.5
        self.coef_market_: float = 0.5

    def _build_X(
        self,
        p_dc_draw: np.ndarray,
        p_mkt_draw: np.ndarray,
        odds_h: Optional[np.ndarray],
        odds_d: Optional[np.ndarray],
        fit_mode: bool = False,
    ) -> np.ndarray:
        p_dc = np.clip(np.asarray(p_dc_draw, dtype=float), 1e-6, 1 - 1e-6)
        p_mk = np.asarray(p_mkt_draw, dtype=float)

        logit_dc = np.log(p_dc / (1 - p_dc))
        logit_mk = np.where(np.isnan(p_mk) | (p_mk <= 0) | (p_mk >= 1), np.nan, np.log(np.clip(p_mk, 1e-6, 1 - 1e-6) / (1 - np.clip(p_mk, 1e-6, 1 - 1e-6))))
        diff = logit_dc - np.where(np.isnan(logit_mk), logit_dc, logit_mk)

        # log cuota home (zona de favorito)
        if odds_h is not None and not np.all(np.isnan(odds_h)):
            log_oh = np.log(np.clip(np.asarray(odds_h, dtype=float), 1.01, 20.0))
        else:
            log_oh = np.full(len(p_dc), np.log(2.0))

        # log cuota draw (nivel absoluto de la cuota de empate)
        if odds_d is not None and not np.all(np.isnan(odds_d)):
            log_od = np.log(np.clip(np.asarray(odds_d, dtype=float), 1.01, 10.0))
        else:
            log_od = np.full(len(p_dc), np.log(3.4))

        if fit_mode:
            self._oh_mean_ = float(np.nanmean(log_oh))
            self._oh_std_ = float(np.nanstd(log_oh) + 1e-6)
            self._od_mean_ = float(np.nanmean(log_od))
            self._od_std_ = float(np.nanstd(log_od) + 1e-6)

        log_oh_norm = (log_oh - self._oh_mean_) / self._oh_std_
        log_od_norm = (log_od - self._od_mean_) / self._od_std_

        X = np.column_stack([logit_dc, p_mk, diff, log_oh_norm, log_od_norm])
        for col in range(X.shape[1]):
            nan_m = np.isnan(X[:, col])
            if nan_m.any():
                # Columna enteramente NaN (market de empate todo NaN) → 0.0, si
                # no el binning de HistGradientBoosting revienta con
                # sliding_window_view sobre array vacío (misma guarda que fit()).
                X[nan_m, col] = np.nanmean(X[:, col]) if not nan_m.all() else 0.0
        return X

    def fit(
        self,
        p_dc_draw: np.ndarray,
        p_mkt_draw: np.ndarray,
        y_draw: np.ndarray,
        odds_h: Optional[np.ndarray] = None,
        odds_d: Optional[np.ndarray] = None,
    ) -> "StackingDrawModel":
        """
        p_dc_draw: probabilidades de empate OOF del blend DC+XGB (no in-sample)
        p_mkt_draw: probabilidades Shin de empate del mercado (ex-ante, sin leakage)
        y_draw: array binario is_draw
        odds_h: cuotas de apertura del local (determina zona de sesgo del mercado)
        odds_d: cuotas de apertura del empate
        """
        # Misma guarda que StackingMetaModel: con n pequeño el blend y el split
        # por zona son poco fiables -> aviso explícito (CORE-CLI-DATA-001).
        if len(y_draw) < 200:
            logger.warning(
                "StackingDrawModel.fit con n=%d < 200: el blend puede ser poco fiable (zonas con MIN_N=50 reducen aún más el soporte).",
                len(y_draw),
            )
        X = self._build_X(p_dc_draw, p_mkt_draw, odds_h, odds_d, fit_mode=True)
        with _single_threaded_blas():
            self._clf.fit(X, y_draw)

        # Ensemble por zona de cuota home — zonas adaptativas vía percentiles (v0.5.22)
        MIN_N = 50
        if odds_h is not None:
            _oh_raw = np.asarray(odds_h, dtype=float)
            _oh_valid = _oh_raw[~np.isnan(_oh_raw) & (_oh_raw > 1.0)]
            if len(_oh_valid) >= MIN_N * 3:
                _p33 = float(np.percentile(_oh_valid, 33))
                _p67 = float(np.percentile(_oh_valid, 67))
                _p33 = max(1.40, min(_p33, 2.20))
                _p67 = max(_p33 + 0.40, min(_p67, 4.00))
                self._zone_bounds_ = [1.0, _p33, _p67, 100.0]
            else:
                self._zone_bounds_ = list(self.ZONE_THRESHOLDS)
            lo1, lo2, lo3 = self._zone_bounds_[:3]
            for clf_z, (a, b) in [
                (self._clf_low, (lo1, lo2)),
                (self._clf_mid, (lo2, lo3)),
                (self._clf_high, (lo3, 1e6)),
            ]:
                zmask = (_oh_raw >= a) & (_oh_raw < b)
                if zmask.sum() >= MIN_N:
                    with _single_threaded_blas():
                        clf_z.fit(X[zmask], y_draw[zmask])
            self._zone_fitted = True

        # Estimar importancia relativa modelo vs mercado
        p_blend = self.predict(p_dc_draw, p_mkt_draw, odds_h, odds_d)
        bs_blend = brier_score_loss(y_draw, p_blend)
        bs_model = brier_score_loss(y_draw, p_dc_draw)

        def _bs_without(col_idx: int) -> float:
            X2 = X.copy()
            _col = X2[:, col_idx]
            X2[:, col_idx] = np.nanmean(_col) if not np.all(np.isnan(_col)) else 0.0
            proba: np.ndarray = self._clf.predict_proba(X2)[:, 1]
            return float(brier_score_loss(y_draw, proba))

        gain_model = _bs_without(0) - bs_blend
        gain_market = _bs_without(1) - bs_blend
        total_gain = abs(gain_model) + abs(gain_market) + 1e-9
        self.coef_model_ = float(abs(gain_model) / total_gain)
        self.coef_market_ = float(abs(gain_market) / total_gain)

        logger.info(
            "StackingDrawModel: Brier modelo=%.5f  blend=%.5f  | pesos: modelo=%.2f  mercado=%.2f",
            bs_model,
            bs_blend,
            self.coef_model_,
            self.coef_market_,
        )
        return self

    def predict(
        self,
        p_dc_draw: np.ndarray,
        p_mkt_draw: np.ndarray,
        odds_h: Optional[np.ndarray] = None,
        odds_d: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        X = self._build_X(p_dc_draw, p_mkt_draw, odds_h, odds_d, fit_mode=False)

        if self._zone_fitted and odds_h is not None:
            _oh_raw = np.asarray(odds_h, dtype=float)
            preds = self._clf.predict_proba(X)[:, 1].copy()
            lo1, lo2, lo3 = getattr(self, "_zone_bounds_", self.ZONE_THRESHOLDS)[:3]
            for clf_z, (a, b) in [
                (self._clf_low, (lo1, lo2)),
                (self._clf_mid, (lo2, lo3)),
                (self._clf_high, (lo3, 1e6)),
            ]:
                zmask = (_oh_raw >= a) & (_oh_raw < b)
                if zmask.sum() > 0:
                    with suppress(Exception):
                        preds[zmask] = clf_z.predict_proba(X[zmask])[:, 1]
            return cast(np.ndarray, preds)

        return cast(np.ndarray, self._clf.predict_proba(X)[:, 1])


# ── Conformal Prediction (gate de confianza, no generador de edge) ───────────


class ConformalCalibrator:
    """
    Conjuntos de predicción split-conformal (LAC) sobre probabilidades YA
    calibradas (post stacking), con cobertura marginal garantizada >= 1-α.

    A diferencia de PlattCalibrator/IsotonicCalibrator (que transforman la
    probabilidad puntual), esto NO cambia p_model — envuelve su salida para
    decidir si, con garantía estadística formal, el modelo puede aislar una
    única clase. Pensado como GATE de apuesta (reemplaza heurísticos como
    reliability_score/zone_confidence_multiplier), no como generador de
    edge: no puede fabricar información que las probabilidades de entrada
    no tengan. Si el modelo no tiene edge real (ver TRACKING: 0/8 sectors,
    CLV negativo 8/8), lo esperable es que el gate reduzca mucho el volumen
    de apuestas, no que "arregle" el CLV.

    Nonconformity score (LAC, Sadinle et al. 2019): s = 1 - p[clase_true].
    Umbral split-conformal (Vovk et al.): τ = cuantil
    ceil((n+1)(1-α))/n de los scores de calibración — garantiza cobertura
    marginal >= 1-α en expectativa sobre datos exchangeables.

    Con `groups` (Mondrian CP, ej. liga o zona de cuota — ver ODD_SEGMENTS):
    se ajusta un τ propio por grupo para cobertura condicional en vez de
    solo marginal. Grupos con menos de `min_group_n` muestras caen al τ
    global (evita overfitting del umbral con pocas muestras).

    IMPORTANTE: `probs_oof`/`y_true` deben venir de un tramo temporal
    disjunto del usado para entrenar/calibrar aguas arriba (mismo criterio
    de no-leakage que cross_fit_calibrate) — de lo contrario la cobertura
    reportada es optimista in-sample.

    Uso:
        conf = ConformalCalibrator().fit(probs_oof, y_true, alpha=0.10, groups=sectors)
        mask = conf.predict_set(probs_partido, group="laliga")   # bool (n_clases,)
        ok   = conf.is_singleton_match(probs_partido, chosen_class=0, group="laliga")
    """

    def __init__(self, min_group_n: int = 30) -> None:
        self._alpha: Optional[float] = None
        self._tau_global: Optional[float] = None
        self._tau_by_group: dict[str, float] = {}
        self._min_group_n = min_group_n
        self.n_classes_: Optional[int] = None

    @staticmethod
    def _nonconformity(probs: np.ndarray, y_true: np.ndarray) -> np.ndarray:
        idx = np.arange(len(probs))
        p_true = probs[idx, y_true.astype(int)]
        return cast(np.ndarray, 1.0 - np.clip(p_true, 0.0, 1.0))

    @staticmethod
    def _tau_from_scores(scores: np.ndarray, alpha: float) -> float:
        n = len(scores)
        if n == 0:
            return 1.0  # sin datos de calibración -> conjunto completo (nunca filtra)
        q_level = min(1.0, np.ceil((n + 1) * (1 - alpha)) / n)
        return float(np.quantile(scores, q_level, method="higher"))

    def fit(
        self,
        probs_oof: np.ndarray,
        y_true: np.ndarray,
        alpha: float = 0.10,
        groups: Optional[np.ndarray] = None,
    ) -> "ConformalCalibrator":
        probs_oof = np.asarray(probs_oof, dtype=float)
        y_true = np.asarray(y_true)
        if probs_oof.ndim != 2:
            raise ValueError("ConformalCalibrator.fit: probs_oof debe ser (N, n_clases).")
        if not (0.0 < alpha < 1.0):
            raise ValueError("ConformalCalibrator.fit: alpha debe estar en (0, 1).")

        self._alpha = alpha
        self.n_classes_ = probs_oof.shape[1]
        scores = self._nonconformity(probs_oof, y_true)
        self._tau_global = self._tau_from_scores(scores, alpha)

        self._tau_by_group = {}
        n_groups = 0
        if groups is not None:
            groups = np.asarray(groups)
            n_groups = len(np.unique(groups))
            for g in np.unique(groups):
                mask = groups == g
                if mask.sum() < self._min_group_n:
                    logger.debug(
                        "ConformalCalibrator: grupo %s con n=%d < %d — usa τ global.",
                        g,
                        int(mask.sum()),
                        self._min_group_n,
                    )
                    continue
                self._tau_by_group[str(g)] = self._tau_from_scores(scores[mask], alpha)

        logger.info(
            "ConformalCalibrator: α=%.2f  τ_global=%.4f  grupos_propios=%d/%d",
            alpha,
            self._tau_global,
            len(self._tau_by_group),
            n_groups,
        )
        return self

    def _tau_for(self, group: Optional[str]) -> float:
        if self._tau_global is None:
            raise RuntimeError("ConformalCalibrator: llamar a fit() primero.")
        if group is None:
            return self._tau_global
        return self._tau_by_group.get(str(group), self._tau_global)

    def predict_set(self, probs: np.ndarray, group: Optional[str] = None) -> np.ndarray:
        """Máscara booleana (misma forma que `probs`) de clases dentro del conjunto conformal."""
        probs = np.asarray(probs, dtype=float)
        tau = self._tau_for(group)
        return probs >= (1.0 - tau)

    def set_size(self, probs: np.ndarray, group: Optional[str] = None) -> int:
        return int(self.predict_set(probs, group=group).sum())

    def is_singleton_match(self, probs: np.ndarray, chosen_class: int, group: Optional[str] = None) -> bool:
        """True si el conjunto conformal tiene tamaño 1 y coincide con `chosen_class`."""
        mask = self.predict_set(probs, group=group)
        return bool(mask.sum() == 1 and bool(mask[chosen_class]))

    def empirical_coverage(
        self,
        probs: np.ndarray,
        y_true: np.ndarray,
        groups: Optional[np.ndarray] = None,
    ) -> float:
        """Fracción de filas donde la clase verdadera cae dentro del conjunto conformal.

        Debe usarse SIEMPRE sobre datos distintos de los usados en fit() —
        medir cobertura sobre el propio conjunto de calibración es optimista
        por construcción (es justo lo que fija τ).
        """
        probs = np.asarray(probs, dtype=float)
        y_true = np.asarray(y_true).astype(int)
        hits = np.zeros(len(probs), dtype=bool)
        if groups is None:
            mask = self.predict_set(probs)
            hits = mask[np.arange(len(probs)), y_true]
        else:
            groups = np.asarray(groups)
            for i in range(len(probs)):
                hits[i] = self.predict_set(probs[i], group=groups[i])[y_true[i]]
        return float(hits.mean())


# ═══════════════════════════════════════════════════════════════════════════════
# MODEL-006: StackingEnsembleV2 — V1 + senal Negative Binomial (p_nb)
# ═══════════════════════════════════════════════════════════════════════════════


class StackingEnsembleV2:
    """
    Extension de StackingMetaModel con UNA feature nueva: p_nb.

    p_nb = probabilidad del MISMO outcome computada via margins Negative
    Binomial (alpha>0) en vez de Poisson. Es producible identica en train
    (OOF lambdas) y en inferencia (raw dict de _dc_probs_calibrated), por lo
    que NO introduce skew train/produccion — a diferencia de features de
    cierre u O/U que no existen pre-partido.

    Features (6): [logit_model, p_market, diff, log_odds_norm, pd_norm, logit_nb]

    Seleccion: train_clean entrena V1 y V2 sobre los mismos OOF y conserva el
    de mayor beneficio neto Brier; atributo uses_p_nb=True permite a
    _dc_probs_calibrated inyectar raw NB en inferencia.
    """

    ZONE_THRESHOLDS = [1.0, 1.8, 2.8, 100.0]
    uses_p_nb = True

    def __init__(self, alpha: float = 1.0) -> None:
        from sklearn.ensemble import HistGradientBoostingClassifier

        lr = max(0.01, min(0.20, 0.05 / max(alpha, 0.1)))
        _params = dict(
            learning_rate=lr,
            max_depth=4,
            min_samples_leaf=12,
            l2_regularization=0.1,
            early_stopping=True,
            validation_fraction=0.15,
            n_iter_no_change=20,
            random_state=42,
        )
        self._clf = HistGradientBoostingClassifier(max_iter=400, **_params)
        self._clf_low = HistGradientBoostingClassifier(max_iter=250, **_params)
        self._clf_mid = HistGradientBoostingClassifier(max_iter=250, **_params)
        self._clf_high = HistGradientBoostingClassifier(max_iter=250, **_params)
        self._zone_fitted = False
        self._zone_bounds_: list[Any] = list(self.ZONE_THRESHOLDS)
        self.coef_model_: float = 0.5
        self.coef_market_: float = 0.5

    # ------------------------------------------------------------------
    def _build_X(
        self,
        p_model: np.ndarray,
        p_market: np.ndarray,
        odds_h: np.ndarray | None,
        p_mkt_draw: np.ndarray | None,
        p_nb: np.ndarray | None,
        fit: bool,
    ) -> np.ndarray:
        p_model = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
        logit_model = np.log(p_model / (1 - p_model))

        p_market = np.asarray(p_market, dtype=float)
        with np.errstate(all="ignore"):
            logit_mkt = np.where(
                np.isnan(p_market) | (p_market <= 0) | (p_market >= 1),
                np.nan,
                np.log(np.clip(p_market, 1e-6, 1 - 1e-6) / (1 - np.clip(p_market, 1e-6, 1 - 1e-6))),
            )
        diff = logit_model - np.where(np.isnan(logit_mkt), logit_model, logit_mkt)

        if odds_h is not None and not np.all(np.isnan(odds_h)):
            log_odds = np.log(np.clip(np.asarray(odds_h, dtype=float), 1.01, 20.0))
        else:
            log_odds = np.full(len(p_model), np.log(2.0))
        if fit:
            self._odds_h_mean_ = float(np.nanmean(log_odds))
            self._odds_h_std_ = float(np.nanstd(log_odds) + 1e-6)
        _m = getattr(self, "_odds_h_mean_", np.log(2.0))
        _s = getattr(self, "_odds_h_std_", 1.0)
        log_odds_norm = (log_odds - _m) / _s

        if p_mkt_draw is not None and not np.all(np.isnan(p_mkt_draw)):
            _pd = np.asarray(p_mkt_draw, dtype=float)
            if fit:
                self._pd_mean_ = float(np.nanmean(_pd))
                self._pd_std_ = float(np.nanstd(_pd) + 1e-6)
            pd_norm = (_pd - getattr(self, "_pd_mean_", 0.27)) / getattr(self, "_pd_std_", 1.0)
        else:
            pd_norm = np.zeros(len(p_model))

        if p_nb is not None and not np.all(np.isnan(p_nb)):
            pnb = np.clip(np.asarray(p_nb, dtype=float), 1e-6, 1 - 1e-6)
            logit_nb = np.log(pnb / (1 - pnb))
        else:
            logit_nb = logit_model  # neutro: sin NB == Poisson == modelo base

        return np.column_stack([logit_model, p_market, diff, log_odds_norm, pd_norm, logit_nb])

    @staticmethod
    def _fill_nan(X: np.ndarray) -> np.ndarray:
        for c in range(X.shape[1]):
            m = np.isnan(X[:, c])
            if m.any():
                X[m, c] = np.nanmean(X[:, c]) if not m.all() else 0.0
        return X

    # ------------------------------------------------------------------
    def fit(
        self,
        p_model: np.ndarray,
        p_market: np.ndarray,
        y_true: np.ndarray,
        odds_h: np.ndarray | None = None,
        p_mkt_draw: np.ndarray | None = None,
        p_nb: np.ndarray | None = None,
    ) -> "StackingEnsembleV2":
        X = self._fill_nan(self._build_X(p_model, p_market, odds_h, p_mkt_draw, p_nb, fit=True))
        y = np.asarray(y_true, dtype=float)

        with _single_threaded_blas():
            self._clf.fit(X, y)

        MIN_N = 60
        if odds_h is not None:
            oh = np.asarray(odds_h, dtype=float)
            valid = oh[~np.isnan(oh) & (oh > 1.0)]
            if len(valid) >= MIN_N * 3:
                p33 = max(1.40, min(float(np.percentile(valid, 33)), 2.20))
                p67 = max(p33 + 0.40, min(float(np.percentile(valid, 67)), 4.00))
                self._zone_bounds_ = [1.0, p33, p67, 100.0]
            lo1, lo2, lo3 = self._zone_bounds_[:3]
            for clf_z, (a, b) in [
                (self._clf_low, (lo1, lo2)),
                (self._clf_mid, (lo2, lo3)),
                (self._clf_high, (lo3, 1e6)),
            ]:
                zm = (oh >= a) & (oh < b)
                if zm.sum() >= MIN_N:
                    with _single_threaded_blas():
                        clf_z.fit(X[zm], y[zm])
            self._zone_fitted = True

        # Pesos informativos por permutation importance (misma convencion que V1)
        p_blend = self.predict(p_model, p_market, odds_h, p_mkt_draw, p_nb)
        bs_blend = brier_score(y, p_blend)
        gain_m = self._bs_without(0, X, y) - bs_blend
        gain_k = self._bs_without(1, X, y) - bs_blend
        tot = abs(gain_m) + abs(gain_k) + 1e-9
        self.coef_model_ = float(abs(gain_m) / tot)
        self.coef_market_ = float(abs(gain_k) / tot)
        logger.info(
            "StackingEnsembleV2: blend=%.5f | w_mod=%.2f w_mkt=%.2f",
            bs_blend,
            self.coef_model_,
            self.coef_market_,
        )
        return self

    def _bs_without(self, col: int, X: np.ndarray, y: np.ndarray) -> float:
        X2 = X.copy()
        X2[:, col] = np.nanmean(X2[:, col]) if not np.all(np.isnan(X2[:, col])) else 0.0
        return brier_score(y, self._clf.predict_proba(X2)[:, 1])

    def predict(
        self,
        p_model: np.ndarray,
        p_market: np.ndarray,
        odds_h: np.ndarray | None = None,
        p_mkt_draw: np.ndarray | None = None,
        p_nb: np.ndarray | None = None,
    ) -> np.ndarray:
        X = self._fill_nan(self._build_X(p_model, p_market, odds_h, p_mkt_draw, p_nb, fit=False))

        if self._zone_fitted and odds_h is not None:
            oh = np.asarray(odds_h, dtype=float)
            preds = self._clf.predict_proba(X)[:, 1].copy()
            lo1, lo2, lo3 = getattr(self, "_zone_bounds_", self.ZONE_THRESHOLDS)[:3]
            for clf_z, (a, b) in [
                (self._clf_low, (lo1, lo2)),
                (self._clf_mid, (lo2, lo3)),
                (self._clf_high, (lo3, 1e6)),
            ]:
                zm = (oh >= a) & (oh < b)
                if zm.sum() > 0:
                    with suppress(Exception):
                        preds[zm] = clf_z.predict_proba(X[zm])[:, 1]
            return cast(np.ndarray, preds)
        return cast(np.ndarray, self._clf.predict_proba(X)[:, 1])
