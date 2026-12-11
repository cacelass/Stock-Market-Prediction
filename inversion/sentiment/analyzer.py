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
"""
from __future__ import annotations

import logging
from typing import Dict

import pandas as pd
from nltk.sentiment.vader import SentimentIntensityAnalyzer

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
        return pd.DataFrame(columns=[date_col, "mean_compound", "median_compound", "std_compound", "count", "pos_count", "neg_count", "neu_count", "pos_ratio", "neg_ratio", "neutral_ratio"])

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
    ticker: str = None,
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


def main():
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
