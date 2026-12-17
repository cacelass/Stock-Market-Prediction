"""Rank-revealing QR common-factor features (PAPER-0665, arXiv 1811.11302v1).

Adaptación *estrecha* de la tesis de Manohar (2018): en un panel de retornos
``y_n = Q f_n + eps_n`` se forma la matriz aumentada de autocovarianzas
``M = [Sigma(l1), Sigma(l2), ...]`` y el rango numérico de ``M`` vía RRQR
propone la dimensión ``p`` del factor común y una base ortonormal de las
cargas ``Q``. No se adopta el método de la tesis en bloque (es extracción
descriptiva, no un predictor supervisado): aquí el resultado es solo una
feature candidata para el RF, sujeta a validación walk-forward y a mostrar
lift frente a PCA / retorno equiponderado; si no lo muestra, se descarta.

Desviación deliberada respecto a la tesis: por defecto ``lags=(0, 1, 2)``
incluye la autocovarianza contemporánea (lag 0). Con solo lags >= 1 un shock
común contemporáneo sin autocorrelación es irrecuperable; ``lags=(1, 2, 3)``
reproduce la variante de la tesis cuando el factor es autocorrelado.

Contrato past-only (lo que este módulo garantiza y lo que no):

- ``fit`` estima *solo* con el panel de entrenamiento que recibe: media,
  escala, rango y cargas quedan congelados en el objeto.
- ``transform`` aplica esa descomposición congelada a cualquier panel
  posterior; nunca re-ajusta. La fila ``i`` de la salida no depende de
  ninguna otra fila del panel transformado (invarianza por lote).
- La disciplina walk-forward es responsabilidad del caller: ajustar en la
  ventana de entrenamiento de cada fold y transformar validación/futuro.
  Ajustar con datos que incluyen el futuro invalida el contrato, y este
  módulo no puede impedirlo.

Espacio de trabajo: todo se calcula sobre retornos *estandarizados* con la
media/escala del train (``z = (x - mean_) / scale_``). Por tanto ``loadings_``
(K x p, columnas ortonormales) vive en espacio estandarizado, y las features
de ``transform`` (scores de factor, componente común y residuo por ticker)
están también en unidades estandarizadas, no en retornos crudos.

Selección de rango (heurística, acotada): si ``n_factors`` es explícito se
usa, recortado a ``[0, K]``. Si no, se toma el "codo" de ``|diag(R)|`` de la
RRQR (mayor caída relativa sucesiva) sin exceder el número de entradas de
``diag(R)`` por encima de ``rtol * |R_00|`` ni ``max_rank``. En un panel sin
factor común fuerte el codo puede ser espurio; por eso el caller debe fijar
``n_factors``/``max_rank`` o validar el lift walk-forward antes de usarlo.

Rank 0 (panel constante o ``n_factors=0``): no hay columnas de factor ni de
componente común; ``transform`` devuelve solo los residuos (= ``z``).

Usa ``scipy.linalg.qr`` con pivoting si scipy está disponible (es dependencia
directa del proyecto); en su defecto, una RRQR simple por Gram-Schmidt con
pivoteo greedy sobre normas residuales + ``numpy.linalg.qr``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd

try:  # scipy es dependencia directa (pyproject) pero no se asume en el import.
    from scipy.linalg import qr as _scipy_qr

    _HAS_SCIPY = True
except Exception:  # pragma: no cover - entorno sin scipy
    _scipy_qr = None
    _HAS_SCIPY = False

__all__ = ["RRQRFactors", "compare_rrqr_pca"]


# ── Utilidades internas ────────────────────────────────────────────────────


def _as_panel(
    panel: pd.DataFrame | np.ndarray,
    expected_tickers: Sequence[Any] | None = None,
) -> tuple[np.ndarray, list[Any], pd.Index | None]:
    """(array float 2D, tickers, index) desde un DataFrame o un array-like."""
    tickers: list[Any] | None
    if isinstance(panel, pd.DataFrame):
        tickers = list(panel.columns)
        index = panel.index
        values = panel.to_numpy(dtype=float, copy=False)
    else:
        values = np.asarray(panel, dtype=float)
        tickers = list(expected_tickers) if expected_tickers is not None else None
        index = None
    if values.ndim != 2:
        raise ValueError(f"el panel debe ser 2D (T x K); recibido shape={values.shape!r}")
    if tickers is None:
        tickers = list(range(values.shape[1]))
    return values, tickers, index


def _standardize_fit(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Media/escala del train; escala de una columna constante pasa a 1.0.

    El umbral es relativo a |mean| (mínimo 1e-12): sin él, la std de una
    columna constante es puro error de redondeo (~1e-18) y al dividir por
    ella el ruido de coma flotante se amplifica a O(1).
    """
    mean = np.nanmean(values, axis=0)
    if values.shape[0] > 1:
        scale = np.nanstd(values, axis=0, ddof=1)
    else:  # ya validado >1 fila en fit; defensivo
        scale = np.ones(values.shape[1])
    threshold = 1e-12 * np.maximum(1.0, np.abs(mean))
    scale = np.where(np.isfinite(scale) & (scale > threshold), scale, 1.0)
    return mean, scale


def _augmented_autocovariance(z: np.ndarray, lags: Sequence[int]) -> np.ndarray:
    """M = [Sigma(l) for l in lags], Sigma(l) = E[z_{n+l} z_n^T] (K x K)."""
    t, _ = z.shape
    blocks = []
    for lag in lags:
        if lag == 0:
            blocks.append(z.T @ z / t)
        else:
            blocks.append(z[lag:].T @ z[:-lag] / (t - lag))
    return np.hstack(blocks)


def _rrqr(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """QR con pivoting de columnas -> (Q (K,K), diag(R) (K,), pivotes)."""
    if _HAS_SCIPY:
        q_mat, r_mat, piv = _scipy_qr(matrix, pivoting=True, mode="full")
        return q_mat, np.abs(np.diag(r_mat)), np.asarray(piv)
    # Fallback simple: orden greedy por norma residual (Gram-Schmidt) y QR.
    work = matrix.copy()
    _, n_cols = work.shape
    remaining = list(range(n_cols))
    order = []
    for _ in range(min(matrix.shape[0], n_cols)):
        norms = [float(np.dot(work[:, j], work[:, j])) for j in remaining]
        pick = remaining[int(np.argmax(norms))]
        order.append(pick)
        remaining.remove(pick)
        col = work[:, pick]
        norm = float(np.linalg.norm(col))
        if norm <= 0:
            break
        q_col = col / norm
        work = work - np.outer(q_col, q_col @ work)
        work[:, pick] = 0.0
    order.extend(remaining)
    q_mat, r_mat = np.linalg.qr(matrix[:, order], mode="complete")
    return q_mat, np.abs(np.diag(r_mat)), np.asarray(order)


def _select_rank(diag_abs: np.ndarray, rtol: float, max_rank: int | None) -> int:
    """Codo de |diag(R)| acotado por umbral rtol y por max_rank (ver docstring)."""
    k = len(diag_abs)
    if k == 0 or not np.isfinite(diag_abs[0]) or diag_abs[0] <= 0:
        return 0
    limit = k if max_rank is None else max(0, min(int(max_rank), k))
    if limit == 0:
        return 0
    if limit == 1:
        return 1
    above = int(np.sum(diag_abs[:limit] > rtol * diag_abs[0]))
    above = max(above, 1)
    # Mayor caída logarítmica sucesiva dentro de [1, limit-1] -> rank candidato.
    head = diag_abs[:limit]
    with np.errstate(divide="ignore", invalid="ignore"):
        log_diag = np.log(np.where(head > 0, head, np.nan))
    drops = log_diag[:-1] - log_diag[1:]
    if not np.any(np.isfinite(drops)):
        return min(above, limit)
    elbow = int(np.nanargmax(drops)) + 1
    return int(min(max(elbow, 1), above, limit))


def _aligned_values(
    panel: pd.DataFrame | np.ndarray, tickers: Sequence[Any]
) -> tuple[np.ndarray, pd.Index | None]:
    """Array (T,K) en el orden de ``tickers`` del fit; valida el conjunto."""
    if isinstance(panel, pd.DataFrame):
        if set(panel.columns) != set(tickers) or len(panel.columns) != len(tickers):
            raise ValueError(
                "las columnas del panel no coinciden con los tickers del fit: "
                f"{list(panel.columns)!r} != {list(tickers)!r}"
            )
        values = panel.loc[:, tickers].to_numpy(dtype=float, copy=False)
        index = panel.index
    else:
        values = np.asarray(panel, dtype=float)
        if values.ndim != 2:
            raise ValueError(f"el panel debe ser 2D (T x K); recibido shape={values.shape!r}")
        if values.shape[1] != len(tickers):
            raise ValueError(
                f"el panel tiene {values.shape[1]} columnas; el fit espera {len(tickers)}"
            )
        index = None
    return values, index


# ── Estimador ──────────────────────────────────────────────────────────────


class RRQRFactors:
    """Factor común RRQR apto como feature candidata (fit train, transform).

    Parámetros:
        lags: retardos de la matriz aumentada de autocovarianzas.
        rtol: umbral relativo de ``|diag(R)|`` para acotar el rango automático.
        max_rank: tope del rango automático (``None`` = K). Con ``n_factors``
            explícito manda ese valor (recortado a [0, K]).
        n_factors: rango explícito; ``None`` = selección automática por codo.

    Atributos tras ``fit``: ``tickers_``, ``mean_``, ``scale_``,
    ``loadings_`` (K x p), ``rank_``, ``r_diag_`` (ratios |R_ii|/|R_00|, o
    ceros si |R_00| = 0), ``pivots_``.
    """

    def __init__(
        self,
        lags: Sequence[int] = (0, 1, 2),
        rtol: float = 0.05,
        max_rank: int | None = None,
        n_factors: int | None = None,
    ) -> None:
        lags = tuple(int(lag) for lag in lags)
        if not lags or any(lag < 0 for lag in lags):
            raise ValueError("lags debe ser una secuencia no vacía de enteros >= 0")
        if n_factors is not None and (int(n_factors) != n_factors or int(n_factors) < 0):
            raise ValueError("n_factors debe ser un entero >= 0 o None")
        self.lags = lags
        self.rtol = float(rtol)
        self.max_rank = max_rank
        self.n_factors = None if n_factors is None else int(n_factors)
        self._fitted = False

    # -- fit ---------------------------------------------------------------

    def fit(self, panel: pd.DataFrame | np.ndarray) -> RRQRFactors:
        values, tickers, _ = _as_panel(panel)
        finite = np.isfinite(values).all(axis=1)
        values = values[finite]
        if values.shape[0] <= max(self.lags):
            raise ValueError(
                f"se necesitan más de {max(self.lags)} filas finitas para ajustar; "
                f"recibidas {values.shape[0]}"
            )
        if values.shape[1] < 1:
            raise ValueError("el panel necesita al menos 1 columna (ticker)")

        mean, scale = _standardize_fit(values)
        z = (values - mean) / scale

        q_mat, diag_abs, pivots = _rrqr(_augmented_autocovariance(z, self.lags))
        if self.n_factors is not None:
            rank = min(self.n_factors, values.shape[1])
        elif diag_abs[0] <= 1e-12 or not np.isfinite(diag_abs[0]):
            rank = 0
        else:
            rank = _select_rank(diag_abs, self.rtol, self.max_rank)

        loadings = np.array(q_mat[:, :rank], dtype=float) if rank > 0 else np.zeros((values.shape[1], 0))
        # Signo determinista: el elemento de mayor |valor| de cada carga > 0.
        for j in range(rank):
            pivot_row = int(np.argmax(np.abs(loadings[:, j])))
            if loadings[pivot_row, j] < 0:
                loadings[:, j] = -loadings[:, j]

        self.tickers_ = tickers
        self.mean_ = mean
        self.scale_ = scale
        self.loadings_ = loadings
        self.rank_ = int(rank)
        self.r_diag_ = (
            diag_abs / diag_abs[0]
            if len(diag_abs) and diag_abs[0] > 0 and np.isfinite(diag_abs[0])
            else np.zeros_like(diag_abs)
        )
        self.pivots_ = pivots
        self._fitted = True
        return self

    # -- transform -----------------------------------------------------------

    def _check_fitted(self) -> None:
        if not self._fitted:
            raise RuntimeError("RRQRFactors no ajustado: llama a fit(panel) primero")

    def factor_scores(self, panel: pd.DataFrame | np.ndarray) -> pd.DataFrame:
        """Scores de factor como DataFrame (T x p), con la descomposición del fit."""
        self._check_fitted()
        values, index = _aligned_values(panel, self.tickers_)
        z = (values - self.mean_) / self.scale_
        scores = z @ self.loadings_ if self.rank_ > 0 else z[:, :0]
        columns = [f"rrqr_factor_{j}" for j in range(self.rank_)]
        return pd.DataFrame(scores, columns=columns, index=index)

    def transform(self, panel: pd.DataFrame | np.ndarray) -> pd.DataFrame:
        """Panel -> features listas para el RF (ver docstring del módulo).

        Columnas: ``rrqr_factor_{j}`` (j < rank), y por ticker
        ``rrqr_common__{ticker}`` (componente común reconstruido) y
        ``rrqr_residual__{ticker}`` (``z - común``), en espacio estandarizado
        del train. Con rank 0 solo hay residuos. Nunca re-ajusta.
        """
        self._check_fitted()
        values, index = _aligned_values(panel, self.tickers_)
        z = (values - self.mean_) / self.scale_
        columns = {}
        if self.rank_ > 0:
            scores = z @ self.loadings_
            common = scores @ self.loadings_.T
            for j in range(self.rank_):
                columns[f"rrqr_factor_{j}"] = scores[:, j]
        else:
            common = np.zeros_like(z)
        residual = z - common
        for i, ticker in enumerate(self.tickers_):
            if self.rank_ > 0:
                columns[f"rrqr_common__{ticker}"] = common[:, i]
            columns[f"rrqr_residual__{ticker}"] = residual[:, i]
        return pd.DataFrame(columns, index=index)

    def fit_transform(self, panel: pd.DataFrame | np.ndarray) -> pd.DataFrame:
        return self.fit(panel).transform(panel)


# ── Comparación con el baseline PCA/EVD ────────────────────────────────────


def compare_rrqr_pca(
    panel: pd.DataFrame | np.ndarray,
    lags: Sequence[int] = (0, 1, 2),
    rtol: float = 0.05,
    max_rank: int | None = None,
) -> dict[str, Any]:
    """RRQR frente a PCA sobre el mismo panel estandarizado (solo train).

    Devuelve un dict con ``rrqr_rank``, la fracción de varianza explicada por
    las primeras ``rrqr_rank`` componentes PCA (``pca_explained_variance``) y
    ``factor1_abs_corr`` = |corr| entre el primer factor RRQR y PC1 en el
    propio panel (``None`` si el rango RRQR es 0). Es una comparación
    descriptiva in-sample: que ambos coincidan no dice nada sobre lift
    predictivo, que solo se mide walk-forward.
    """
    values, _, _ = _as_panel(panel)
    finite = np.isfinite(values).all(axis=1)
    values = values[finite]
    if values.shape[0] <= max(lags):
        raise ValueError("panel insuficiente para comparar RRQR/PCA")
    estimator = RRQRFactors(lags=lags, rtol=rtol, max_rank=max_rank).fit(values)
    mean, scale = _standardize_fit(values)
    z = (values - mean) / scale

    cov = z.T @ z / z.shape[0]
    eigenvalues, eigenvectors = np.linalg.eigh(cov)
    order = np.argsort(eigenvalues)[::-1]
    eigenvalues = np.clip(eigenvalues[order], 0, None)
    total = eigenvalues.sum()
    explained = eigenvalues / total if total > 0 else np.zeros_like(eigenvalues)

    rank = estimator.rank_
    factor1_corr = None
    if rank > 0:
        rrqr_scores = z @ estimator.loadings_[:, 0]
        pc1_scores = z @ eigenvectors[:, order[0]]
        if np.std(rrqr_scores) > 0 and np.std(pc1_scores) > 0:
            factor1_corr = float(abs(np.corrcoef(rrqr_scores, pc1_scores)[0, 1]))
    return {
        "rrqr_rank": int(rank),
        "pca_explained_variance": float(explained[:rank].sum()) if rank > 0 else 0.0,
        "factor1_abs_corr": factor1_corr,
        "pca_explained_variance_ratio": [float(v) for v in explained],
    }
