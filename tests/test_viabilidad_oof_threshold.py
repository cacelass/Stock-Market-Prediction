"""test_viabilidad_oof_threshold.py — calibración del umbral con predicciones OOF.

Auditoría P0-2: viabilidad.py elegía el umbral sobre el último 20% del train
con el mismo modelo entrenado con ese bloque → optimización in-sample del
umbral (un modelo que memoriza elige un umbral degenerado). Este fichero fija
el comportamiento nuevo:

1. Las predicciones usadas para calibrar son OUT-OF-FOLD: todas caen en el
   bloque de validación y ninguna fila estuvo en el fit del modelo que la
   predijo (monkeypatch que captura los fit y las predicciones).
2. Con un modelo que memoriza filas exactas, el umbral calibrado con OOF
   difiere del que elegiría la calibración in-sample (degenerada, 0.70).
"""

import numpy as np
import pandas as pd
import pytest

import inversion.trading.viabilidad as v


class _IdentityScaler:
    """Scaler no-op: conserva los valores de cada fila para poder rastrearlas."""

    def fit_transform(self, X):
        return np.asarray(X, dtype=float)

    def transform(self, X):
        return np.asarray(X, dtype=float)


class _Memorizer:
    """Modelo de juguete que memoriza las filas exactas vistas en fit.

    In-sample devuelve la etiqueta memorizada; una fila que no vio devuelve
    UNSEEN_PROB, un valor entre 0.55 y 0.56 de la rejilla de umbrales.
    """

    UNSEEN_PROB = 0.555

    def fit(self, X, y):
        self._seen = {tuple(np.asarray(row, dtype=float)): float(label) for row, label in zip(X, y)}
        return self

    def predict_proba(self, X):
        p = np.array([self._seen.get(tuple(np.asarray(row, dtype=float)), self.UNSEEN_PROB) for row in X])
        return np.column_stack([1.0 - p, p])


def _write_ticker(patch_paths, df: pd.DataFrame) -> pd.DataFrame:
    """Escribe features_AAPL_ml_ready.csv y lo relee como _load_ticker_data."""
    out = patch_paths["INTERIM_DATA_DIR"] / "features_AAPL_ml_ready.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    loaded = pd.read_csv(out)
    loaded["timestamp"] = pd.to_datetime(loaded["timestamp"])
    return loaded


def _rows_like_module(df: pd.DataFrame) -> pd.DataFrame:
    """Replica el filtrado/orden de backtest_oos_ticker para localizar índices."""
    feature_cols = v._feature_cols(df)
    return df.dropna(subset=[*feature_cols, "target"]).sort_values("timestamp").reset_index(drop=True)


def _train_val_split(rows: pd.DataFrame) -> tuple[int, int]:
    """Posiciones del split externo: (fin del train, inicio de la validación)."""
    n_train = int(len(rows) * (1.0 - v.TEST_FRACTION))
    val_start = int(n_train * (1.0 - v.VALIDATION_FRACTION))
    return n_train, val_start


def test_calibracion_usa_predicciones_oof_sin_fuga(monkeypatch, patch_paths, df_with_target):
    df = df_with_target.copy()
    # log_volume es una feature real y aquí sirve de id de fila único.
    df["log_volume"] = np.arange(1.0, len(df) + 1.0)
    loaded = _write_ticker(patch_paths, df)
    rows = _rows_like_module(loaded)
    feature_cols = v._feature_cols(loaded)
    id_pos = feature_cols.index("log_volume")
    row_of_id = {float(val): i for i, val in enumerate(rows["log_volume"])}
    n_train, val_start = _train_val_split(rows)

    monkeypatch.setattr(v, "StandardScaler", _IdentityScaler)

    real_train = v._train_oos_model
    pairs: list[tuple[set[int], set[int]]] = []

    def spy_train(X, y):
        fit_ids = {row_of_id[float(x)] for x in np.asarray(X)[:, id_pos]}
        inner = real_train(X, y)

        class _SpyModel:
            def predict_proba(self, X_pred):
                pred_ids = {row_of_id[float(x)] for x in np.asarray(X_pred)[:, id_pos]}
                pairs.append((fit_ids, pred_ids))
                return inner.predict_proba(X_pred)

        return _SpyModel()

    monkeypatch.setattr(v, "_train_oos_model", spy_train)

    real_calibrate = v._calibrate_threshold
    captured: dict = {}

    def spy_calibrate(prices, probs, *args, **kwargs):
        captured["pairs"] = list(pairs)  # solo lo predicho ANTES de calibrar
        captured["probs"] = probs.copy()
        return real_calibrate(prices, probs, *args, **kwargs)

    monkeypatch.setattr(v, "_calibrate_threshold", spy_calibrate)

    result = v.backtest_oos_ticker("AAPL")
    assert result is not None

    val_block = set(range(val_start, n_train))
    assert captured["pairs"], "ningún fold OOF predijo el bloque de validación"
    assert set(captured["probs"].index) <= val_block

    predicted: set[int] = set()
    for fit_ids, pred_ids in captured["pairs"]:
        assert pred_ids <= val_block, "predicción de calibración fuera del bloque de validación"
        assert not (fit_ids & pred_ids), "fila de validación en el fit de su propia predicción"
        assert max(fit_ids) < min(pred_ids), "fold no temporal: train posterior al test"
        predicted |= pred_ids
    assert predicted == val_block, "los folds OOF deben cubrir todo el bloque de validación"


def test_umbral_oof_difiere_del_in_sample_degenerado(monkeypatch, patch_paths, df_with_target):
    df = df_with_target.copy()
    df["target"] = 1
    # Subida monótona: entrar y mantener siempre da Sharpe positivo.
    df["close"] = 100.0 + np.arange(len(df), dtype=float)
    loaded = _write_ticker(patch_paths, df)
    rows = _rows_like_module(loaded)
    feature_cols = v._feature_cols(loaded)
    n_train, val_start = _train_val_split(rows)
    val = rows.iloc[val_start:n_train]

    monkeypatch.setattr(v, "StandardScaler", _IdentityScaler)
    monkeypatch.setattr(v, "_train_oos_model", lambda X, y: _Memorizer().fit(X, y))

    real_calibrate = v._calibrate_threshold
    captured: dict = {}

    def spy_calibrate(prices, probs, *args, **kwargs):
        captured["probs"] = probs.copy()
        return real_calibrate(prices, probs, *args, **kwargs)

    monkeypatch.setattr(v, "_calibrate_threshold", spy_calibrate)

    result = v.backtest_oos_ticker("AAPL")
    assert result is not None

    # OOF: ninguna fila de validación estuvo en el fit → prob UNSEEN_PROB.
    assert set(captured["probs"].index) == set(val.index)
    assert np.allclose(captured["probs"].to_numpy(), _Memorizer.UNSEEN_PROB)

    # Calibración in-sample (comportamiento viejo): el modelo final memorizó el
    # bloque → probs 1.0 → todos los umbrales empatan → gana el más alto (0.70).
    scaler = _IdentityScaler()
    in_sample_model = _Memorizer().fit(scaler.fit_transform(rows.iloc[:n_train][feature_cols]), rows.iloc[:n_train]["target"])
    in_sample_probs = pd.Series(in_sample_model.predict_proba(scaler.transform(val[feature_cols]))[:, 1], index=val.index)
    assert (in_sample_probs == 1.0).all()
    in_sample_threshold = real_calibrate(val["close"], in_sample_probs, v.DEFAULT_CAPITAL, v.COST_PER_TRADE, v.SLIPPAGE)

    assert in_sample_threshold == pytest.approx(v.THRESHOLD_GRID[-1])
    assert result.threshold != in_sample_threshold
