# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Features xG estructurales anti-leakage (LIT-008).

Contexto
--------
El pipeline NO dispone de columnas de tiro/presión/xG real por partido (los
parquets pooled y los CSVs crudos solo traen goles FT/HT y cuotas). La vía
honesta para derivar "xG" como feature PRE-MATCH es la estructural: la
esperanza de goles del modelo Poisson-Dixon-Coles estimado a APERTURA, tal y
como ya lo hace el devig de LIT-003 (``devig_optimizado(method="dc")``), que
devuelve λ_home, λ_away y ρ por partido.

Este módulo expone:

* ``xG_structural_from_odds`` — ajusta (λ_home, λ_away) con la información de
  APERTURA del mercado AH (AvgAHH/AvgAHA) y del 1X2 pre-match
  (mkt_pinn_h/d/a), partiendo del fit DC de LIT-003. Con AH ausente degrada al
  fit 1X2-only (mismo contract que ``devig_optimizado``). CERO leakage:
  solo cuotas sincrónicas con la decisión AH del pipeline (apertura); el
  cierre nunca entra.
* ``derive_xg_features`` — feature fila a fila (dict → dict) con las 5
  columnas OFF-CONTRACT: ``f_rec_xg_home``, ``f_rec_xg_away``,
  ``f_rec_xg_diff``, ``f_rec_cs_home``, ``f_rec_cs_away`` (clean-sheet
  Poisson: P(0 goles del rival) = exp(-λ_rival)). NaN-safe: cualquier input
  inválido produce NaN sin lanzar.
* ``add_xg_structural_features`` — helper vectorizado sobre DataFrame usada
  por el backtest OOS (scripts/compare_ah_xg.py).

Política verde (LIT-005/006/007): las columnas NO entran en
``get_feature_columns()`` (contrato de entrenamiento) ni en defaults; la
ganancia OOS se mide side-by-side antes de decidir nada.

Estado
------
DEPRECATED y sin dependencia viva: ``inversion.betting`` (``asian_handicap``,
``ev_calculator``, ``odds_conversion``) ya no existe en el árbol. El código se
conserva como referencia; el import está guardado y las funciones que lo
necesitan lanzan ``RuntimeError`` con un mensaje explícito en vez de romper el
import del módulo. La vía viva es ``inversion.features.market_features``.
"""
from __future__ import annotations

import logging
from typing import Mapping, Any
import numpy as np
import pandas as pd

# DEPRECATED: depende de 'inversion.betting', retirado del árbol. Si el import
# falla, el módulo sigue importándose y las funciones dependientes lanzan
# RuntimeError (ver _require_betting).
_BETTING_IMPORT_ERROR: ImportError | None
try:
    from inversion.betting.asian_handicap import devig_ah_odds
    from inversion.betting.ev_calculator import implied_prob_shin
    from inversion.betting.odds_conversion import (
        _DC_LAM_MAX,
        _DC_LAM_MIN,
        _dc_1x2_from_matrix,
        _dc_joint_matrix,
        devig_optimizado,
    )

    _BETTING_IMPORT_ERROR = None
    _LAM_MIN, _LAM_MAX = float(_DC_LAM_MIN), float(_DC_LAM_MAX)
except ImportError as _exc:  # pragma: no cover - el módulo ya no existe en el árbol
    _BETTING_IMPORT_ERROR = _exc
    _LAM_MIN, _LAM_MAX = float("nan"), float("nan")


def _require_betting() -> None:
    """Falla con un error claro si falta la dependencia retirada ``inversion.betting``."""
    if _BETTING_IMPORT_ERROR is not None:
        raise RuntimeError(
            "xg_structural está DEPRECATED y requiere el módulo retirado "
            f"'inversion.betting' (import falló: {_BETTING_IMPORT_ERROR}). "
            "Usa inversion.features.market_features en su lugar."
        )


logger = logging.getLogger(__name__)

# Columnas de la feature additiva (OFF del contrato de entrenamiento).
XG_FEATURE_COLUMNS: tuple[str, ...] = (
    "f_rec_xg_home",
    "f_rec_xg_away",
    "f_rec_xg_diff",
    "f_rec_cs_home",
    "f_rec_cs_away",
)

# Claves por defecto para localizar las cuotas de APERTURA en una fila.
DEFAULT_AH_KEYS: tuple[str, str] = ("AvgAHH", "AvgAHA")
DEFAULT_ODDS_1X2_KEYS: tuple[str, str, str] = ("mkt_pinn_h", "mkt_pinn_d", "mkt_pinn_a")
DEFAULT_HANDICAP_KEY = "AHh"

_ODDS_EPS = 1e-9


def _to_float(value: object) -> float:
    """Conversión robusta a float; NaN si el valor no es convertible."""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return float("nan")
    return f


def _valid_odds(*values: float) -> bool:
    return all(np.isfinite(v) and v > 1.0 for v in values)


def structural_ah_cover(lh: float, la: float, rho: float, handicap: float, n: int = 11) -> float:
    """P(local cubre handicap AH) desde la matriz DC estructural.

    Para una línea dada se usa la convención del mercado AH:
      A = P(margin + h > 0)  (win)
      B = P(margin + h == 0) (push → devuelven stake)
      p_cover = A + 0.5·B   (fracción de éxito esperada, Brier-consistente).
    Las líneas quarter (±0.25, ±0.75) promedian sus dos mitades
    (h-0.25, h+0.25), coherente con AH_QUARTER_SPLIT y con LIT-003.
    """
    _require_betting()
    M = _dc_joint_matrix(lh, la, rho, n=n)
    diff_grid = np.arange(n)[:, None] - np.arange(n)[None, :]

    def ab(h: float) -> tuple[float, float]:
        pos = diff_grid + h > 0
        push = diff_grid + h == 0
        return float(M[pos].sum()), float(M[push].sum())

    quarter = (np.isfinite(handicap) and round(abs(float(handicap) * 4.0)) % 2 == 1)
    if quarter:
        a1, b1 = ab(handicap - 0.25)
        a2, b2 = ab(handicap + 0.25)
        return 0.5 * (a1 + a2) + 0.25 * (b1 + b2)
    a, b = ab(handicap)
    return a + 0.5 * b


def xG_structural_from_odds(
    odds_ah_h: float,
    odds_ah_a: float,
    odds_1x2: tuple[float, float, float] | list[float] | np.ndarray,
    *,
    handicap: float = 0.0,
    max_goals: int = 10,
    rho0: float = -0.08,
    ah_weight: float = 1.0,
    ridge_weight: float = 0.05,
    maxiter: int = 80,
) -> dict[str, Any]:
    """xG estructural (λ_home, λ_away, ρ) desde cuotas de APERTURA.

    Reutiliza el fit Dixon-Coles de LIT-003 (``devig_optimizado(method="dc")``)
    sobre el 1X2 pre-match (Pinnacle) y lo refina con la cuota AH de apertura:
    se minimiza el error cuadrático entre los marginales 1X2 de la matriz DC y
    el devig Shin 1X2, más el error entre P(local cubre | λ, ρ, handicap) y el
    devig Shin AH, con un ridge suave hacia el fit 1X2-only.

    Args:
        odds_ah_h: cuota AH apertura del local (AvgAHH).
        odds_ah_a: cuota AH apertura del visitante (AvgAHA).
        odds_1x2:  cuotas 1X2 pre-match (mkt_pinn_h, mkt_pinn_d, mkt_pinn_a).
        handicap:  línea AH en perspectiva local (AHh). Solo afecta a la señal
                   AH (P(cubre)); el fit 1X2 es independiente.
        max_goals: goles máximos por equipo (matriz (max_goals+1)², 11x11 por
                   defecto igual que el devig DC de LIT-003).
        rho0:      prior de correlación baja-puntuación para el fit DC.
        ah_weight: peso de la señal AH en la refinación (0 ⇒ fit 1X2-only).
        ridge_weight: peso del ridge hacia el fit 1X2-only (estabilidad).
        maxiter:   iteraciones máximas de la refinación L-BFGS-B.

    Returns:
        dict con lambda_home/lambda_away/rho finales y diagnóstico
        (p_cover_market, p_cover_model, lambdas 1X2-only, converged, residual).

    Raises:
        ValueError: si el 1X2 pre-match no es finito/>1 (no hay base estructural).
        RuntimeError: si falta la dependencia retirada ``inversion.betting``.
        Con AH ausente/inválido degrada al fit 1X2-only (ah_used=False), sin error.
    """
    _require_betting()
    o1 = tuple(float(x) for x in odds_1x2)
    if not _valid_odds(*o1):
        raise ValueError(
            "xG_structural_from_odds: cuotas 1X2 de apertura inválidas (NaN o <= 1.0)."
        )

    # ── Fit DC de LIT-003 sobre el 1X2 pre-match ─────────────────────────────
    probs_1x2, det = devig_optimizado(
        o1[0], o1[1], o1[2], method="dc", max_goals=max_goals, rho0=rho0,
        return_details=True,
    )
    lh0 = float(det["lambda_home"])
    la0 = float(det["lambda_away"])
    rho = float(det["rho"])
    n_mat = int(det["matrix"].shape[0])

    # ── Señal AH de apertura (opcional: si falta, fit 1X2-only) ──────────────
    ah_valid = _valid_odds(float(odds_ah_h), float(odds_ah_a))
    p_ah = float("nan")
    if ah_valid:
        p_ah = float(devig_ah_odds(np.array([float(odds_ah_h), float(odds_ah_a)]))[0])

    lh_opt, la_opt, converged, residual = lh0, la0, False, float("nan")
    if ah_valid and ah_weight > 0.0:
        p_shin = np.asarray(implied_prob_shin(np.array(o1, dtype=float)), dtype=float)

        def _resid_zip(z: np.ndarray) -> float:
            lh, la = float(np.exp(z[0])), float(np.exp(z[1]))
            ph, pd_, pa = _dc_1x2_from_matrix(_dc_joint_matrix(lh, la, rho, n=n_mat))
            mse = (
                (ph - float(p_shin[0])) ** 2
                + (pd_ - float(p_shin[1])) ** 2
                + (pa - float(p_shin[2])) ** 2
                + ah_weight * (structural_ah_cover(lh, la, rho, handicap, n_mat) - p_ah) ** 2
                + ridge_weight * ((lh - lh0) ** 2 + (la - la0) ** 2)
            )
            return float(mse)

        from scipy.optimize import minimize

        try:
            res = minimize(
                _resid_zip,
                x0=np.array([np.log(lh0), np.log(la0)]),
                method="L-BFGS-B",
                bounds=[
                    (np.log(_LAM_MIN), np.log(_LAM_MAX)),
                    (np.log(_LAM_MIN), np.log(_LAM_MAX)),
                ],
                options={"maxiter": maxiter, "ftol": 1e-10},
            )
            lh_opt = float(np.clip(np.exp(res.x[0]), _LAM_MIN, _LAM_MAX))
            la_opt = float(np.clip(np.exp(res.x[1]), _LAM_MIN, _LAM_MAX))
            converged = bool(getattr(res, "success", False))
            residual = float(_resid_zip(np.array([np.log(lh_opt), np.log(la_opt)])))
        except Exception as exc:  # pragma: no cover - defensivo
            logger.warning("xG_structural: refinación AH falló, se usa fit 1X2: %s", exc)
            lh_opt, la_opt = lh0, la0

    p_cover_model = structural_ah_cover(lh_opt, la_opt, rho, handicap, n_mat)
    p_cover_1x2 = structural_ah_cover(lh0, la0, rho, handicap, n_mat)

    return {
        "method": "dc_ah" if (ah_valid and ah_weight > 0.0) else "dc_1x2",
        "lambda_home": round(float(lh_opt), 6),
        "lambda_away": round(float(la_opt), 6),
        "rho": round(float(rho), 6),
        "lambda_home_1x2": round(float(lh0), 6),
        "lambda_away_1x2": round(float(la0), 6),
        "rho_1x2": round(float(rho), 6),
        "ah_used": bool(ah_valid and ah_weight > 0.0),
        "p_cover_market": round(p_ah, 6) if np.isfinite(p_ah) else None,
        "p_cover_model": round(float(p_cover_model), 6),
        "p_cover_model_1x2": round(float(p_cover_1x2), 6),
        "converged": converged,
        "residual": round(residual, 8) if np.isfinite(residual) else None,
    }


def derive_xg_features(
    row: Mapping[str, object],
    *,
    ah_keys: tuple[str, str] = DEFAULT_AH_KEYS,
    odds_1x2_keys: tuple[str, str, str] = DEFAULT_ODDS_1X2_KEYS,
    handicap_key: str = DEFAULT_HANDICAP_KEY,
    **fit_kwargs: object,
) -> dict[str, float]:
    """Features xG estructurales de una fila (dict/Series) → dict.

    Devuelve las 5 columnas OFF-CONTRACT de ``XG_FEATURE_COLUMNS``. Nunca
    lanza por inputs inválidos (cuotas NaN/ausentes, fit fallido): producen NaN
    en las 5 features. Solo usa cuotas de APERTURA; las de cierre no forman
    parte del contrato (sin leakage estructural).

    Raises:
        RuntimeError: si falta la dependencia retirada ``inversion.betting``
            (no se enmascara como NaN: el módulo entero está DEPRECATED).
    """
    _require_betting()
    nan_feats = {k: float("nan") for k in XG_FEATURE_COLUMNS}
    try:
        odds_h = _to_float(row.get(ah_keys[0]))
        odds_a = _to_float(row.get(ah_keys[1]))
        o1x2 = tuple(_to_float(row.get(k)) for k in odds_1x2_keys)
        handicap = _to_float(row.get(handicap_key, 0.0))
        if not np.isfinite(handicap):
            handicap = 0.0
    except AttributeError:
        return nan_feats

    try:
        res = xG_structural_from_odds(odds_h, odds_a, o1x2, handicap=handicap, **fit_kwargs)
    except Exception:
        return nan_feats

    lh = float(res["lambda_home"])
    la = float(res["lambda_away"])
    return {
        "f_rec_xg_home": round(lh, 6),
        "f_rec_xg_away": round(la, 6),
        "f_rec_xg_diff": round(lh - la, 6),
        # Clean sheet Poisson: P(rival marca 0 goles) = exp(-λ_rival).
        "f_rec_cs_home": round(float(np.exp(-la)), 6),
        "f_rec_cs_away": round(float(np.exp(-lh)), 6),
    }


def add_xg_structural_features(df: pd.DataFrame, *, ah_keys: tuple[str, str] = DEFAULT_AH_KEYS,
                               odds_1x2_keys: tuple[str, str, str] = DEFAULT_ODDS_1X2_KEYS,
                               handicap_key: str = DEFAULT_HANDICAP_KEY,
                               **fit_kwargs: object) -> "pd.DataFrame":
    """Añade las 5 columnas ``f_rec_*`` a un DataFrame (usada por el backtest).

    NaN-safe por fila: las filas sin cuotas de apertura válidas quedan NaN.
    """
    _require_betting()
    out = df.copy()
    for k in XG_FEATURE_COLUMNS:
        out[k] = np.nan
    for i in out.index:
        feats = derive_xg_features(
            out.loc[i], ah_keys=ah_keys, odds_1x2_keys=odds_1x2_keys,
            handicap_key=handicap_key, **fit_kwargs,
        )
        for k, v in feats.items():
            out.at[i, k] = v
    return out
