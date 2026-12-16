"""test_meta_label.py — Tests deterministas de meta-labeling (López de Prado)."""

import numpy as np
import pandas as pd
import pytest

from inversion.models.meta_label import (
    FEATURE_COLS,
    LABEL_COL,
    RETURN_COL,
    MetaLabelModel,
    build_meta_dataset,
    evaluate_meta_filter,
)

COST = 0.0015


# ── build_meta_dataset ────────────────────────────────────────────────────────


def test_build_meta_dataset_labels_hand_computed():
    """Etiqueta = 1 si salida/entrada - 1 - 2*coste > 0; un caso ganador y otro perdedor."""
    n = 40
    close = 100.0 + np.arange(n, dtype=float)
    prices = pd.DataFrame({"open": close - 0.5, "close": close})
    prices.loc[31, "open"] = 140.0  # fuerza que la segunda entrada pierda

    proba = pd.Series(np.zeros(n))
    proba[25] = 0.9
    proba[30] = 0.7

    ds = build_meta_dataset(proba, prices, horizon=2, threshold=0.6, cost=COST)

    # Solo los eventos de entrada (proba >= 0.6), en orden.
    assert list(ds.index) == [25, 30]
    assert ds["primary_proba"].tolist() == [0.9, 0.7]

    # Cálculo a mano: entrada en open[t+1], salida en close[t+horizon].
    net_win = close[27] / prices.loc[26, "open"] - 1.0 - 2 * COST
    net_loss = close[32] / prices.loc[31, "open"] - 1.0 - 2 * COST
    assert ds[RETURN_COL].tolist() == pytest.approx([net_win, net_loss])
    assert ds[LABEL_COL].tolist() == [1, 0]

    # proba_rank: el 0.9 es el máximo de su ventana de 20 → percentil 1.0.
    assert ds.loc[25, "proba_rank"] == pytest.approx(1.0)


def _synthetic_prices(n=80, seed=7):
    rng = np.random.default_rng(seed)
    close = 100.0 * np.cumprod(1.0 + rng.normal(0.0, 0.01, n))
    open_ = close * (1.0 + rng.normal(0.0, 0.002, n))
    return pd.DataFrame({"open": open_, "close": close})


def test_features_have_no_lookahead():
    """Tamperar precios futuros no cambia las features de las entradas pasadas."""
    n, k, horizon = 80, 60, 5
    prices = _synthetic_prices(n)
    proba = np.zeros(n)
    proba[10::6] = 0.65 + 0.01 * np.arange(len(proba[10::6]))  # todas >= 0.6

    ds_before = build_meta_dataset(proba, prices, horizon=horizon)
    tampered = prices.copy()
    tampered.loc[k:, ["open", "close"]] *= 0.5
    ds_after = build_meta_dataset(proba, tampered, horizon=horizon)

    assert ds_before.index.equals(ds_after.index)

    past = ds_before.index < k
    np.testing.assert_allclose(
        ds_before.loc[past, list(FEATURE_COLS)].to_numpy(),
        ds_after.loc[past, list(FEATURE_COLS)].to_numpy(),
    )

    # La manipulación sí afecta a las etiquetas que dependen del futuro:
    # la entrada en 58 sale en 63 (precio tamperado).
    assert ds_before.loc[58, RETURN_COL] != pytest.approx(ds_after.loc[58, RETURN_COL])


# ── MetaLabelModel ───────────────────────────────────────────────────────────


def test_meta_label_model_fit_predict_shapes():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(60, 3))
    y = (X[:, 0] + 0.1 * rng.normal(size=60) > 0).astype(int)

    model = MetaLabelModel().fit(X, y)
    proba = model.predict_proba(X)
    assert proba.shape == (60,)
    assert np.all((proba >= 0.0) & (proba <= 1.0))

    # Determinista: mismos datos y semilla → mismas probabilidades.
    np.testing.assert_allclose(proba, MetaLabelModel().fit(X, y).predict_proba(X))

    # Vector 1-D aceptado por comodidad.
    assert MetaLabelModel().fit(X[:, 0], y).predict_proba(X[:, 0]).shape == (60,)


def test_size_multiplier_thresholds():
    model = MetaLabelModel()
    proba = np.array([0.0, 0.5499, 0.55, 0.6, 0.6999, 0.7, 1.0])
    assert model.size_multiplier(proba, min_edge=0.55).tolist() == [0.0, 0.0, 0.5, 0.5, 0.5, 1.0, 1.0]
    # Banda relativa a min_edge: [0.7, 0.85) → 0.5, >= 0.85 → 1.0.
    assert model.size_multiplier([0.69, 0.7, 0.85, 0.9], min_edge=0.7).tolist() == [0.0, 0.5, 1.0, 1.0]
    assert model.size_multiplier([]).size == 0
    with pytest.raises(ValueError):
        model.size_multiplier(proba, min_edge=1.5)


# ── evaluate_meta_filter ─────────────────────────────────────────────────────


def _meta_frame(n=240):
    """Dataset sintético: x oscila en [-1, 1]; el trade gana si x > 0."""
    x = np.sin(np.linspace(0.0, 8.0 * np.pi, n))
    net = np.where(x > 0.0, 0.04, -0.04)
    data = {col: x + 0.01 * i for i, col in enumerate(FEATURE_COLS)}
    data[LABEL_COL] = (net > 0).astype(int)
    data[RETURN_COL] = net
    return pd.DataFrame(data)


def test_evaluate_meta_filter_keeps_profitable_subset():
    ds = _meta_frame()
    report = evaluate_meta_filter(ds, train_end=120)

    assert report["n_train"] == 120
    assert report["n_test"] == 120
    assert report["n_entries_all"] == 120
    assert 0 < report["n_entries_kept"] < report["n_entries_all"]
    assert report["n_entries_kept"] + report["n_entries_dropped"] == report["n_entries_all"]
    assert report["net_return_kept"] > report["net_return_all"]
    assert report["mean_return_kept"] > report["mean_return_all"]


def test_evaluate_meta_filter_never_fits_on_test_labels():
    """Cambiar las etiquetas de test no altera el filtro: el ajuste es solo con train."""
    ds = _meta_frame()
    base = evaluate_meta_filter(ds, train_end=120)

    flipped = ds.copy()
    flipped.loc[120:, LABEL_COL] = 1 - flipped.loc[120:, LABEL_COL]
    after = evaluate_meta_filter(flipped, train_end=120)

    assert after["n_entries_kept"] == base["n_entries_kept"]
    assert after["net_return_kept"] == pytest.approx(base["net_return_kept"])


# ── Casos límite ─────────────────────────────────────────────────────────────


def test_empty_and_insufficient_data_graceful():
    empty = build_meta_dataset(pd.Series(dtype=float), pd.Series(dtype=float))
    assert empty.empty
    assert set(FEATURE_COLS) | {LABEL_COL, RETURN_COL} <= set(empty.columns)

    # 10 barras: ni ventana de features ni hueco para la etiqueta.
    short = build_meta_dataset(pd.Series(np.ones(10)), pd.Series(np.linspace(100.0, 110.0, 10)))
    assert short.empty

    zeros = evaluate_meta_filter(pd.DataFrame(), train_end=5)
    assert zeros["n_train"] == 0 and zeros["n_test"] == 0
    assert zeros["net_return_all"] == 0.0 and zeros["net_return_kept"] == 0.0

    ds = _meta_frame()
    no_train = evaluate_meta_filter(ds, train_end=0)
    assert no_train["n_test"] == len(ds)
    assert no_train["n_entries_kept"] == 0  # meta sin datos → 0.5 < min_edge

    past_end = evaluate_meta_filter(ds, train_end=10_000)
    assert past_end["n_test"] == 0

    with pytest.raises(ValueError):
        evaluate_meta_filter(ds[[LABEL_COL]], train_end=10)
    with pytest.raises(ValueError):
        build_meta_dataset(pd.Series([0.9, 0.9]), pd.DataFrame({"open": [1.0, 1.0]}))
    with pytest.raises(ValueError):
        build_meta_dataset(pd.Series([0.9]), pd.Series([1.0, 2.0]))
    with pytest.raises(ValueError):
        build_meta_dataset(pd.Series([0.9]), pd.Series([1.0]), horizon=0)

    # Una sola clase en train: constante en vez de excepción.
    degenerate = MetaLabelModel().fit(np.array([[0.0], [1.0]]), [1, 1])
    assert degenerate.predict_proba(np.array([[0.5]])).tolist() == [1.0]

    with pytest.raises(RuntimeError):
        MetaLabelModel().predict_proba(np.array([[0.5]]))
