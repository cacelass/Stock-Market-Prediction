"""Tests for SARF sentiment-augmented random forest."""

import numpy as np
import pandas as pd

from inversion.models.sarf import SARF, sentiment_features


def _data(n=300, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    X = pd.DataFrame({"f1": rng.normal(size=n), "f2": rng.normal(size=n)}, index=idx)
    sent = pd.Series(rng.normal(size=n), index=idx)
    y = pd.Series((X["f1"] + 0.5 * sent > 0).astype(int), index=idx)
    return X, sent, y


def test_sentiment_features_shape():
    idx = pd.date_range("2020-01-01", periods=20, freq="B")
    s = pd.Series(np.arange(20, dtype=float), index=idx)
    sf = sentiment_features(s)
    assert "sent_score" in sf.columns
    assert "sent_lag_1" in sf.columns
    assert sf.shape[0] == 20


def test_sarf_fit_predict():
    X, sent, y = _data()
    split = 200
    model = SARF(n_estimators=50, random_state=0)
    model.fit(X.iloc[:split], y.iloc[:split], sentiment=sent.iloc[:split])
    preds = model.predict(X.iloc[split:], sentiment=sent.iloc[split:])
    assert len(preds) == len(X.iloc[split:])
    assert set(np.unique(preds)).issubset({0, 1})


def test_sarf_predict_proba():
    X, sent, y = _data()
    model = SARF(n_estimators=30, random_state=0)
    model.fit(X, y, sentiment=sent)
    proba = model.predict_proba(X, sentiment=sent)
    assert proba.shape[1] == 2
    assert np.allclose(proba.sum(axis=1), 1.0)


def test_feature_importances():
    X, sent, y = _data()
    model = SARF(n_estimators=30, random_state=0)
    model.fit(X, y, sentiment=sent)
    fi = model.feature_importances()
    assert "sent_score" in fi.index
    assert (fi >= 0).all()


def test_sarf_without_sentiment():
    X, sent, y = _data()
    model = SARF(n_estimators=30, random_state=0)
    model.fit(X, y)
    preds = model.predict(X)
    assert len(preds) == len(X)
