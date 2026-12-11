"""
social.py — Interfaz enchufable para sentimiento social (sin integraciones falsas).

NO hay API social integrada (Twitter/X, Reddit, etc.) porque no hay credenciales
ni fuente configurada en este proyecto. Este módulo define un contrato pequeño
para que cualquier fuente social (RSS alternativo, export CSV, scraper propio,
API de pago) se pueda conectar y producir el MISMO esquema de sentimiento diario
que las noticias (`DAILY_SENTIMENT_COLUMNS`), de forma que el merge al dataset
sea idéntico.

Cómo enchufar una fuente social real:
  1) Implementa una función/clase que devuelva un DataFrame con columnas mínimas:
       fecha (datetime/str, UTC o tz-aware), titulo/texto, cuerpo (opcional), fuente
     opcionalmente ya con 'ticker'.
  2) Normaliza y puntúa con el pipeline existente:
       from inversion.sentiment.pipeline import normalize_news_timestamps, score_news, aggregate_daily_sentiment
       news = normalize_news_timestamps(my_social_df, date_col="fecha")
       scored = score_news(news, method="vader")   # o "both"
       daily = aggregate_daily_sentiment(scored, ticker="NVDA")
  3) Guarda/une como cualquier otra fuente:
       daily.to_csv("data/raw/social_NVDA_daily_sentiment.csv", index=False)

Ejemplo (CSV exportado manualmente de una red/RSS alternativo):
  see `load_social_csv()` abajo.

Formato CSV esperado (mínimo):
  fecha,titulo,cuerpo,fuente
  2025-01-10 15:30:00+00:00,"$NVDA beats expectations","...","reddit/rss"
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Protocol

import pandas as pd

from inversion.sentiment.pipeline import (
    DAILY_SENTIMENT_COLUMNS,
    aggregate_daily_sentiment,
    normalize_news_timestamps,
    score_news,
)


class SocialSentimentSource(Protocol):
    """Contrato mínimo para una fuente social enchufable."""

    name: str

    def fetch(self, ticker: str, *, start: Optional[str] = None, end: Optional[str] = None) -> pd.DataFrame:
        """Devuelve noticias/posts crudos con columnas fecha,titulo,cuerpo,fuente."""
        ...


@dataclass
class SocialCSVSource:
    """Fuente social basada en un CSV local (export manual / RSS alternativo).

    Es la forma honesta de integrar señales sociales sin inventar APIs: exporta
    posts a CSV y enchúfalos aquí.
    """

    path: Path
    name: str = "social_csv"
    date_col: str = "fecha"
    text_col: str = "titulo"
    body_col: str = "cuerpo"
    source_col: str = "fuente"

    def fetch(self, ticker: str, *, start: Optional[str] = None, end: Optional[str] = None) -> pd.DataFrame:
        df = pd.read_csv(self.path)
        # Normalizar nombres mínimos esperados por el pipeline.
        out = pd.DataFrame()
        out["fecha"] = pd.to_datetime(df[self.date_col], errors="coerce", utc=True) if self.date_col in df.columns else pd.NaT
        out["titulo"] = df[self.text_col].astype(str) if self.text_col in df.columns else ""
        out["cuerpo"] = df[self.body_col].astype(str) if self.body_col in df.columns else ""
        out["fuente"] = df[self.source_col].astype(str) if self.source_col in df.columns else self.name
        out["ticker"] = str(ticker).upper()
        if start:
            out = out[out["fecha"] >= pd.to_datetime(start, utc=True)]
        if end:
            out = out[out["fecha"] <= pd.to_datetime(end, utc=True)]
        return out.reset_index(drop=True)


def load_social_csv(path: str | Path, ticker: str, *, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Carga un CSV social/exportado y lo devuelve en el esquema crudo del pipeline."""
    return SocialCSVSource(path=Path(path)).fetch(ticker, start=start, end=end)


def social_csv_to_daily_sentiment(
    path: str | Path,
    ticker: str,
    *,
    start: str | None = None,
    end: str | None = None,
    market_tz: str = "America/New_York",
    score_method: str = "vader",
) -> pd.DataFrame:
    """Convierte un CSV social a sentimiento diario (mismo esquema que noticias).

    No hace red. No inventa datos: solo lee el CSV que tú aportes.
    """
    raw = load_social_csv(path, ticker, start=start, end=end)
    if raw.empty:
        return pd.DataFrame(columns=DAILY_SENTIMENT_COLUMNS)
    news = normalize_news_timestamps(raw, date_col="fecha", market_tz=market_tz)
    scored = score_news(news, method=score_method)
    return aggregate_daily_sentiment(scored, ticker=ticker, date_col="news_date")
