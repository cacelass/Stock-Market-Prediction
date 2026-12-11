import numpy as np
import pandas as pd

from inversion.features.market_features import add_predictability_features
from inversion.features.sentiment_features import (
    add_emotion_features,
    add_sentiment_dynamics_features,
    add_sentiment_features,
)


def _price_df(n=80):
    rng = np.random.default_rng(42)
    dates = pd.date_range("2024-01-01", periods=n, freq="B")
    returns = rng.normal(0.001, 0.02, size=n)
    close = 100 * np.cumprod(1 + returns)
    return pd.DataFrame(
        {
            "date": dates,
            "ticker": ["AAPL"] * n,
            "close": close,
            "volume": rng.integers(1_000_000, 2_000_000, size=n),
            "returns": returns,
        }
    )


def test_add_sentiment_features_exposes_dynamics_inputs():
    # pre-scored news (avoids nltk download/network) - matches analyzer output shape
    news = pd.DataFrame(
        {
            "fecha": pd.to_datetime(["2024-01-02", "2024-01-02", "2024-01-03"]),
            "ticker": ["AAPL", "AAPL", "AAPL"],
            "compound": [0.5, -0.2, 0.1],
            "label": ["positive", "negative", "neutral"],
        }
    )
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
            "ticker": ["AAPL", "AAPL", "AAPL"],
            "close": [100, 101, 102],
        }
    )
    out = add_sentiment_features(df, news_df=news, date_col="date", ticker_col="ticker")

    for col in [
        "sentiment_compound",
        "sentiment_pos",
        "sentiment_neg",
        "sentiment_std",
        "sentiment_pos_ratio",
        "sentiment_neg_ratio",
        "sentiment_news_count",
    ]:
        assert col in out.columns

    # day 2024-01-02 has 2 news items -> count 2, mixed polarity
    row = out[out["date"] == pd.Timestamp("2024-01-02")].iloc[0]
    assert row["sentiment_news_count"] == 2.0
    assert np.isclose(row["sentiment_compound"], 0.15, atol=1e-6)
    assert row["sentiment_pos_ratio"] > 0
    assert row["sentiment_neg_ratio"] > 0
    # day with no news defaults to neutral 0
    row0 = out[out["date"] == pd.Timestamp("2024-01-01")].iloc[0]
    assert row0["sentiment_compound"] == 0.0
    assert row0["sentiment_news_count"] == 0.0


def test_add_sentiment_dynamics_features_no_lookahead():
    df = _price_df(30)
    # synthetic sentiment signal
    df["sentiment_compound"] = np.linspace(-1, 1, len(df))
    df["sentiment_news_count"] = 5.0
    df["sentiment_std"] = 0.2

    out = add_sentiment_dynamics_features(df, windows=(3, 5), group_col="ticker")

    expected = {
        "sentiment_lag1",
        "sentiment_lag2",
        "sentiment_change_1d",
        "sentiment_ma_3d",
        "sentiment_std_3d",
        "sentiment_momentum_3d",
        "sentiment_zscore_3d",
        "sentiment_ma_5d",
        "sentiment_attention_shock_5d",
        "sentiment_disagreement_ma_5d",
    }
    assert expected.issubset(set(out.columns))

    # no look-ahead: first row lag/change must be 0 default, and rolling uses shift
    assert out.loc[0, "sentiment_lag1"] == 0.0
    assert out.loc[0, "sentiment_change_1d"] == 0.0
    # lag1 equals previous day's compound
    assert np.isclose(out.loc[5, "sentiment_lag1"], df.loc[4, "sentiment_compound"])
    # momentum uses shifted rolling mean, so it should not equal raw - current-only
    assert np.isfinite(out["sentiment_momentum_5d"]).all()


def test_add_emotion_features_aggregates_per_day():
    news = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-02", "2024-01-02", "2024-01-03"]),
            "ticker": ["AAPL", "AAPL", "AAPL"],
            "text": [
                "bullish rally breakout gains",
                "panic crash selloff fear",
                "neutral sideways unchanged",
            ],
        }
    )
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-02", "2024-01-03"]),
            "ticker": ["AAPL", "AAPL"],
            "close": [101, 102],
        }
    )
    out = add_emotion_features(df, news_df=news, date_col="date", ticker_col="ticker")

    emo_cols = [c for c in out.columns if c.startswith("emo_")]
    assert len(emo_cols) == 12
    # ratios per day sum to 1 when there are hits
    day2 = out[out["date"] == pd.Timestamp("2024-01-02")].iloc[0]
    assert np.isclose(day2[emo_cols].sum(), 1.0)
    # day2 has optimism/excitement/fear/panic signals
    assert day2["emo_optimism"] > 0 or day2["emo_excitement"] > 0
    assert day2["emo_panic"] > 0 or day2["emo_fear"] > 0
    # neutral text maps mostly to neutral
    day3 = out[out["date"] == pd.Timestamp("2024-01-03")].iloc[0]
    assert day3["emo_neutral"] > 0


def test_add_predictability_features_shapes_and_no_nan_explosion():
    df = _price_df(120)
    out = add_predictability_features(df, windows=(20, 60))

    for col in [
        "return_autocorr_20d",
        "sign_autocorr_20d",
        "variance_ratio_20d",
        "return_autocorr_60d",
        "sign_autocorr_60d",
        "variance_ratio_60d",
    ]:
        assert col in out.columns
        # should produce some finite values after warmup
        assert out[col].iloc[30:].notna().any()

    # variance ratio should be finite/non-negative where defined
    vr = out["variance_ratio_60d"].dropna()
    assert (vr >= 0).all()
    assert np.isfinite(vr).all()
