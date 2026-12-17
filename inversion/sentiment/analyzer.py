"""
Analizador de sentimiento con VADER para noticias financieras.

Clasifica titulares y cuerpos con VADER (nltk) y produce scores:
  - Por noticia: compound, pos, neg, neu
  - Agregado por día y ticker: media, mediana, count

Incluye léxico financiero ligero sobre VADER base:
  - Términos de mercado: bull, bear, crash, rally, etc.
  - Términos de apuestas: odds, stake, edge, value, etc.

Uso:
    from inversion.sentiment.analyzer import (
        analyze_news, compute_daily_sentiment
    )

    # Analizar noticias
    scores = analyze_news(df_news)

    # Agregar por día/ticker
    daily = compute_daily_sentiment(scores, ticker="laliga")

API SENT-002 (analyze_ticker / score_text / score_news_df / daily_sentiment):
    from inversion.sentiment.analyzer import analyze_ticker

    daily = analyze_ticker("NVDA")  # puntúa data/raw/news_NVDA.csv por día
"""
from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
from typing import Dict

import pandas as pd
from nltk.sentiment.vader import SentimentIntensityAnalyzer

from inversion.sentiment.fetch import fetch_news
from inversion.utils import paths

logger = logging.getLogger(__name__)

# ── Léxico financiero ligero ────────────────────────────────────────────────────
# Se añade al léxico base de VADER para mejorar la detección en contexto financiero.

_FINANCIAL_POSITIVE = [
    "bull", "rally", "surge", "soar", "gain", "profit", "growth",
    "optimistic", "positive", "beat", "outperform", "upgrade",
    "breakout", "momentum", "rebound", "recovery", "strong",
    "overvalued", "undervalued", "edge", "value", "alpha",
    "stake", "payout", "odds", "betting", "favorable",
    "laLiga", "Premier", "Bundesliga", "SerieA", "Champions",
]

_FINANCIAL_NEGATIVE = [
    "bear", "crash", "plunge", "drop", "loss", "decline",
    "pessimistic", "negative", "miss", "underperform", "downgrade",
    "breakdown", "downturn", "slump", "recession", "weak",
    "overvalued", "toxic", "scandal", "injury", "suspension",
    "red card", "relegation", "bankruptcy", "default",
]

# Construir diccionario VADER personalizado
_FINANCIAL_SENTIMENT = {}
for word in _FINANCIAL_POSITIVE:
    _FINANCIAL_SENTIMENT[word.lower()] = 1.5  # +1.5 (VADER usa -3 a +3)
for word in _FINANCIAL_NEGATIVE:
    _FINANCIAL_SENTIMENT[word.lower()] = -1.5  # -1.5

# ── Léxico SENT-002 ────────────────────────────────────────────────────────────
# Jerga de mercados con score VADER explícito (positivo = alcista) y léxico
# Loughran-McDonald del repo, superpuestos sobre el analizador base de la API
# SENT-002 (analyze_ticker / score_news_df), sin tocar el de analyze_news.
FINANCIAL_LEXICON: dict[str, float] = {
    "bullish": 2.5, "bearish": -2.5, "outperform": 2.2, "underperform": -2.2,
    "upgrade": 2.0, "downgrade": -2.0, "beat": 1.8, "miss": -1.8,
    "rally": 2.3, "selloff": -2.0, "surge": 2.0, "plunge": -2.2,
    "soar": 2.2, "tumble": -2.0, "skyrocket": 2.5, "crash": -3.0,
    "boom": 2.0, "slump": -2.0, "record": 1.5, "weakness": -1.2,
    "strong": 1.5, "weak": -1.2, "profit": 1.5, "loss": -1.5,
    "growth": 1.5, "decline": -1.5, "exceed": 1.5, "fell": -1.5,
    "raised": 1.3, "cut": -1.3, "guidance": 0.4, "earnings": 0.3,
    "revenue": 0.3, "eps": 0.3,
}

# Ruta al léxico Loughran-McDonald embebido en el repo.
LM_LEXICON_PATH = Path(__file__).resolve().parent / "loughran_mcdonald.json"

# Scores moderados para LM (no dominan VADER, solo matizan).
LM_POSITIVE_SCORE = 1.0
LM_NEGATIVE_SCORE = -1.0

# Analizador SENT-002 con caché (se construye una sola vez).
_SENTIMENT_ANALYZER: SentimentIntensityAnalyzer | None = None


def _get_vader_analyzer() -> SentimentIntensityAnalyzer:
    """
    Inicializa VADER con léxico financiero personalizado.

    Descarga los datos de nltk si es necesario.
    """
    import nltk
    try:
        nltk.data.find('sentiment/vader_lexicon.zip')
    except LookupError:
        nltk.download('vader_lexicon', quiet=True)

    analyzer = SentimentIntensityAnalyzer()

    # Añadir léxico financiero
    analyzer.lexicon.update(_FINANCIAL_SENTIMENT)

    return analyzer


def _get_sentiment_analyzer() -> SentimentIntensityAnalyzer:
    """Analizador de la API SENT-002: VADER base + léxico financiero + LM.

    Se construye una sola vez sobre una *copia* del analizador base para no
    mutarlo: analyze_news conserva exactamente su comportamiento.
    """
    global _SENTIMENT_ANALYZER
    if _SENTIMENT_ANALYZER is None:
        analyzer = copy.deepcopy(_get_vader_analyzer())
        analyzer.lexicon.update(FINANCIAL_LEXICON)
        if LM_LEXICON_PATH.exists():
            lm_data = json.loads(LM_LEXICON_PATH.read_text(encoding="utf-8"))
            for word in lm_data.get("positive", []):
                analyzer.lexicon[word] = LM_POSITIVE_SCORE
            for word in lm_data.get("negative", []):
                analyzer.lexicon[word] = LM_NEGATIVE_SCORE
        _SENTIMENT_ANALYZER = analyzer
    return _SENTIMENT_ANALYZER


def analyze_news(
    df: pd.DataFrame,
    title_col: str = "titulo",
    body_col: str = "cuerpo",
    ticker_col: str = "ticker",
) -> pd.DataFrame:
    """
    Analiza sentimiento de noticias con VADER.

    Args:
        df: DataFrame con columnas 'titulo' y 'cuerpo'
        title_col: Nombre de columna del título
        body_col: Nombre de columna del cuerpo
        ticker_col: Nombre de columna del ticker

    Returns:
        DataFrame con scores añadidos: compound, pos, neg, neu, label
    """
    analyzer = _get_vader_analyzer()

    scores = []
    for _, row in df.iterrows():
        text = str(row.get(title_col, "")) + " " + str(row.get(body_col, ""))
        text = text.lower()

        # Scores VADER
        vs = analyzer.polarity_scores(text)

        # Etiqueta basada en compound
        if vs["compound"] >= 0.2:
            label = "positive"
        elif vs["compound"] <= -0.2:
            label = "negative"
        else:
            label = "neutral"

        scores.append({
            "compound": vs["compound"],
            "pos": vs["pos"],
            "neg": vs["neg"],
            "neu": vs["neu"],
            "label": label,
        })

    # Añadir columnas al DataFrame
    df = df.copy()
    score_df = pd.DataFrame(scores)
    for col in ["compound", "pos", "neg", "neu", "label"]:
        df[col] = score_df[col]

    return df


def compute_daily_sentiment(
    df: pd.DataFrame,
    ticker: str,
    date_col: str = "fecha",
) -> pd.DataFrame:
    """
    Agrega scores de sentimiento por día y ticker.

    Args:
        df: DataFrame con columnas de sentimiento (compound, label, etc.)
        ticker: Ticker/liga para filtrar
        date_col: Nombre de columna de fecha

    Returns:
        DataFrame con métricas diarias: mean_compound, median_compound, count, pos_ratio
    """
    if ticker and "ticker" in df.columns:
        df = df[df["ticker"].astype(str).str.upper() == str(ticker).upper()]

    if df.empty:
        return pd.DataFrame(
            columns=[
                date_col, "mean_compound", "median_compound", "std_compound", "count",
                "pos_count", "neg_count", "neu_count", "pos_ratio", "neg_ratio", "neutral_ratio",
            ]
        )

    work = df.copy()
    work[date_col] = pd.to_datetime(work[date_col], errors="coerce")
    work = work.dropna(subset=[date_col])
    if "compound" not in work.columns:
        work["compound"] = 0.0
    if "label" not in work.columns:
        work["label"] = "neutral"

    # Agrupar por fecha
    daily = work.groupby(pd.Grouper(key=date_col, freq="D")).agg(
        mean_compound=("compound", "mean"),
        median_compound=("compound", "median"),
        std_compound=("compound", "std"),
        count=("compound", "count"),
        pos_count=("label", lambda x: (x == "positive").sum()),
        neg_count=("label", lambda x: (x == "negative").sum()),
        neu_count=("label", lambda x: (x == "neutral").sum()),
    ).reset_index()

    # Calcular ratios
    daily["pos_ratio"] = daily["pos_count"] / daily["count"].clip(lower=1)
    daily["neg_ratio"] = daily["neg_count"] / daily["count"].clip(lower=1)
    daily["neutral_ratio"] = daily["neu_count"] / daily["count"].clip(lower=1)

    logger.info(
        "Sentimiento diario para %s: %d días, mean_compound=%.3f",
        ticker, len(daily), daily["mean_compound"].mean() if len(daily) > 0 else 0
    )

    return daily


def compute_overall_sentiment(
    df: pd.DataFrame,
    ticker: str | None = None,
) -> Dict[str, float]:
    """
    Calcula sentimiento global para un ticker.

    Returns:
        dict con mean_compound, pos_ratio, neg_ratio, neutral_ratio, count
    """
    if ticker and ticker in df.columns:
        df = df[df[ticker] == ticker]

    if len(df) == 0:
        return {"mean_compound": 0.0, "pos_ratio": 0.0, "neg_ratio": 0.0, "neutral_ratio": 0.0, "count": 0}

    mean_compound = float(df["compound"].mean())
    pos_ratio = float((df["label"] == "positive").mean())
    neg_ratio = float((df["label"] == "negative").mean())
    neutral_ratio = float((df["label"] == "neutral").mean())

    logger.info(
        "Sentimiento global %s: compound=%.3f | pos=%.1f%% neg=%.1f%% neu=%.1f%% (n=%d)",
        ticker, mean_compound, pos_ratio * 100, neg_ratio * 100, neutral_ratio * 100, len(df)
    )

    return {
        "mean_compound": mean_compound,
        "pos_ratio": pos_ratio,
        "neg_ratio": neg_ratio,
        "neutral_ratio": neutral_ratio,
        "count": len(df),
    }


# ── API SENT-002: scoring y agregado diario por ticker ────────────────────────
# Funciones públicas históricas (analyze_ticker/score_text/score_news_df/
# daily_sentiment), consumidas por agents/agents/sentiment_agent.py. Comparten
# un único núcleo de scoring (_get_sentiment_analyzer).


def score_text(text: str) -> float:
    """Score compuesto de un texto con el léxico SENT-002, acotado en [-1, 1]."""
    return float(_get_sentiment_analyzer().polarity_scores(text)["compound"])


def score_news_df(df: pd.DataFrame, text_cols: list[str] | None = None) -> pd.DataFrame:
    """Añade columnas neg/neu/pos/compound (VADER) al DataFrame de noticias.

    El texto se forma concatenando las columnas indicadas (por defecto
    titulo y cuerpo). No modifica el DataFrame original ni sus columnas
    (p. ej. conserva la etiqueta manual 'label').
    """
    analyzer = _get_sentiment_analyzer()
    cols = text_cols or ["titulo", "cuerpo"]
    out = df.copy()
    text = out[cols].fillna("").astype(str).agg(" ".join, axis=1)
    scores = text.map(analyzer.polarity_scores)
    out["neg"] = scores.map(lambda s: float(s["neg"]))
    out["neu"] = scores.map(lambda s: float(s["neu"]))
    out["pos"] = scores.map(lambda s: float(s["pos"]))
    out["compound"] = scores.map(lambda s: float(s["compound"]))
    return out


def daily_sentiment(df: pd.DataFrame, ticker: str = "") -> pd.DataFrame:
    """Agrega el score compuesto medio por (fecha, ticker). Sin aleatoriedad.

    Si el DataFrame no trae columna 'ticker', se usa el parámetro ticker.
    Añade 'noticias' (número de titulares por grupo) para verificar a mano
    la media: compound = mean de los compound de cada noticia.
    """
    out = df.copy()
    if "ticker" not in out.columns:
        out["ticker"] = ticker
    out["fecha"] = pd.to_datetime(out["fecha"], utc=True).dt.date
    return (
        out.groupby(["fecha", "ticker"], sort=True)["compound"]
        .agg(["mean", "size"])
        .reset_index()
        .rename(columns={"mean": "compound", "size": "noticias"})
    )


def analyze_ticker(ticker: str) -> pd.DataFrame:
    """Puntúa las noticias de <ticker> y devuelve el agregado diario.

    Busca data/raw/news_<TICKER>_live.csv y _gdelt.csv (y de fallback
    news_<TICKER>.csv); si no existe ninguno, descarga RSS con fetch_news.
    """
    ticker_upper = ticker.upper()
    csv_path_live = paths.RAW_DATA_DIR / f"news_{ticker_upper}_live.csv"
    csv_path_gdelt = paths.RAW_DATA_DIR / f"news_{ticker_upper}_gdelt.csv"
    csv_path_fallback = paths.RAW_DATA_DIR / f"news_{ticker_upper}.csv"
    if csv_path_live.exists() and csv_path_gdelt.exists():
        df = pd.concat(
            [pd.read_csv(csv_path_live), pd.read_csv(csv_path_gdelt)],
            ignore_index=True,
        ).drop_duplicates(subset=["titulo"])
    elif csv_path_live.exists():
        df = pd.read_csv(csv_path_live)
    elif csv_path_gdelt.exists():
        df = pd.read_csv(csv_path_gdelt)
    elif csv_path_fallback.exists():
        df = pd.read_csv(csv_path_fallback)
    else:
        fetch_news(ticker)
        df = pd.read_csv(csv_path_fallback)
    return daily_sentiment(score_news_df(df), ticker=ticker_upper)


def main() -> None:
    """Entry-point CLI para análisis de sentimiento."""
    import argparse

    parser = argparse.ArgumentParser(description="Analizar sentimiento con VADER")
    parser.add_argument(
        "--input", default="data/raw/news_laliga.csv",
        help="Ruta al CSV de noticias (default: data/raw/news_laliga.csv)"
    )
    parser.add_argument(
        "--ticker", default="laliga",
        help="Ticker/liga para filtrar (default: laliga)"
    )
    parser.add_argument(
        "--output", default=None,
        help="Ruta para guardar scores (default: stdout)"
    )

    args = parser.parse_args()

    # Cargar noticias
    df = pd.read_csv(args.input)
    print(f"Cargadas {len(df)} noticias desde {args.input}")

    # Analizar sentimiento
    df_scores = analyze_news(df)
    print(f"Scores calculados: {len(df_scores)} noticias")

    # Sentimiento global
    overall = compute_overall_sentiment(df_scores, args.ticker)
    print(f"\nSentimiento global ({args.ticker}):")
    print(f"  Compound: {overall['mean_compound']:.3f}")
    print(f"  Positive: {overall['pos_ratio']*100:.1f}%")
    print(f"  Negative: {overall['neg_ratio']*100:.1f}%")
    print(f"  Neutral: {overall['neutral_ratio']*100:.1f}%")

    # Sentimiento diario
    daily = compute_daily_sentiment(df_scores, args.ticker)
    print("\nÚltimos 5 días:")
    for _, row in daily.tail(5).iterrows():
        print(f"  {row['fecha'].date()}: compound={row['mean_compound']:.3f} (n={int(row['count'])})")

    # Guardar resultados
    if args.output:
        df_scores.to_csv(args.output, index=False)
        print(f"\nResultados guardados en {args.output}")


if __name__ == "__main__":
    main()
