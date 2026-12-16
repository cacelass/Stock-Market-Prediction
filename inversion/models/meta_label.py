"""models/meta_label.py — Meta-labeling (López de Prado) para filtrar y dimensionar una señal primaria débil.

El modelo primario decide *dirección*: P(subir >2% en 5d) >= umbral → entrar.
Un meta-modelo aprende una segunda pregunta, más fácil: *¿esta entrada concreta
sale rentable?* Se entrena solo con eventos de entrada pasados y su resultado
neto de coste, y su probabilidad se traduce en tamaño 0 / 0.5 / 1.

Qué NO hace: no crea edge de la nada. Si la señal primaria no tiene
información, filtrarla no puede inventarla; como mucho reduce el número de
trades. Cualquier mejora debe demostrarse walk-forward (train/test cronológico
con embargo >= horizonte), nunca con un split aleatorio.

Convenciones (documentadas y usadas por los tests):

- Señal en el cierre de la barra ``t``; entrada en la apertura de ``t+1`` (o en
  el cierre de ``t+1`` si ``prices`` no trae columna ``open``); salida en el
  cierre de ``t+horizon``. Así la etiqueta no mira más allá del horizonte que ya
  usa el target primario, y un embargo >= ``horizon`` entre train y test basta.
- Retorno neto = ``salida/entrada - 1 - 2*cost`` (ida y vuelta; ``cost`` es por
  lado, 0.0015 = 15 bps, la convención del repo).
- Etiqueta = 1 si el retorno neto > 0.
- Las features de contexto en ``t`` usan solo información hasta ``t`` (ventanas
  rolling inclusivas). La etiqueta es lo único que mira al futuro, y solo se
  usa para ajustar el meta-modelo en la parte de train.

Uso:
    ds = build_meta_dataset(proba, prices, horizon=5, threshold=0.6)
    train, test = ds.iloc[:train_end], ds.iloc[train_end:]
    meta = MetaLabelModel().fit(train[list(FEATURE_COLS)], train["label"])
    sizes = meta.size_multiplier(meta.predict_proba(test[list(FEATURE_COLS)]))
    report = evaluate_meta_filter(ds, train_end=train_end)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

# Ventana rolling de las features de contexto (proba y precio).
ROLLING_WINDOW = 20
# Ancho de la banda intermedia de tamaño: [min_edge, min_edge+SIZE_BAND) → 0.5.
SIZE_BAND = 0.15

FEATURE_COLS: tuple[str, ...] = (
    "primary_proba",
    "proba_rank",
    "proba_mean",
    "proba_std",
    "dist_high",
    "dist_low",
    "volatility",
)
LABEL_COL = "label"
RETURN_COL = "net_return"
_OUTPUT_COLS: tuple[str, ...] = (*FEATURE_COLS, LABEL_COL, RETURN_COL)

_DEFAULT_SEED = 42


def _as_price_frame(prices: pd.DataFrame | pd.Series) -> pd.DataFrame:
    """Normaliza ``prices`` a un DataFrame con columnas en minúsculas y ``close`` obligatorio."""
    if isinstance(prices, pd.Series):
        frame = prices.to_frame(name="close")
    else:
        frame = prices.copy()
        frame.columns = [str(col).lower() for col in frame.columns]
    if "close" not in frame.columns:
        raise ValueError(f"prices debe traer una columna 'close' (o ser una Series de cierres); columnas: {list(frame.columns)}")
    return frame


def _empty_dataset() -> pd.DataFrame:
    return pd.DataFrame(columns=list(_OUTPUT_COLS))


def _rolling_rank(window: np.ndarray) -> float:
    """Percentil (0..1) del último valor dentro de su ventana rolling."""
    return float((window <= window[-1]).mean())


def build_meta_dataset(
    primary_proba: Any,
    prices: pd.DataFrame | pd.Series,
    horizon: int = 5,
    threshold: float = 0.6,
    cost: float = 0.0015,
) -> pd.DataFrame:
    """Construye el dataset de meta-labeling: una fila por evento de entrada primaria.

    Parameters
    ----------
    primary_proba : probabilidad del modelo primario, alineada posicionalmente
        con ``prices`` (Series o array 1-D de la misma longitud).
    prices : DataFrame con ``close`` (y opcionalmente ``open``) o Series de
        cierres. Índice temporal si se quiere conservar en la salida.
    horizon : barras hasta la salida (>= 1). La etiqueta necesita
        ``horizon`` barras futuras; las últimas filas se descartan.
    threshold : se considera evento de entrada si ``primary_proba >= threshold``.
    cost : coste por lado (fracción). El neto descuenta ida y vuelta.

    Returns
    -------
    DataFrame indexado como ``prices`` con una fila por entrada y columnas
    ``FEATURE_COLS + [label, net_return]``. DataFrame vacío (con esas columnas)
    si no hay entradas o no hay datos suficientes para features/etiqueta.
    """
    if horizon < 1:
        raise ValueError(f"horizon debe ser >= 1, recibido {horizon!r}")
    if cost < 0:
        raise ValueError(f"cost debe ser >= 0, recibido {cost!r}")

    frame = _as_price_frame(prices)
    n = len(frame)
    proba = pd.Series(np.asarray(primary_proba, dtype=float).ravel(), index=frame.index)
    if len(proba) != n:
        raise ValueError(f"primary_proba y prices deben tener la misma longitud: {len(proba)} != {n}")
    if n == 0:
        return _empty_dataset()

    close = frame["close"].astype(float)
    # Precio de entrada del día siguiente: apertura si existe, si no cierre.
    entry_ref = frame["open"].astype(float) if "open" in frame.columns else close

    # Features de contexto en t: SOLO información hasta t (ventanas inclusivas).
    features = pd.DataFrame(
        {
            "primary_proba": proba,
            "proba_rank": proba.rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).apply(_rolling_rank, raw=True),
            "proba_mean": proba.rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).mean(),
            "proba_std": proba.rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).std(),
            "dist_high": close / close.rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).max() - 1.0,
            "dist_low": close / close.rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).min() - 1.0,
            "volatility": close.pct_change().rolling(ROLLING_WINDOW, min_periods=ROLLING_WINDOW).std(),
        },
        index=frame.index,
    )

    # Etiqueta: única parte que mira al futuro. Entrada en t+1, salida en el
    # cierre de t+horizon, neto de coste por lado (ida y vuelta).
    entry_price = entry_ref.shift(-1)
    exit_price = close.shift(-horizon)
    gross_return = exit_price / entry_price - 1.0
    net_return = gross_return - 2.0 * cost

    dataset = features.loc[proba >= threshold].copy()
    dataset[RETURN_COL] = net_return.loc[dataset.index]
    dataset = dataset.dropna(subset=[*FEATURE_COLS, RETURN_COL])
    dataset[LABEL_COL] = (dataset[RETURN_COL] > 0).astype(int)
    return dataset[list(_OUTPUT_COLS)]


def _as_2d(X: Any) -> np.ndarray:
    """Acepta (n, k) o un vector 1-D (n,) y devuelve siempre 2-D."""
    arr = np.asarray(X, dtype=float)
    if arr.ndim == 1:
        arr = arr.reshape(-1, 1)
    if arr.ndim != 2:
        raise ValueError(f"X debe ser 2-D (n_muestras, n_features), recibido ndim={arr.ndim}")
    return arr


class MetaLabelModel:
    """Meta-clasificador que decide si una entrada primaria se toma y con qué tamaño.

    Envoltorio pequeño y determinista sobre ``StandardScaler + LogisticRegression``
    (semilla fija). Aprende ``P(entrada rentable | contexto en la entrada)``.
    Si el train tiene una sola clase (o está vacío) degrada a una probabilidad
    constante en vez de reventar.

    Regla de disciplina: ``fit`` solo debe recibir filas de train. El split es
    cronológico con embargo >= horizonte; este wrapper no lo impone, lo documenta
    y ``evaluate_meta_filter`` asume un ``train_end`` ya elegido así.

    ``size_multiplier`` discretiza la probabilidad del meta-modelo:
    ``< min_edge → 0.0`` (no operar), ``[min_edge, min_edge+SIZE_BAND) → 0.5``
    (media posición), ``>= min_edge+SIZE_BAND → 1.0`` (posición completa).
    """

    def __init__(self, random_state: int = _DEFAULT_SEED) -> None:
        self.random_state = random_state
        self._pipeline: Pipeline | None = None
        self._constant: float | None = None

    def fit(self, X: Any, y: Any) -> MetaLabelModel:
        """Ajusta el meta-modelo. No debe recibir filas de test."""
        X_arr = _as_2d(X)
        y_arr = np.asarray(y).astype(int).ravel()
        if len(y_arr) != X_arr.shape[0]:
            raise ValueError(f"X e y deben tener el mismo número de filas: {X_arr.shape[0]} != {len(y_arr)}")

        self._pipeline = None
        if len(y_arr) == 0:
            self._constant = 0.5
            return self
        if len(np.unique(y_arr)) < 2:
            # Una sola clase: probabilidad constante = tasa base observada.
            self._constant = float(np.clip(np.mean(y_arr), 0.0, 1.0))
            return self

        self._constant = None
        self._pipeline = make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=1000, random_state=self.random_state),
        )
        self._pipeline.fit(X_arr, y_arr)
        return self

    def predict_proba(self, X: Any) -> np.ndarray:
        """Devuelve P(entrada rentable) por fila, en 1-D."""
        X_arr = _as_2d(X)
        if self._pipeline is not None:
            return np.asarray(self._pipeline.predict_proba(X_arr)[:, 1], dtype=float)
        if self._constant is not None:
            return np.full(X_arr.shape[0], self._constant, dtype=float)
        raise RuntimeError("MetaLabelModel.predict_proba llamado antes de fit()")

    def size_multiplier(self, proba: Any, min_edge: float = 0.55) -> np.ndarray:
        """Discretiza la probabilidad del meta-modelo en tamaño {0.0, 0.5, 1.0}."""
        if not 0.0 <= min_edge <= 1.0:
            raise ValueError(f"min_edge debe estar en [0, 1], recibido {min_edge!r}")
        p = np.asarray(proba, dtype=float)
        # Tolerancia en la frontera alta: min_edge + SIZE_BAND no es exacto en
        # coma flotante (0.55 + 0.15 = 0.7000000000000001).
        strong_edge = min(1.0, min_edge + SIZE_BAND) - 1e-12
        sizes = np.where(p >= strong_edge, 1.0, np.where(p >= min_edge, 0.5, 0.0))
        return np.asarray(sizes, dtype=float)


def evaluate_meta_filter(
    dataset: pd.DataFrame,
    train_end: int,
    min_edge: float = 0.55,
) -> dict[str, float | int]:
    """Ajusta el meta-modelo en ``dataset[:train_end]`` y evalúa el filtro en el resto.

    ``train_end`` es la posición (no el timestamp) que separa train de test; debe
    respetar el embargo del horizonte. El test nunca se usa para ajustar.

    Convención del proxy de retorno neto: cada entrada vale una unidad y el
    retorno neto del dataset se suma (sin componer). La cartera filtrada suma
    ``net_return * size_multiplier``; ``n_entries_kept`` cuenta los tamaños > 0.

    Returns
    -------
    dict con ``n_train``, ``n_test``, ``n_entries_all/kept/dropped``,
    ``net_return_all/kept``, ``mean_return_all/kept`` y ``hit_rate_all/kept``.
    Todo a cero si no hay dataset o no hay filas de test.
    """
    report: dict[str, float | int] = {
        "n_train": 0,
        "n_test": 0,
        "n_entries_all": 0,
        "n_entries_kept": 0,
        "n_entries_dropped": 0,
        "net_return_all": 0.0,
        "net_return_kept": 0.0,
        "mean_return_all": 0.0,
        "mean_return_kept": 0.0,
        "hit_rate_all": 0.0,
        "hit_rate_kept": 0.0,
    }
    if dataset.empty:
        return report

    missing = set(_OUTPUT_COLS) - set(dataset.columns)
    if missing:
        raise ValueError(f"dataset debe salir de build_meta_dataset; faltan columnas: {sorted(missing)}")

    n = len(dataset)
    train_end = max(0, min(int(train_end), n))
    train = dataset.iloc[:train_end]
    test = dataset.iloc[train_end:]
    report["n_train"] = int(len(train))
    report["n_test"] = int(len(test))
    if test.empty:
        return report

    model = MetaLabelModel().fit(train[list(FEATURE_COLS)], train[LABEL_COL])
    proba = model.predict_proba(test[list(FEATURE_COLS)])
    sizes = model.size_multiplier(proba, min_edge=min_edge)
    kept = sizes > 0

    net = test[RETURN_COL].to_numpy(dtype=float)
    report["n_entries_all"] = int(len(test))
    report["n_entries_kept"] = int(kept.sum())
    report["n_entries_dropped"] = int((~kept).sum())
    report["net_return_all"] = float(net.sum())
    report["net_return_kept"] = float((net * sizes).sum())
    report["mean_return_all"] = float(net.mean())
    report["mean_return_kept"] = float(net[kept].mean()) if kept.any() else 0.0
    report["hit_rate_all"] = float((net > 0).mean())
    report["hit_rate_kept"] = float((net[kept] > 0).mean()) if kept.any() else 0.0
    return report


__all__ = [
    "FEATURE_COLS",
    "LABEL_COL",
    "RETURN_COL",
    "ROLLING_WINDOW",
    "SIZE_BAND",
    "MetaLabelModel",
    "build_meta_dataset",
    "evaluate_meta_filter",
]
