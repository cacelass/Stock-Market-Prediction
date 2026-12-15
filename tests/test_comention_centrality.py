"""Tests for the exploratory co-mention centrality features (PAPER-0402).

Synthetic news with a known co-mention graph: AAPL is the hub (co-mentioned
with MSFT x5, GOOGL x3, AMZN x1), NVDA is only mentioned alone, and
TSLA/META form a separate one-edge component.
"""

import numpy as np
import pandas as pd
import pytest

from inversion.features.sentiment_features import (
    add_comention_centrality_features,
    compute_comention_centrality,
)

D1 = pd.Timestamp("2024-01-01")
D2 = pd.Timestamp("2024-01-02")
D3 = pd.Timestamp("2024-01-03")


def _hub_news(day=D1, extra_future=False):
    rows = []
    for i in range(5):
        rows.append({"date": day, "text": f"AAPL MSFT rally item {i}", "ticker": "AAPL"})
    for i in range(3):
        rows.append({"date": day, "text": f"AAPL GOOGL rally item {i}", "ticker": "AAPL"})
    rows.append({"date": day, "text": "AAPL AMZN rally item 0", "ticker": "AAPL"})
    for i in range(2):
        rows.append({"date": day, "text": f"NVDA solo item {i}", "ticker": "NVDA"})
    rows.append({"date": day, "text": "TSLA META rally item 0", "ticker": "TSLA"})
    if extra_future:
        for i in range(9):
            rows.append({"date": D2 + pd.Timedelta(days=7), "text": f"AAPL NVDA surge item {i}", "ticker": "NVDA"})
    return pd.DataFrame(rows)


def _at(frame, day, ticker):
    row = frame[(frame["date"] == day) & (frame["ticker"] == ticker)]
    assert len(row) == 1
    return row.iloc[0]


def test_hub_ordering_information_and_degree():
    out = compute_comention_centrality(_hub_news(), window_days=20)
    aapl, msft, goog, amzn, nvda, tsla = (
        _at(out, D1, t) for t in ("AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "TSLA")
    )
    # Hub beats spokes beats an isolated (alone-mentioned) ticker.
    assert aapl["comention_centrality"] == pytest.approx(1.0, abs=0.05)
    assert aapl["comention_centrality"] > msft["comention_centrality"] > goog["comention_centrality"]
    assert goog["comention_centrality"] > amzn["comention_centrality"] > 0.0
    assert nvda["comention_centrality"] == 0.0
    # Separate one-edge component ranks below the hub component.
    assert 0.0 < tsla["comention_centrality"] < amzn["comention_centrality"]
    # Degree centrality follows weighted strength within the window.
    assert aapl["comention_degree"] == pytest.approx(1.0)
    assert msft["comention_degree"] > goog["comention_degree"] > amzn["comention_degree"] > nvda["comention_degree"]
    # NVDA mentioned alone still counts as a mention.
    assert nvda["comention_mention_count"] == 2
    assert aapl["comention_mention_count"] == 9
    assert out["comention_centrality"].between(0.0, 1.0).all()


def test_no_lookahead_future_news_does_not_change_past():
    base = compute_comention_centrality(_hub_news(day=D1), window_days=None)
    extended = compute_comention_centrality(_hub_news(day=D1, extra_future=True), window_days=None)
    past_base = base[base["date"] <= D1].reset_index(drop=True)
    past_ext = extended[extended["date"] <= D1].reset_index(drop=True)
    pd.testing.assert_frame_equal(past_base, past_ext)
    # ...while the future day itself does reflect the future article.
    future_day = D2 + pd.Timedelta(days=7)
    assert _at(extended, future_day, "NVDA")["comention_centrality"] > 0.0
    # Expanding window: 2 solo NVDA mentions on D1 + 9 future ones.
    assert _at(extended, future_day, "NVDA")["comention_mention_count"] == 11


def test_rolling_window_expires_old_news():
    news = pd.concat([_hub_news(day=D1), pd.DataFrame(
        [{"date": D3, "text": "NVDA alone today item 0", "ticker": "NVDA"}]
    )], ignore_index=True)
    windowed = compute_comention_centrality(news, window_days=2)
    expanding = compute_comention_centrality(news, window_days=None)
    # window=2 on D3 covers (D1, D3]; D1 hub news has expired.
    assert _at(windowed, D3, "AAPL")["comention_centrality"] == 0.0
    assert _at(windowed, D3, "AAPL")["comention_mention_count"] == 0.0
    assert _at(windowed, D3, "NVDA")["comention_mention_count"] == 1
    # Expanding window still sees D1.
    assert _at(expanding, D3, "AAPL")["comention_centrality"] > 0.0


def test_empty_and_missing_news_are_graceful():
    empty_news = pd.DataFrame(columns=["date", "text", "ticker"])
    out = compute_comention_centrality(empty_news)
    assert out.empty
    assert list(out.columns) == [
        "date", "ticker", "comention_centrality", "comention_degree", "comention_mention_count",
    ]
    assert compute_comention_centrality(None).empty

    price = pd.DataFrame({"date": [D1, D2], "close": [1.0, 2.0]})
    merged = add_comention_centrality_features(price, empty_news)
    assert merged["comention_centrality_AAPL"].tolist() == [0.0, 0.0]
    assert add_comention_centrality_features(price)["comention_centrality_NVDA"].tolist() == [0.0, 0.0]

    panel = pd.DataFrame({"date": [D1], "ticker": ["AAPL"], "close": [1.0]})
    merged_panel = add_comention_centrality_features(panel)
    assert merged_panel["comention_centrality"].tolist() == [0.0]


def test_panel_merge_uses_row_ticker():
    panel = pd.DataFrame({
        "date": [D1, D1, D1, D2],
        "ticker": ["AAPL", "NVDA", "MSFT", "UNKNOWN"],
        "close": [1.0, 2.0, 3.0, 4.0],
    })
    out = add_comention_centrality_features(panel, _hub_news())
    by_ticker = out.set_index("ticker")["comention_centrality"]
    assert by_ticker["AAPL"] > by_ticker["MSFT"] > by_ticker["NVDA"] == 0.0
    assert out.loc[out["ticker"] == "UNKNOWN", "comention_centrality"].iloc[0] == 0.0
    # No news on D2 for the row's own window beyond D1 articles (window=20
    # still includes them), so AAPL's centrality carries over.
    assert out.loc[out["date"] == D2, "comention_mention_count"].iloc[0] == 0.0


def test_wide_merge_columns_per_ticker():
    price = pd.DataFrame({"date": [D1], "close": [1.0]})
    out = add_comention_centrality_features(price, _hub_news())
    assert out["comention_centrality_AAPL"].iloc[0] > out["comention_centrality_MSFT"].iloc[0]
    assert out["comention_centrality_MSFT"].iloc[0] > out["comention_centrality_NVDA"].iloc[0] == 0.0
    assert out["comention_mention_count_AAPL"].iloc[0] == 9


def test_standalone_mode_from_news_frame():
    out = add_comention_centrality_features(_hub_news())
    assert _at(out, D1, "AAPL")["comention_centrality"] > _at(out, D1, "NVDA")["comention_centrality"]


def test_duplicate_per_ticker_rows_count_once_and_aliases_match():
    # Same article fetched once per ticker, company names instead of symbols.
    news = pd.DataFrame([
        {"date": D1, "text": "Apple partners with Microsoft", "ticker": "AAPL"},
        {"date": D1, "text": "Apple partners with Microsoft", "ticker": "MSFT"},
    ])
    out = compute_comention_centrality(news, tickers=("AAPL", "MSFT", "NVDA"))
    assert _at(out, D1, "AAPL")["comention_mention_count"] == 1
    assert _at(out, D1, "MSFT")["comention_mention_count"] == 1
    assert _at(out, D1, "NVDA")["comention_mention_count"] == 0
    assert _at(out, D1, "AAPL")["comention_centrality"] > 0.0


def test_deterministic_and_invalid_window():
    news = _hub_news()
    first = compute_comention_centrality(news)
    second = compute_comention_centrality(news)
    pd.testing.assert_frame_equal(first, second)
    assert np.isfinite(first["comention_centrality"]).all()
    with pytest.raises(ValueError):
        compute_comention_centrality(news, window_days=0)
