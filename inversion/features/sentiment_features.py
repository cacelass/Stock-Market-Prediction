from __future__ import annotations
from typing import Optional, Any
import numpy as np
import pandas as pd


SENTIMENT_BASE_COLS = [
    "sentiment_compound",
    "sentiment_pos",
    "sentiment_neg",
    "sentiment_std",
    "sentiment_pos_ratio",
    "sentiment_neg_ratio",
    "sentiment_news_count",
]


def _neutral_sentiment_frame(index: pd.Index) -> pd.DataFrame:
    return pd.DataFrame({c: 0.0 for c in SENTIMENT_BASE_COLS}, index=index)


def _to_naive_day(series: pd.Series) -> pd.Series:
    """Parse datetimes and normalize to naive day (UTC if tz-aware).

    Timezone-safe: tz-aware inputs are converted to UTC before taking the day,
    avoiding mixed-tz comparison errors and keeping joins deterministic.
    """
    s = pd.to_datetime(series, errors="coerce", utc=False)
    # pd.to_datetime can return tz-aware or naive depending on input.
    if hasattr(s.dt, "tz") and s.dt.tz is not None:
        s = s.dt.tz_convert("UTC").dt.tz_localize(None)
    return s.dt.normalize()


def _normalize_news_df(
    news_df: pd.DataFrame,
    *,
    text_col: str = "text",
    date_col: str = "date",
    ticker_col: str = "ticker",
) -> pd.DataFrame:
    """Normalize news columns to what the analyzer expects."""
    news = news_df.copy()
    # date column
    if date_col != "fecha":
        if date_col in news.columns:
            news["fecha"] = pd.to_datetime(news[date_col], errors="coerce")
        elif "fecha" not in news.columns and "date" in news.columns:
            news["fecha"] = pd.to_datetime(news["date"], errors="coerce")
    else:
        if "fecha" in news.columns:
            news["fecha"] = pd.to_datetime(news["fecha"], errors="coerce")
    # text -> titulo/cuerpo expected by analyze_news
    if text_col in news.columns:
        if "titulo" not in news.columns:
            news["titulo"] = news[text_col].astype(str)
        if "cuerpo" not in news.columns:
            news["cuerpo"] = ""
    # ensure ticker column present
    if ticker_col in news.columns and ticker_col != "ticker":
        news["ticker"] = news[ticker_col]
    return news


def add_sentiment_features(
    df: pd.DataFrame,
    news_df: Optional[pd.DataFrame] = None,
    text_col: str = "text",
    date_col: str = "date",
    ticker_col: str = "ticker",
    join_on: Optional[list[str]] = None,
) -> pd.DataFrame:
    """Merge daily VADER sentiment aggregates into a price/feature DataFrame.

    Improvements over the bare merge (SARF, 2410.07143v1; sentiment dynamics
    per 1812.04199v1 / 1705.00294v1): exposes dispersion (std), polarity ratios
    and news volume, which give the RF signal about sentiment uncertainty and
    attention, not just mean tone.
    """
    out = df.copy()
    if news_df is None or news_df.empty:
        neutral = _neutral_sentiment_frame(out.index)
        for c in neutral.columns:
            if c not in out.columns:
                out[c] = neutral[c].values
        return out

    news = _normalize_news_df(news_df, text_col=text_col, date_col=date_col, ticker_col=ticker_col)
    # score news if not already scored
    if "compound" not in news.columns:
        try:
            from inversion.sentiment.analyzer import analyze_news

            news = analyze_news(news, title_col="titulo", body_col="cuerpo", ticker_col=ticker_col)
        except Exception:
            # fallback: cannot score -> neutral
            neutral = _neutral_sentiment_frame(out.index)
            for c in neutral.columns:
                if c not in out.columns:
                    out[c] = neutral[c].values
            return out

    # compute daily aggregate locally (robust; avoids fragile analyzer/nltk import path)
    sdf = news.copy()
    day_col = "fecha" if "fecha" in sdf.columns else date_col
    if day_col not in sdf.columns:
        neutral = _neutral_sentiment_frame(out.index)
        for c in neutral.columns:
            if c not in out.columns:
                out[c] = neutral[c].values
        return out
    sdf[day_col] = _to_naive_day(sdf[day_col])
    group_keys = [day_col, ticker_col] if ticker_col in sdf.columns else [day_col]

    if "label" not in sdf.columns and "compound" in sdf.columns:
        sdf["label"] = np.where(sdf["compound"] >= 0.2, "positive", np.where(sdf["compound"] <= -0.2, "negative", "neutral"))

    agg = sdf.groupby(group_keys).agg(
        sentiment_compound=("compound", "mean"),
        sentiment_std=("compound", "std"),
        sentiment_news_count=("compound", "count"),
        _pos_count=("label", lambda x: (x == "positive").sum()),
        _neg_count=("label", lambda x: (x == "negative").sum()),
    ).reset_index()
    agg["sentiment_pos_ratio"] = agg["_pos_count"] / agg["sentiment_news_count"].clip(lower=1)
    agg["sentiment_neg_ratio"] = agg["_neg_count"] / agg["sentiment_news_count"].clip(lower=1)
    agg["sentiment_pos"] = agg["sentiment_pos_ratio"]
    agg["sentiment_neg"] = agg["sentiment_neg_ratio"]
    agg["sentiment_std"] = agg["sentiment_std"].fillna(0.0)
    agg = agg.drop(columns=["_pos_count", "_neg_count"])

    # align join keys with out
    if day_col != date_col and day_col in agg.columns and date_col in out.columns:
        agg = agg.rename(columns={day_col: date_col})
        day_col = date_col
    keys = join_on or ([day_col, ticker_col] if ticker_col in out.columns and ticker_col in agg.columns else [day_col])
    for k in keys:
        if k in out.columns:
            out[k] = _to_naive_day(out[k]) if "date" in k.lower() or k == "fecha" or k == "timestamp" else out[k]
        if k in agg.columns:
            agg[k] = _to_naive_day(agg[k]) if "date" in k.lower() or k == "fecha" or k == "timestamp" else agg[k]

    keep = [k for k in keys if k in agg.columns] + [c for c in SENTIMENT_BASE_COLS if c in agg.columns]
    sdf = agg[keep].drop_duplicates(subset=[k for k in keys if k in agg.columns])
    out = out.merge(sdf, on=keys, how="left")
    for c in SENTIMENT_BASE_COLS:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0.0)
        else:
            out[c] = 0.0
    return out


def add_sentiment_dynamics_features(
    df: pd.DataFrame,
    sentiment_col: str = "sentiment_compound",
    windows: tuple[int, ...] = (3, 5, 10),
    group_col: str | None = "ticker",
) -> pd.DataFrame:
    """Add lag/rolling sentiment dynamics (no look-ahead).

    Motivated by SARF (2410.07143v1, sentiment-augmented RF) and evidence that
    sentiment effects/volatility carry predictive information for short-horizon
    returns (1812.04199v1; 1705.00294v1). Features capture momentum, reversal,
    persistence, disagreement and attention shocks using only past information.
    """
    out = df.copy()
    if sentiment_col not in out.columns:
        return out

    def _apply(group: pd.DataFrame) -> pd.DataFrame:
        s = pd.to_numeric(group[sentiment_col], errors="coerce").fillna(0.0)
        # lagged sentiment (past only)
        group["sentiment_lag1"] = s.shift(1).fillna(0.0)
        group["sentiment_lag2"] = s.shift(2).fillna(0.0)
        # surprise / momentum: change vs previous day
        group["sentiment_change_1d"] = (s - s.shift(1)).fillna(0.0)
        for w in windows:
            minp = max(2, w // 2)
            rm = s.shift(1).rolling(w, min_periods=minp).mean()
            rs = s.shift(1).rolling(w, min_periods=minp).std()
            group[f"sentiment_ma_{w}d"] = rm.fillna(0.0)
            group[f"sentiment_std_{w}d"] = rs.fillna(0.0)
            # momentum: current vs rolling mean (uses shifted mean => no leakage)
            group[f"sentiment_momentum_{w}d"] = (s - rm).fillna(0.0)
            # z-score surprise
            group[f"sentiment_zscore_{w}d"] = ((s - rm) / rs.replace(0.0, np.nan)).fillna(0.0)
        # news attention dynamics (if available)
        if "sentiment_news_count" in group.columns:
            n = pd.to_numeric(group["sentiment_news_count"], errors="coerce").fillna(0.0)
            group["sentiment_news_count_lag1"] = n.shift(1).fillna(0.0)
            n_ma = n.shift(1).rolling(5, min_periods=2).mean()
            group["sentiment_attention_shock_5d"] = (n - n_ma).fillna(0.0)
        # disagreement proxy: rolling std of compound if not already present
        if "sentiment_std" in group.columns:
            d = pd.to_numeric(group["sentiment_std"], errors="coerce").fillna(0.0)
            d_ma = d.shift(1).rolling(5, min_periods=2).mean()
            group["sentiment_disagreement_ma_5d"] = d_ma.fillna(0.0)
        return group

    if group_col and group_col in out.columns:
        parts = [_apply(g) for _, g in out.groupby(group_col, group_keys=False, sort=False)]
        out = pd.concat(parts).loc[out.index]
    else:
        out = _apply(out)
    return out


def add_emotion_features(
    df: pd.DataFrame,
    news_df: Optional[pd.DataFrame] = None,
    text_col: str = "text",
    date_col: str = "date",
    ticker_col: str = "ticker",
    join_on: Optional[list[str]] = None,
) -> pd.DataFrame:
    """Aggregate StockEmotions lexicon signals per day (2301.09279v2).

    Operationalizes the existing `inversion.sentiment.stock_emotions` lexicon
    as tabular RF features (emotion counts/ratios) so the classifier can use
    fine-grained investor emotions (panic/fear/optimism/...) beyond VADER polarity.
    No heavy deps; neutral defaults when no news.
    """
    out = df.copy()
    from inversion.sentiment.stock_emotions import EMOTIONS, _count_emotions

    emotion_cols = [f"emo_{e}" for e in EMOTIONS]
    if news_df is None or news_df.empty:
        for c in emotion_cols:
            if c not in out.columns:
                out[c] = 0.0
        return out

    news = _normalize_news_df(news_df, text_col=text_col, date_col=date_col, ticker_col=ticker_col)
    text_series = news["titulo"].fillna("").astype(str)
    if "cuerpo" in news.columns:
        text_series = (text_series + " " + news["cuerpo"].fillna("").astype(str)).str.strip()

    emo_rows = text_series.apply(_count_emotions).apply(pd.Series)
    emo_rows = emo_rows.rename(columns={e: f"emo_{e}" for e in EMOTIONS})
    tmp = pd.concat([news[[c for c in [date_col, ticker_col, "fecha"] if c in news.columns]].reset_index(drop=True), emo_rows.reset_index(drop=True)], axis=1)
    day_col = "fecha" if "fecha" in tmp.columns else date_col
    tmp[day_col] = pd.to_datetime(tmp[day_col], errors="coerce")
    keys = join_on or ([day_col, ticker_col] if ticker_col in tmp.columns and ticker_col in out.columns else [day_col])
    agg = tmp.groupby([k for k in keys if k in tmp.columns])[emotion_cols].sum().reset_index()

    # normalize by total emotion hits to get ratios (stable scale)
    total = agg[emotion_cols].sum(axis=1).replace(0, np.nan)
    for c in emotion_cols:
        agg[c] = (agg[c] / total).fillna(0.0)

    # align join keys on out (handle fecha/date name mismatch)
    agg = agg.copy()
    if day_col in agg.columns and date_col in out.columns and day_col != date_col:
        agg = agg.rename(columns={day_col: date_col})
    elif "fecha" in agg.columns and date_col in out.columns and "fecha" != date_col:
        agg = agg.rename(columns={"fecha": date_col})
    merge_keys = [k for k in keys if k in agg.columns and k in out.columns]
    # ensure date key present
    if date_col in agg.columns and date_col in out.columns and date_col not in merge_keys:
        merge_keys.insert(0, date_col)
    if "fecha" in agg.columns and "fecha" in out.columns and "fecha" not in merge_keys:
        merge_keys.insert(0, "fecha")
    # ensure ticker key aligns
    if ticker_col in agg.columns and ticker_col in out.columns and ticker_col not in merge_keys:
        merge_keys.append(ticker_col)
    if not merge_keys:
        for c in emotion_cols:
            if c not in out.columns:
                out[c] = 0.0
        return out
    for k in merge_keys:
        if "date" in k.lower() or k == "fecha":
            out[k] = pd.to_datetime(out[k], errors="coerce").dt.normalize()
            agg[k] = pd.to_datetime(agg[k], errors="coerce").dt.normalize()
    out = out.merge(agg[[k for k in merge_keys if k in agg.columns] + emotion_cols].drop_duplicates(subset=merge_keys), on=merge_keys, how="left")
    for c in emotion_cols:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce").fillna(0.0)
        else:
            out[c] = 0.0
    return out


# --- Co-mention centrality (PAPER-0402, arXiv 1406.7752v2) -------------------
# EXPLORATORY / low-priority candidate features only. The paper builds bank
# networks from news co-occurrences and ranks nodes by information centrality
# as a systemic-risk/discourse descriptor — NOT as a directional predictor.
# Nothing here is wired into training defaults (constants.FEATURE_COLS /
# SENTIMENT_COLS); screen any column in walk-forward before promotion. With
# only 7 nodes centrality is sparse/near-degenerate, so expected value is low.

DEFAULT_COMENTION_TICKERS = ("AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA")

# Company-name aliases so real headlines ("Apple earnings") count as mentions
# of the ticker, not only bare symbols. Keys/values are matched case-insensitively
# on word boundaries.
_COMENTION_ALIASES = {
    "AAPL": ("apple",),
    "MSFT": ("microsoft",),
    "GOOGL": ("google", "alphabet"),
    "AMZN": ("amazon",),
    "META": ("meta", "facebook"),
    "TSLA": ("tesla",),
    "NVDA": ("nvidia",),
}


def _extract_comention_articles(
    news_df: Optional[pd.DataFrame],
    tickers: tuple[str, ...],
    *,
    date_col: str,
    text_col: str,
    ticker_col: str,
) -> list[tuple[pd.Timestamp, frozenset[int]]]:
    """Collapse news rows into articles -> (day, frozenset[ticker indices]).

    Mentions per article = tickers found in the text (symbol or company alias,
    word-boundary, case-insensitive) UNION the row's ``ticker_col`` value.
    Rows describing the same article (same ``article_id``/``url`` if present,
    else identical normalized text on the same day — e.g. the per-ticker
    duplicates produced by per-ticker fetching) are merged so an article is
    counted once. Rows with an unparseable day or no recognized mention are
    dropped.
    """
    import re

    if news_df is None or news_df.empty:
        return []
    day_source = next(
        (c for c in (date_col, "fecha", "day", "timestamp") if c in news_df.columns),
        None,
    )
    if day_source is None:
        return []
    days = _to_naive_day(news_df[day_source])

    if text_col in news_df.columns:
        texts = news_df[text_col]
    elif "titulo" in news_df.columns:
        texts = news_df["titulo"].fillna("").astype(str)
        if "cuerpo" in news_df.columns:
            texts = texts + " " + news_df["cuerpo"].fillna("").astype(str)
    elif "cuerpo" in news_df.columns:
        texts = news_df["cuerpo"]
    else:
        texts = pd.Series([""] * len(news_df), index=news_df.index)

    ticker_values = (
        news_df[ticker_col].tolist() if ticker_col in news_df.columns else [None] * len(news_df)
    )
    id_col = next((c for c in ("article_id", "url") if c in news_df.columns), None)
    id_values = news_df[id_col].tolist() if id_col is not None else [None] * len(news_df)

    patterns = []
    for ticker in tickers:
        alts = [re.escape(ticker)] + [
            re.escape(a) for a in _COMENTION_ALIASES.get(ticker, ()) if a.upper() != ticker
        ]
        patterns.append(re.compile(r"\b(?:" + "|".join(alts) + r")\b", re.IGNORECASE))
    ticker_index = {t: i for i, t in enumerate(tickers)}

    articles: dict[object, list[Any]] = {}
    for pos, (day, raw_text, raw_ticker, raw_id) in enumerate(
        zip(days.tolist(), texts.tolist(), ticker_values, id_values)
    ):
        if pd.isna(day):
            continue
        text = "" if raw_text is None or (isinstance(raw_text, float) and pd.isna(raw_text)) else str(raw_text)
        mentions: set[int] = {i for i, pat in enumerate(patterns) if pat.search(text)}
        if raw_ticker is not None and not (isinstance(raw_ticker, float) and pd.isna(raw_ticker)):
            idx = ticker_index.get(str(raw_ticker).strip().upper())
            if idx is not None:
                mentions.add(idx)
        if not mentions:
            continue
        if id_col is not None and raw_id is not None and not (
            isinstance(raw_id, float) and pd.isna(raw_id)
        ):
            key: object = ("id", id_col, str(raw_id))
        elif " ".join(text.lower().split()):
            key = ("text", day, " ".join(text.lower().split()))
        else:
            key = ("row", pos)
        if key in articles:
            articles[key][1] |= mentions
            articles[key][0] = min(articles[key][0], day)
        else:
            articles[key] = [day, set(mentions)]
    return [(day, frozenset(idxs)) for day, idxs in articles.values() if idxs]


def _daily_comention_counts(
    articles: list[tuple[pd.Timestamp, frozenset[int]]], n_tickers: int
) -> tuple[pd.DatetimeIndex, np.ndarray, np.ndarray]:
    """Per-day mention counts and symmetric co-mention matrices, days sorted."""
    days = sorted({day for day, _ in articles})
    day_pos = {d: i for i, d in enumerate(days)}
    mentions = np.zeros((len(days), n_tickers), dtype=float)
    co = np.zeros((len(days), n_tickers, n_tickers), dtype=float)
    for day, idxs in articles:
        row = day_pos[day]
        ordered = sorted(idxs)
        for i in ordered:
            mentions[row, i] += 1.0
        for a_pos, i in enumerate(ordered):
            for j in ordered[a_pos + 1 :]:
                co[row, i, j] += 1.0
                co[row, j, i] += 1.0
    return pd.DatetimeIndex(days), mentions, co


def _information_centrality(weights: np.ndarray) -> np.ndarray:
    """Stephenson-Zelen information centrality of a weighted undirected graph.

    Equivalent to current-flow closeness: ``(m-1) / sum_j R_ij`` over the
    node's connected component (``R`` = effective resistance from the
    Laplacian pseudoinverse), scaled by ``(m-1)/(n-1)`` so small components
    rank below a fully connected hub. Isolated nodes score 0. Result in [0, 1].
    """
    n = weights.shape[0]
    scores = np.zeros(n, dtype=float)
    if n <= 1 or float(weights.sum()) <= 0.0:
        return scores
    visited: set[int] = set()
    for start in range(n):
        if start in visited:
            continue
        component, stack = [], [start]
        visited.add(start)
        while stack:
            node = stack.pop()
            component.append(node)
            for raw_neighbour in np.flatnonzero(weights[node] > 0):
                neighbour = int(raw_neighbour)
                if neighbour not in visited:
                    visited.add(neighbour)
                    stack.append(neighbour)
        m = len(component)
        if m < 2:
            continue
        sub = weights[np.ix_(component, component)]
        laplacian = np.diag(sub.sum(axis=1)) - sub
        lap_plus = np.linalg.pinv(laplacian, hermitian=True)
        diag = np.diag(lap_plus)
        resistance = np.maximum(diag[:, None] + diag[None, :] - 2.0 * lap_plus, 0.0)
        sums = resistance.sum(axis=1)
        closeness = np.divide(m - 1, sums, out=np.zeros(m), where=sums > 0)
        scores[component] = closeness * ((m - 1) / (n - 1))
    return np.clip(scores, 0.0, 1.0)


def _comention_arrays_for_days(
    articles: list[tuple[pd.Timestamp, frozenset[int]]],
    tickers: tuple[str, ...],
    target_days: pd.DatetimeIndex,
    window_days: Optional[int],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(information centrality, degree, mention count) per target day x ticker.

    Past-only: the window for day ``t`` is ``(t - window_days, t]`` (expanding
    from the first article when ``window_days is None``), so news strictly
    after ``t`` can never change the values at or before ``t``.
    """
    n = len(tickers)
    info = np.zeros((len(target_days), n), dtype=float)
    degree = np.zeros((len(target_days), n), dtype=float)
    counts = np.zeros((len(target_days), n), dtype=float)
    if not articles or len(target_days) == 0 or n == 0:
        return info, degree, counts
    days, mention_daily, co_daily = _daily_comention_counts(articles, n)
    mention_prefix = np.vstack([np.zeros((1, n)), np.cumsum(mention_daily, axis=0)])
    co_prefix = np.vstack([np.zeros((1, n, n)), np.cumsum(co_daily, axis=0)])
    for row, day in enumerate(target_days):
        hi = int(days.searchsorted(day, side="right"))
        if window_days is None:
            lo = 0
        else:
            lo = int(days.searchsorted(day - pd.Timedelta(days=window_days), side="right"))
        if hi <= lo:
            continue
        counts[row] = mention_prefix[hi] - mention_prefix[lo]
        weights = co_prefix[hi] - co_prefix[lo]
        weights = 0.5 * (weights + weights.T)
        info[row] = _information_centrality(weights)
        strength = weights.sum(axis=1)
        if strength.max() > 0:
            degree[row] = strength / strength.max()
    return info, degree, counts


def _check_window_days(window_days: Optional[int]) -> None:
    if window_days is not None and window_days <= 0:
        raise ValueError("window_days must be a positive int or None")


def compute_comention_centrality(
    news_df: Optional[pd.DataFrame],
    tickers: tuple[str, ...] = DEFAULT_COMENTION_TICKERS,
    window_days: Optional[int] = 20,
    date_col: str = "date",
    text_col: str = "text",
    ticker_col: str = "ticker",
) -> pd.DataFrame:
    """Long per-(day, ticker) co-mention centrality frame from raw news.

    Exploratory candidate features (arXiv 1406.7752v2 adaptation — see the
    section banner above); NOT wired into training defaults. One row per
    (news day, ticker) for every ticker in ``tickers`` (zeros included), with
    centrality computed over the trailing ``window_days`` calendar days
    including that day (past-only; ``None`` = expanding). Missing/empty news
    yields an empty frame with the same columns instead of raising.

    Columns: ``date_col``, ``ticker_col``, ``comention_centrality``
    (information centrality, [0,1]), ``comention_degree`` (weighted strength
    normalized by the day's max), ``comention_mention_count`` (articles in
    the window mentioning the ticker).
    """
    _check_window_days(window_days)
    tickers = tuple(dict.fromkeys(str(t).strip().upper() for t in tickers if str(t).strip()))
    cols = [date_col, ticker_col, "comention_centrality", "comention_degree", "comention_mention_count"]
    articles = _extract_comention_articles(news_df, tickers, date_col=date_col, text_col=text_col, ticker_col=ticker_col)
    if not articles or not tickers:
        return pd.DataFrame(columns=cols)
    days = pd.DatetimeIndex(sorted({day for day, _ in articles}))
    info, degree, counts = _comention_arrays_for_days(articles, tickers, days, window_days)
    n = len(tickers)
    return pd.DataFrame(
        {
            date_col: np.repeat(days.values, n),
            ticker_col: np.tile(np.asarray(tickers, dtype=object), len(days)),
            "comention_centrality": info.ravel(),
            "comention_degree": degree.ravel(),
            "comention_mention_count": counts.ravel(),
        }
    )


def add_comention_centrality_features(
    df: pd.DataFrame,
    news_df: Optional[pd.DataFrame] = None,
    tickers: tuple[str, ...] = DEFAULT_COMENTION_TICKERS,
    window_days: Optional[int] = 20,
    date_col: str = "date",
    text_col: str = "text",
    ticker_col: str = "ticker",
) -> pd.DataFrame:
    """Add rolling co-mention centrality features to a frame (exploratory).

    Adaptation of arXiv 1406.7752v2 (bank networks from news co-occurrences +
    information centrality): the co-mention graph is built from the raw news
    corpus BEFORE per-ticker VADER aggregation, and each day's centrality
    uses only news up to that day (trailing ``window_days`` window, current
    day included; ``None`` = expanding). Exploratory/low-priority candidate
    features only — screen in walk-forward before any promotion; do not add
    to training defaults.

    Two modes:

    - Merge mode (``news_df`` given): ``df`` is a price/panel frame. If it
      has ``ticker_col``, each row gets its own ticker's values in columns
      ``comention_centrality``, ``comention_degree``,
      ``comention_mention_count``. Without a ticker column, wide per-ticker
      columns ``comention_centrality_<TICKER>`` (and ``_degree_`` /
      ``_mention_count_`` variants) are added instead.
    - Standalone mode (``news_df is None`` and ``df`` itself looks like news:
      has the text and date columns): returns
      :func:`compute_comention_centrality` for ``df``.

    Missing/empty news (or a missing date column in ``df``) adds zero-filled
    columns rather than raising.
    """
    _check_window_days(window_days)
    tickers = tuple(dict.fromkeys(str(t).strip().upper() for t in tickers if str(t).strip()))
    if news_df is None and (text_col in df.columns or "titulo" in df.columns) and (
        date_col in df.columns or "fecha" in df.columns
    ):
        return compute_comention_centrality(
            df, tickers=tickers, window_days=window_days,
            date_col=date_col, text_col=text_col, ticker_col=ticker_col,
        )

    out = df.copy()
    n_rows = len(out)
    n = len(tickers)
    info = np.zeros((n_rows, n), dtype=float)
    degree = np.zeros((n_rows, n), dtype=float)
    counts = np.zeros((n_rows, n), dtype=float)

    articles = _extract_comention_articles(
        news_df, tickers, date_col=date_col, text_col=text_col, ticker_col=ticker_col
    )
    day_col_out = next((c for c in (date_col, "fecha") if c in out.columns), None)
    if articles and day_col_out is not None and n_rows > 0:
        target = _to_naive_day(out[day_col_out])
        unique_days = pd.DatetimeIndex(sorted({d for d in target.tolist() if not pd.isna(d)}))
        u_info, u_degree, u_counts = _comention_arrays_for_days(articles, tickers, unique_days, window_days)
        day_pos = {d: i for i, d in enumerate(unique_days)}
        row_source = np.array([day_pos.get(d, -1) for d in target.tolist()], dtype=int)
        valid = row_source >= 0
        if valid.any():
            info[valid] = u_info[row_source[valid]]
            degree[valid] = u_degree[row_source[valid]]
            counts[valid] = u_counts[row_source[valid]]

    if ticker_col in out.columns:
        ticker_index = {t: i for i, t in enumerate(tickers)}
        row_ticker = (
            out[ticker_col].astype(str).str.strip().str.upper().map(ticker_index)
        )
        known = row_ticker.notna().to_numpy()
        col_pos = row_ticker.fillna(0).astype(int).to_numpy()
        rows = np.arange(n_rows)
        out["comention_centrality"] = np.where(known, info[rows, col_pos], 0.0)
        out["comention_degree"] = np.where(known, degree[rows, col_pos], 0.0)
        out["comention_mention_count"] = np.where(known, counts[rows, col_pos], 0.0)
    else:
        for j, ticker in enumerate(tickers):
            out[f"comention_centrality_{ticker}"] = info[:, j]
            out[f"comention_degree_{ticker}"] = degree[:, j]
            out[f"comention_mention_count_{ticker}"] = counts[:, j]
    return out
