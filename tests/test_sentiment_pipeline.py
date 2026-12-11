import numpy as np
import pandas as pd

from inversion.sentiment.pipeline import (
    DAILY_SENTIMENT_COLUMNS,
    aggregate_daily_sentiment,
    enrich_dataset_with_sentiment,
    normalize_news_timestamps,
    score_news,
)
from inversion.sentiment.social import social_csv_to_daily_sentiment


def _news_df():
    # Dos noticias el mismo día: una antes del cierre NY (14:30 UTC = 10:30 ET)
    # y otra después del cierre NY (21:30 UTC = 17:30 ET).
    return pd.DataFrame(
        {
            "fecha": [
                "2025-01-10 14:30:00+00:00",  # pre-close -> 2025-01-10
                "2025-01-10 21:30:00+00:00",  # post-close -> 2025-01-11
                "2025-01-11 15:00:00+00:00",  # pre-close -> 2025-01-11
            ],
            "titulo": [
                "NVDA surges on strong earnings",
                "NVDA faces lawsuit after hours",
                "NVDA announces new product",
            ],
            "cuerpo": ["", "", ""],
            "fuente": ["rss", "rss", "rss"],
        }
    )


def test_normalize_news_timestamps_post_close_moves_to_next_day():
    news = _news_df()
    out = normalize_news_timestamps(news, date_col="fecha", market_tz="America/New_York", close_hour=16, close_minute=0)

    # pre-close 14:30 UTC (09:30 ET en enero) -> mismo día
    assert out.loc[0, "news_date"] == pd.Timestamp("2025-01-10")
    # post-close 21:30 UTC (16:30 ET) -> siguiente día (no leakage en barra del 10)
    assert out.loc[1, "news_date"] == pd.Timestamp("2025-01-11")
    # pre-close 15:00 UTC (10:00 ET) -> mismo día
    assert out.loc[2, "news_date"] == pd.Timestamp("2025-01-11")


def test_normalize_news_timestamps_timezone_safe_naive_assumed_utc():
    news = pd.DataFrame(
        {
            "fecha": ["2025-06-02 20:30:00"],  # naive, asumido UTC => 16:30 ET (post-close en verano, DST)
            "titulo": ["test"],
            "cuerpo": [""],
            "fuente": ["x"],
        }
    )
    out = normalize_news_timestamps(news, date_col="fecha", market_tz="America/New_York")
    # 20:30 UTC en junio = 16:30 ET (DST) => post-close => siguiente día
    assert out.loc[0, "news_date"] == pd.Timestamp("2025-06-03")


def test_score_and_aggregate_daily_sentiment_deterministic():
    news = _news_df()
    news = normalize_news_timestamps(news)
    scored = score_news(news, method="both")
    assert "compound" in scored.columns
    assert "lm_polarity" in scored.columns

    daily = aggregate_daily_sentiment(scored, ticker="NVDA", date_col="news_date")
    # columnas del esquema estable presentes
    for col in DAILY_SENTIMENT_COLUMNS:
        assert col in daily.columns
    # 2025-01-10 solo tiene la noticia pre-close; la post-close se fue al 11
    day10 = daily[daily["date"] == pd.Timestamp("2025-01-10")].iloc[0]
    day11 = daily[daily["date"] == pd.Timestamp("2025-01-11")].iloc[0]
    assert day10["sentiment_news_count"] == 1
    assert day11["sentiment_news_count"] == 2  # la post-close del 10 + la del 11


def test_enrich_dataset_with_sentiment_no_leakage_and_neutral_fill():
    price = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2025-01-10", "2025-01-11", "2025-01-12"]),
            "close": [100.0, 101.0, 102.0],
        }
    )
    news = _news_df()
    enriched = enrich_dataset_with_sentiment(price, ticker="NVDA", news_df=news, date_col="timestamp")

    # La noticia post-close del 10 NO debe contaminar la barra del 10
    row10 = enriched[enriched["timestamp"] == pd.Timestamp("2025-01-10")].iloc[0]
    row11 = enriched[enriched["timestamp"] == pd.Timestamp("2025-01-11")].iloc[0]
    row12 = enriched[enriched["timestamp"] == pd.Timestamp("2025-01-12")].iloc[0]

    assert row10["sentiment_news_count"] == 1  # solo pre-close
    assert row11["sentiment_news_count"] == 2  # post-close del 10 + pre-close del 11
    # día sin noticias -> neutro/0
    assert row12["sentiment_news_count"] == 0
    assert row12["sentiment_compound"] == 0.0


def test_enrich_without_news_adds_neutral_columns():
    price = pd.DataFrame({"timestamp": pd.to_datetime(["2025-01-10"]), "close": [100.0]})
    enriched = enrich_dataset_with_sentiment(price, ticker="NVDA", news_df=None)
    assert "sentiment_compound" in enriched.columns
    assert enriched.loc[0, "sentiment_compound"] == 0.0
    assert enriched.loc[0, "sentiment_news_count"] == 0.0


def test_social_csv_to_daily_sentiment(tmp_path):
    # CSV social exportado manualmente (sin red / sin API inventada)
    csv = tmp_path / "social_nvda.csv"
    pd.DataFrame(
        {
            "fecha": ["2025-01-10 14:30:00+00:00", "2025-01-10 21:30:00+00:00"],
            "titulo": ["$NVDA to the moon", "$NVDA crash incoming"],
            "cuerpo": ["", ""],
            "fuente": ["reddit", "reddit"],
        }
    ).to_csv(csv, index=False)

    daily = social_csv_to_daily_sentiment(csv, ticker="NVDA")
    # mismo esquema que noticias
    for col in DAILY_SENTIMENT_COLUMNS:
        assert col in daily.columns
    # post-close se mueve al día siguiente
    assert set(daily["date"]) == {pd.Timestamp("2025-01-10"), pd.Timestamp("2025-01-11")}
