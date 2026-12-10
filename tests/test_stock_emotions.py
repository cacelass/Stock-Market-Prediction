"""Tests for StockEmotions-style investor emotion classification."""

import pandas as pd

from inversion.sentiment.stock_emotions import (
    EMOTIONS,
    classify,
    classify_batch,
    emotion_features,
    score_text,
)


def test_emotions_list_has_twelve():
    assert len(EMOTIONS) == 12
    assert len(set(EMOTIONS)) == 12


def test_classify_returns_known_emotion():
    r = classify("The market is crashing, I'm scared and selling everything")
    assert r.emotion in EMOTIONS
    assert 0.0 <= r.confidence <= 1.0
    assert isinstance(r.scores, dict)


def test_classify_fear_text():
    r = classify("fear crash plunge collapse risk")
    assert r.emotion == "fear"


def test_classify_euphoria_text():
    r = classify("to the moon ath euphoric unstoppable mania fomo")
    assert r.emotion == "euphoria"


def test_neutral_on_empty():
    r = classify("")
    assert r.emotion == "neutral"
    assert r.confidence == 0.0


def test_classify_batch_length():
    out = classify_batch(["bullish rally", "panic selloff", ""])
    assert len(out) == 3


def test_emotion_features_dataframe():
    df = emotion_features(["bullish rally", "panic selloff"])
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == EMOTIONS
    assert df.shape == (2, 12)


def test_score_text_tuple():
    emo, conf = score_text("strong solid robust confident")
    assert emo == "confidence"
    assert conf > 0


def test_tie_break_deterministic():
    # no matches -> neutral
    r1 = classify("zzzzz")
    r2 = classify("zzzzz")
    assert r1.emotion == r2.emotion == "neutral"
