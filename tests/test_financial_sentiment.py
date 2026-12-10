"""Tests for financial sentiment measurement framework."""

import numpy as np
import pandas as pd

from inversion.sentiment.financial_sentiment import (
    aggregate_daily,
    classify_sentiment,
    measure,
    score_text,
)


def test_score_text_keys():
    s = score_text("The company reported strong growth and rising profits")
    assert "polarity" in s
    assert "intensity" in s
    assert -1.0 <= s["polarity"] <= 1.0


def test_positive_text():
    s = score_text("accretion appreciation benefit boost breakthrough")
    assert s["polarity"] > 0


def test_negative_text():
    s = score_text("bankruptcy bear bearish blockage breach")
    assert s["polarity"] < 0


def test_negation_flips():
    s1 = score_text("growth")
    s2 = score_text("not growth")
    # negation should reduce/flip polarity
    assert s2["polarity"] <= s1["polarity"]


def test_measure_dataframe():
    df = measure(["good growth", "bad bankruptcy"])
    assert isinstance(df, pd.DataFrame)
    assert df.shape == (2, 6)


def test_classify_sentiment():
    assert classify_sentiment("accretion appreciation benefit") == "positive"
    assert classify_sentiment("bankruptcy bearish breach") == "negative"
    assert classify_sentiment("the weather is nice") == "neutral"


def test_aggregate_daily():
    df = pd.DataFrame({
        "date": ["2020-01-01", "2020-01-01", "2020-01-02"],
        "text": ["growth profit", "bankruptcy loss", "stable"],
    })
    g = aggregate_daily(df)
    assert g.shape[0] == 2
    assert "polarity_mean" in g.columns
