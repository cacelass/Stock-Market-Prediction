"""Dynamic market embedding as candidate regime features (PAPER-0555).

Adaptación *estrecha* de He et al. (arXiv 2501.17992v1): la parte
transferible del paper es la idea de un embedding dinámico de baja
dimensión del estado del mercado. **No** se adopta el asignador RL de
500 acciones ni el meta-learning online del paper: aquí el embedding es
solo un conjunto de features candidatas de régimen, a aceptar únicamente
si mejora la validación walk-forward purgada del caller (p. ej. el RF en
``inversion/backtest/walk_forward_backtest.py``). No está cableado a
``FEATURE_COLS`` ni al entrenamiento por defecto en este cambio.

Qué calcula: PCA rodante sobre un panel de retornos (T x K). En cada
periodo ``t`` las cargas se re-ajustan *solo* con la ventana trailing que
termina en ``t`` (ventana rodante de ``window`` filas o ventana expansiva
desde el inicio) y la coordenada de embedding de ``t`` es el score de esa
fila bajo esas cargas. La trayectoria resultante es un embedding dinámico:
las cargas evolucionan con el tiempo y las coordenadas reflejan esa
evolución. Se usa ``numpy.linalg.svd`` (sin sklearn) por determinismo.

Relación con el trabajo vecino (complementario, no duplicado):

- ``inversion/features/factor_rrqr.py`` (``RRQRFactors``): extracción de
  factor común por RRQR sobre autocovarianzas aumentadas, ajustada una
  sola vez sobre el train y *congelada* después (``transform`` nunca
  re-ajusta; invarianza por lote). Este módulo no congela nada: re-ajusta
  las cargas en cada ``t`` sobre su ventana trailing.
- ``inversion/regime/temporal_clustering.py``: estados *discretos* del
  mercado agrupando (KMeans) vectores de correlación de ventanas rodantes
  contra centroides aprendidos globalmente. Este módulo produce
  coordenadas *continuas* de nivel/retorno, sin clustering ni centroides.

Contrato past-only (lo que este módulo garantiza):

- La fila ``t`` de la salida depende únicamente de las filas ``<= t`` del
  panel (la ventana de ajuste incluye la propia fila ``t``; nunca el
  futuro). Alterar filas futuras no cambia el pasado, por construcción.
- Las primeras ``window - 1`` filas son warmup (NaN) con los valores por
  defecto. ``min_periods`` cuenta filas *finitas* de la ventana de ajuste:
  las filas no finitas se descartan del ajuste y una fila ``t`` no finita
  produce NaN en ``t``.
- Signo determinista: en cada re-ajuste, la carga de mayor magnitud de
  cada componente se fuerza a positiva (la misma convención que
  ``factor_rrqr``), para que el signo no salte entre refits idénticos.

Limitaciones honestas: la normalización de signo no evita que componentes
con varianzas parecidas se intercambien de orden o roten entre refits
vecinos; la continuidad de la trayectoria no está garantizada cuando los
eigenvalores se cruzan. Por eso estas columnas son candidatas a screening
walk-forward purgado, no una feature de régimen validada.

Paneles degenerados: un panel más corto que ``min_periods`` devuelve un
DataFrame todo-NaN con el índice y las dimensiones pedidas (sin excepción);
un panel constante produce embedding 0 tras el warmup (centrado nulo,
escala saneada a 1.0) y varianza explicada 0; ``n_components`` mayor que el
número de tickers se recorta al universo disponible.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = ["rolling_market_embedding"]


def _as_panel(panel: pd.DataFrame | np.ndarray) -> tuple[np.ndarray, pd.Index | None]:
    """(array float 2D, index) desde un DataFrame o un array-like."""
    if isinstance(panel, pd.DataFrame):
        values = panel.to_numpy(dtype=float, copy=False)
        index = panel.index
    else:
        values = np.asarray(panel, dtype=float)
        index = pd.RangeIndex(values.shape[0]) if values.ndim == 2 else None
    if values.ndim != 2:
        raise ValueError(f"el panel debe ser 2D (T x K); recibido shape={values.shape!r}")
    if values.shape[1] < 1:
        raise ValueError("el panel necesita al menos 1 columna (ticker)")
    return values, index


def _validate_int(name: str, value: int, minimum: int) -> int:
    if int(value) != value or int(value) < minimum:
        raise ValueError(f"{name} debe ser un entero >= {minimum}; recibido {value!r}")
    return int(value)


def _fit_trailing_loadings(
    fit_values: np.ndarray, n_components: int, standardize: bool
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """PCA (SVD) de una ventana de ajuste ya finita.

    Devuelve ``(mean, scale, loadings, explained_variance_ratio)`` con
    ``loadings`` de forma (K x p), p <= n_components, columnas ortonormales
    con la carga de mayor magnitud forzada a positiva, y el ratio de
    varianza explicada por componente (0.0 si la ventana es constante).
    """
    n_rows, n_cols = fit_values.shape
    mean = fit_values.mean(axis=0)
    if standardize and n_rows > 1:
        scale = fit_values.std(axis=0, ddof=1)
        # Umbral relativo a |mean| (mismo saneamiento que factor_rrqr): sin
        # él, la std de una columna (casi) constante es error de redondeo y
        # al dividir se amplifica a O(1).
        threshold = 1e-12 * np.maximum(1.0, np.abs(mean))
        scale = np.where(np.isfinite(scale) & (scale > threshold), scale, 1.0)
    else:
        scale = np.ones(n_cols)
    z = (fit_values - mean) / scale

    p_max = min(int(n_components), n_cols)
    try:
        _, singular, vt = np.linalg.svd(z, full_matrices=False)
    except np.linalg.LinAlgError:  # pragma: no cover - SVD sin converger
        return mean, scale, np.zeros((n_cols, p_max)), np.zeros(p_max)

    p = min(p_max, vt.shape[0])
    loadings = np.array(vt.T[:, :p], dtype=float)
    # Signo determinista: la carga de mayor magnitud de cada componente > 0.
    for j in range(p):
        pivot_row = int(np.argmax(np.abs(loadings[:, j])))
        if loadings[pivot_row, j] < 0:
            loadings[:, j] = -loadings[:, j]

    total = float(singular @ singular)
    if total > 0 and np.isfinite(total):
        evr = (singular[:p] ** 2) / total
    else:
        evr = np.zeros(p)
    return mean, scale, loadings, evr


def rolling_market_embedding(
    panel: pd.DataFrame | np.ndarray,
    window: int = 60,
    n_components: int = 2,
    *,
    mode: str = "rolling",
    min_periods: int | None = None,
    standardize: bool = True,
    include_explained_variance: bool = False,
) -> pd.DataFrame:
    """Embedding dinámico de mercado por PCA rodante/expansiva (past-only).

    Parámetros:
        panel: DataFrame (T x K) de retornos con índice temporal, o array
            2D equivalente (la salida usa entonces un RangeIndex).
        window: tamaño de la ventana trailing de ajuste en modo rolling
            (y warmup por defecto en ambos modos). Entero >= 2.
        n_components: coordenadas devueltas; se recorta al número de
            columnas del panel si es mayor.
        mode: ``"rolling"`` (ajuste sobre las últimas ``window`` filas
            hasta ``t``) o ``"expanding"`` (ajuste sobre todas las filas
            hasta ``t``).
        min_periods: filas finitas mínimas en la ventana de ajuste para
            emitir coordenada; por defecto, ``window``. En modo rolling no
            puede superar ``window``.
        standardize: centrar y escalar cada columna con la media/std de la
            ventana de ajuste (columnas constantes: escala 1.0).
        include_explained_variance: si True, añade una columna
            ``market_emb{j}_evr`` por componente con la fracción de
            varianza de la ventana de ajuste explicada por ese componente
            en ``t`` (descriptiva in-window, no validación).

    Devuelve un DataFrame (T x p) con el mismo índice que ``panel``,
    columnas ``market_emb{j}``, y las filas de warmup en NaN. Un panel más
    corto que ``min_periods`` devuelve todo NaN (sin excepción).
    """
    window = _validate_int("window", window, 2)
    n_components = _validate_int("n_components", n_components, 1)
    mode = str(mode).lower()
    if mode not in ("rolling", "expanding"):
        raise ValueError(f"mode debe ser 'rolling' o 'expanding'; recibido {mode!r}")
    if min_periods is None:
        min_periods = window
    min_periods = _validate_int("min_periods", min_periods, 2)
    if mode == "rolling" and min_periods > window:
        raise ValueError("en modo rolling, min_periods no puede superar window")

    values, index = _as_panel(panel)
    n_rows, n_cols = values.shape
    p_eff = min(n_components, n_cols)

    out = np.full((n_rows, p_eff), np.nan)
    evr_out = np.full((n_rows, p_eff), np.nan) if include_explained_variance else None

    for t in range(n_rows):
        start = 0 if mode == "expanding" else max(0, t - window + 1)
        if t - start + 1 < min_periods:
            continue
        if not np.isfinite(values[t]).all():
            continue
        fit_slice = values[start : t + 1]
        fit_values = fit_slice[np.isfinite(fit_slice).all(axis=1)]
        if fit_values.shape[0] < min_periods:
            continue

        mean, scale, loadings, evr = _fit_trailing_loadings(
            fit_values, p_eff, standardize
        )
        p_t = loadings.shape[1]
        if p_t == 0:
            continue
        z_t = (values[t] - mean) / scale
        out[t, :p_t] = z_t @ loadings
        if evr_out is not None:
            evr_out[t, :p_t] = evr

    columns = [f"market_emb{j}" for j in range(p_eff)]
    if evr_out is not None:
        columns += [f"market_emb{j}_evr" for j in range(p_eff)]
        data = np.hstack([out, evr_out]) if n_rows else np.empty((0, 2 * p_eff))
    else:
        data = out
    return pd.DataFrame(data, columns=columns, index=index)
