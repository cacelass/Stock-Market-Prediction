"""
pipeline.py — Ruta clara y usable para sentimiento de noticias (VADER/LM).

Flujo end-to-end (sin leakage, timezone-safe):
  1) fetch:      descarga noticias (RSS reciente o GDELT histórico)
  2) score:      puntúa cada noticia (VADER y/o léxico Loughran-McDonald)
  3) aggregate:  agrega a diario por ticker
  4) merge:      une al dataset de precios por fecha de trading (solo noticias
                 disponibles antes/en el cierre -> sin look-ahead)

Uso rápido (CLI):
  # Noticias recientes (RSS) + scoring + agregado diario
  python -m inversion.sentiment.pipeline --ticker NVDA --source rss

  # Histórico (GDELT) + scoring + agregado diario
  python -m inversion.sentiment.pipeline --ticker NVDA --source gdelt --start 2024-01-01 --end 2024-06-01

  # Solo puntuar un CSV de noticias ya descargado (sin red)
  python -m inversion.sentiment.pipeline --ticker NVDA --news-csv data/raw/news_NVDA.csv --no-fetch

  # Enriquecer un dataset ml_ready con sentimiento diario ya calculado
  python -m inversion.sentiment.pipeline --ticker NVDA --enrich data/processed/NVDA_ml_ready.csv --no-fetch

  # Fetch sin archivo diario de crudos (solo el CSV canónico acumulado)
  python -m inversion.sentiment.pipeline --ticker NVDA --source rss --no-archive

Notas de leakage/timezone:
  - Las fechas de noticias se interpretan como UTC (RSS/GDELT).
  - Se convierten a la zona del mercado (por defecto America/New_York) y se
    asignan a la fecha de trading efectiva: si la noticia llega DESPUÉS del
    cierre (16:00 ET por defecto), cuenta para el SIGUIENTE día de trading.
    Así nunca se usa información posterior al cierre en la barra del mismo día.
  - El merge con precios es left-join por fecha (YYYY-MM-DD) y rellena NaN con 0
    (neutral / sin noticias), de forma determinista.
"""
from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional, Any
import numpy as np
import pandas as pd

from inversion.utils import paths
from inversion.utils.market_calendar import is_trading_day, next_trading_day

logger = logging.getLogger(__name__)

# Columnas mínimas de noticias crudas
NEWS_COLUMNS = ["fecha", "titulo", "cuerpo", "fuente"]

# Columnas de sentimiento diario (salida estable / esquema común)
DAILY_SENTIMENT_COLUMNS = [
    "date",
    "ticker",
    "sentiment_compound",
    "sentiment_pos",
    "sentiment_neg",
    "sentiment_neu",
    "sentiment_std",
    "sentiment_news_count",
    "sentiment_pos_ratio",
    "sentiment_neg_ratio",
    "sentiment_neutral_ratio",
    "sentiment_lm_polarity",
    "sentiment_lm_uncertainty",
    "sentiment_lm_net_tone",
]


def _empty_daily_sentiment() -> pd.DataFrame:
    return pd.DataFrame(columns=DAILY_SENTIMENT_COLUMNS)


class _HTMLTextExtractor(HTMLParser):
    """Acumula el texto visible de un fragmento HTML (descarta tags/atributos)."""

    _BLOCK_TAGS = {
        "address", "article", "blockquote", "div", "figure", "footer", "header",
        "h1", "h2", "h3", "h4", "h5", "h6", "li", "ol", "p", "pre", "section",
        "table", "tr", "ul",
    }

    def __init__(self) -> None:
        # convert_charrefs=True: &amp; / &nbsp; / &#39; llegan ya desescapados en data.
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0  # dentro de <script>/<style>: su texto no es noticia

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._skip_depth += 1
        elif tag == "br" or tag in self._BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag in self._BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self.parts.append(data)


def strip_html(text: object) -> str:
    """Devuelve el texto visible de `text` sin markup HTML, con espacios colapsados.

    El `cuerpo` del RSS de Google News no es texto de artículo: es HTML de
    anchors (`<a href="https://news.google.com/rss/articles/…">titular</a>
    &nbsp;<font>Fuente</font>`), así que sin limpiar, VADER/LM puntúan la
    sopa de tags/atributos en vez de la noticia (bug B2 de
    `docs/research/live_sentiment_smoke.md`). Aquí se convierte cada
    `<a …>texto</a>` en su texto, se descartan el resto de tags y atributos,
    se desescapan las entidades HTML y se colapsa el whitespace (incl. los
    `&nbsp;`). `None`/`NaN`/vacío -> `""`; texto plano queda intacto salvo
    el colapso de espacios.
    """
    if text is None:
        return ""
    try:
        if pd.isna(text):
            return ""
    except (TypeError, ValueError):
        pass  # p. ej. un array: no escalar, se trata como texto más abajo
    raw = str(text)
    if not raw.strip():
        return ""
    parser = _HTMLTextExtractor()
    parser.feed(raw)
    parser.close()
    return " ".join("".join(parser.parts).replace("\xa0", " ").split())


def _effective_trading_date(day: Optional[date], post_close: bool) -> Optional[date]:
    """Día de trading al que se imputa una noticia (None si la fecha es NaT).

    Post-cierre -> siguiente día de trading. Sábado/domingo/festivo (a
    cualquier hora) -> siguiente día de trading. Día de trading pre-cierre ->
    el mismo día.
    """
    if day is None or pd.isna(day):
        return None
    if post_close or not is_trading_day(day):
        return next_trading_day(day)
    return day


def normalize_news_timestamps(
    df: pd.DataFrame,
    date_col: str = "fecha",
    market_tz: str = "America/New_York",
    close_hour: int = 16,
    close_minute: int = 0,
) -> pd.DataFrame:
    """Asigna cada noticia a su fecha de trading efectiva (sin leakage).

    - Parsea la fecha como UTC (si viene naive, se asume UTC).
    - Convierte a `market_tz`.
    - Si la hora es >= cierre del mercado, la noticia se desplaza al siguiente
      día de TRADING del calendario NYSE (`inversion.utils.market_calendar`),
      no +1 día natural: una noticia de viernes por la tarde cuenta para el
      lunes, nunca para el sábado, y la víspera de un festivo salta el festivo.
    - Las noticias de sábado/domingo o de un festivo (antes o después del
      cierre) se ruedan al siguiente día de trading, de modo que `news_date`
      nunca cae en fin de semana ni en festivo y sí puede unirse a un
      calendario de trading NYSE.
    - Devuelve columna `news_date` (datetime64[ns] normalizada a medianoche,
      naive, representando el día de trading) y conserva la original.

    Esto evita leakage: una noticia publicada tras el cierre no puede influir
    en la predicción de ese mismo día.

    Aproximación: el calendario NYSE es rule-based y no modela cierres
    extraordinarios ni medias sesiones (ver `market_calendar`); la dirección
    anti-leakage no se ve afectada.
    """
    out = df.copy()
    if date_col not in out.columns:
        raise ValueError(f"Columna de fecha '{date_col}' no existe en noticias")

    ts = pd.to_datetime(out[date_col], errors="coerce", utc=True)
    # Convertir a hora del mercado (tz-aware) para decidir si llegó post-cierre.
    try:
        local = ts.dt.tz_convert(market_tz)
    except Exception:
        # Fallback robusto: si la zona no está disponible, mantener UTC.
        local = ts

    close_minutes = close_hour * 60 + close_minute
    local_minutes = local.dt.hour * 60 + local.dt.minute
    after_close = local_minutes >= close_minutes

    # Fecha de trading efectiva (naive, medianoche) según el calendario NYSE:
    # post-cierre -> siguiente día de trading; fin de semana/festivo -> siguiente
    # día de trading. No +1 día natural: la noticia de un viernes noche cuenta
    # para el lunes, nunca para el sábado (bug B1: las fechas de fin de semana
    # quedaban huérfanas al unirse a los precios), y la víspera de un festivo
    # salta el festivo en vez de caer en él.
    out["news_date"] = pd.to_datetime([_effective_trading_date(day, bool(post_close)) for day, post_close in zip(local.dt.date, after_close)])
    # Mantener la fecha original parseada (UTC) para trazabilidad.
    out["news_ts_utc"] = ts
    return out


def score_news(
    df: pd.DataFrame,
    method: str = "both",
    title_col: str = "titulo",
    body_col: str = "cuerpo",
) -> pd.DataFrame:
    """Puntúa noticias con VADER y/o Loughran-McDonald.

    method:
      - 'vader': compound/pos/neg/neu/label (VADER + léxico financiero ligero)
      - 'lm'   : polarity/intensity/uncertainty/net_tone (Loughran-McDonald)
      - 'both' : ambas (recomendado)

    Decisión de scoring (bug B2): se mantiene el comportamiento previo de
    puntuar título+cuerpo combinados en un solo texto — el título no se
    puntúa por separado —, pero antes de puntuar se limpia el HTML de
    título/cuerpo con `strip_html` (el `cuerpo` RSS es sopa de anchors de
    Google News). La limpieza se aplica en esta frontera de scoring, sobre
    una copia: el DataFrame de entrada (y el CSV crudo en disco) no se
    modifica; el DataFrame devuelto lleva titulo/cuerpo ya limpios.
    """
    if method not in {"vader", "lm", "both"}:
        raise ValueError("method debe ser 'vader', 'lm' o 'both'")

    out = df.copy()
    for col in (title_col, body_col):
        if col in out.columns:
            out[col] = out[col].apply(strip_html)
    text = (
        out.get(title_col, pd.Series("", index=out.index)).fillna("").astype(str)
        + " "
        + out.get(body_col, pd.Series("", index=out.index)).fillna("").astype(str)
    ).str.strip()

    if method in {"vader", "both"}:
        from inversion.sentiment.analyzer import analyze_news

        out = analyze_news(out, title_col=title_col, body_col=body_col, ticker_col="ticker")

    if method in {"lm", "both"}:
        from inversion.sentiment.financial_sentiment import score_text as lm_score_text

        lm_rows = text.apply(lm_score_text).apply(pd.Series)
        for col in ["polarity", "intensity", "uncertainty", "net_tone", "pos_count", "neg_count"]:
            if col in lm_rows.columns:
                out[f"lm_{col}"] = pd.to_numeric(lm_rows[col], errors="coerce").fillna(0.0)

    return out


def aggregate_daily_sentiment(
    df: pd.DataFrame,
    ticker: str,
    date_col: str = "news_date",
) -> pd.DataFrame:
    """Agrega noticias puntuadas a métricas diarias por ticker.

    Espera columnas de VADER (`compound`, `pos`, `neg`, `neu`, `label`) y/o
    LM (`lm_*`). Si faltan, las rellena con neutro/0.
    """
    if df is None or df.empty:
        empty = _empty_daily_sentiment()
        return empty

    out = df.copy()
    if date_col not in out.columns:
        # Intentar normalizar desde 'fecha'
        if "fecha" in out.columns:
            out = normalize_news_timestamps(out, date_col="fecha")
            date_col = "news_date"
        else:
            raise ValueError(f"No se encuentra columna de fecha '{date_col}' para agregar")

    out[date_col] = pd.to_datetime(out[date_col], errors="coerce").dt.normalize()
    out = out.dropna(subset=[date_col])
    if out.empty:
        return _empty_daily_sentiment()

    # Asegurar columnas base VADER
    if "compound" not in out.columns:
        out["compound"] = 0.0
    if "label" not in out.columns:
        out["label"] = np.where(out["compound"] >= 0.2, "positive", np.where(out["compound"] <= -0.2, "negative", "neutral"))
    for c in ("pos", "neg", "neu"):
        if c not in out.columns:
            out[c] = 0.0

    grouped = out.groupby(date_col)
    daily = grouped.agg(
        sentiment_compound=("compound", "mean"),
        sentiment_pos=("pos", "mean"),
        sentiment_neg=("neg", "mean"),
        sentiment_neu=("neu", "mean"),
        sentiment_std=("compound", "std"),
        sentiment_news_count=("compound", "count"),
        _pos_count=("label", lambda x: int((x == "positive").sum())),
        _neg_count=("label", lambda x: int((x == "negative").sum())),
        _neu_count=("label", lambda x: int((x == "neutral").sum())),
    ).reset_index().rename(columns={date_col: "date"})

    daily["sentiment_pos_ratio"] = daily["_pos_count"] / daily["sentiment_news_count"].clip(lower=1)
    daily["sentiment_neg_ratio"] = daily["_neg_count"] / daily["sentiment_news_count"].clip(lower=1)
    daily["sentiment_neutral_ratio"] = daily["_neu_count"] / daily["sentiment_news_count"].clip(lower=1)
    daily["sentiment_std"] = pd.to_numeric(daily["sentiment_std"], errors="coerce").fillna(0.0)

    # Agregados LM si existen
    if "lm_polarity" in out.columns:
        lm = out.groupby(date_col).agg(
            sentiment_lm_polarity=("lm_polarity", "mean"),
            sentiment_lm_uncertainty=("lm_uncertainty", "mean"),
            sentiment_lm_net_tone=("lm_net_tone", "mean"),
        ).reset_index().rename(columns={date_col: "date"})
        daily = daily.merge(lm, on="date", how="left")
    else:
        daily["sentiment_lm_polarity"] = 0.0
        daily["sentiment_lm_uncertainty"] = 0.0
        daily["sentiment_lm_net_tone"] = 0.0

    daily["ticker"] = str(ticker).upper()
    daily = daily.drop(columns=["_pos_count", "_neg_count", "_neu_count"])

    # Orden y esquema estable
    for col in DAILY_SENTIMENT_COLUMNS:
        if col not in daily.columns:
            daily[col] = 0.0
    daily = daily[DAILY_SENTIMENT_COLUMNS].sort_values(["ticker", "date"]).reset_index(drop=True)
    return daily


def enrich_dataset_with_sentiment(
    price_df: pd.DataFrame,
    ticker: str,
    news_df: Optional[pd.DataFrame] = None,
    sentiment_daily_df: Optional[pd.DataFrame] = None,
    date_col: str = "timestamp",
    market_tz: str = "America/New_York",
    close_hour: int = 16,
    close_minute: int = 0,
) -> pd.DataFrame:
    """Enriquece un DataFrame de precios con sentimiento diario (sin leakage).

    - Si se pasa `sentiment_daily_df`, se usa directamente (debe tener `date`).
    - Si se pasa `news_df`, se normaliza (timezone + cutoff de cierre), se
      puntúa (VADER+LM) y se agrega a diario antes de unir.
    - Si no hay noticias, se añaden columnas de sentimiento a 0 (neutro).

    El join es por fecha de trading efectiva (YYYY-MM-DD). Nunca se usan
    noticias posteriores al cierre para la misma barra (se desplazan al día
    siguiente en `normalize_news_timestamps`).
    """
    out = price_df.copy()
    if date_col not in out.columns:
        raise ValueError(f"Columna de fecha '{date_col}' no existe en price_df")

    # Normalizar fecha de precio a día (naive). Los precios diarios representan
    # la sesión de ese día; el sentimiento se alinea a esa fecha efectiva.
    out["_price_date"] = pd.to_datetime(out[date_col], errors="coerce")
    # Si viene tz-aware, convertir a market tz antes de quedarnos con la fecha.
    if getattr(out["_price_date"].dt, "tz", None) is not None:
        try:
            out["_price_date"] = out["_price_date"].dt.tz_convert(market_tz).dt.normalize().dt.tz_localize(None)
        except Exception:
            out["_price_date"] = out["_price_date"].dt.tz_convert("UTC").dt.normalize().dt.tz_localize(None)
    else:
        out["_price_date"] = out["_price_date"].dt.normalize()

    daily = None
    if sentiment_daily_df is not None and not sentiment_daily_df.empty:
        daily = sentiment_daily_df.copy()
        if "date" not in daily.columns and "news_date" in daily.columns:
            daily = daily.rename(columns={"news_date": "date"})
    elif news_df is not None and not news_df.empty:
        news = normalize_news_timestamps(news_df, date_col="fecha", market_tz=market_tz, close_hour=close_hour, close_minute=close_minute)
        scored = score_news(news, method="both")
        daily = aggregate_daily_sentiment(scored, ticker=ticker, date_col="news_date")

    if daily is None or daily.empty:
        for col in DAILY_SENTIMENT_COLUMNS:
            if col in {"date", "ticker"}:
                continue
            if col not in out.columns:
                out[col] = 0.0
        return out.drop(columns=["_price_date"])

    daily["date"] = pd.to_datetime(daily["date"], errors="coerce").dt.normalize()
    # Filtrar ticker si viene mezclado.
    if "ticker" in daily.columns:
        daily = daily[daily["ticker"].astype(str).str.upper() == str(ticker).upper()].copy()
    daily = daily.drop_duplicates(subset=["date"], keep="last")

    merge_cols = [c for c in DAILY_SENTIMENT_COLUMNS if c in daily.columns and c not in {"ticker"}]
    merged = out.merge(daily[merge_cols], left_on="_price_date", right_on="date", how="left")
    merged = merged.drop(columns=["date", "_price_date"], errors="ignore")

    # Relleno neutro determinista (sin noticias = 0 / neutro).
    fill_zero = [
        "sentiment_compound", "sentiment_pos", "sentiment_neg", "sentiment_neu",
        "sentiment_std", "sentiment_news_count", "sentiment_pos_ratio",
        "sentiment_neg_ratio", "sentiment_neutral_ratio",
        "sentiment_lm_polarity", "sentiment_lm_uncertainty", "sentiment_lm_net_tone",
    ]
    for col in fill_zero:
        if col in merged.columns:
            merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(0.0)
        else:
            merged[col] = 0.0

    # Anti-leakage guard: news_count no puede ser negativa y no trae info futura
    # porque el join es por fecha efectiva ya recortada al cierre.
    merged["sentiment_news_count"] = merged["sentiment_news_count"].clip(lower=0.0)
    return merged


def _utc_now() -> datetime:
    """Reloj del pipeline (monkeypatcheable en tests para fechas deterministas)."""
    return datetime.now(timezone.utc)


def _dedupe_news(df: pd.DataFrame) -> pd.DataFrame:
    """Quita noticias duplicadas conservando la primera aparición.

    Clave: `url` si el CSV la trae; si no (RSS/GDELT solo traen
    fecha/titulo/cuerpo/fuente), título + fecha normalizada a UTC.
    """
    out = df.reset_index(drop=True)
    if "url" in out.columns:
        keys = out["url"].fillna("").astype(str)
    else:
        keys = out.get("titulo", pd.Series("", index=out.index)).fillna("").astype(str)
        if "fecha" in out.columns:
            fechas = pd.to_datetime(out["fecha"], errors="coerce", utc=True).astype(str)
            keys = keys + "|" + fechas
    return out.loc[~keys.duplicated()].reset_index(drop=True)


def _accumulate_news_csv(path: Path, new_rows: pd.DataFrame) -> int:
    """Acumula `new_rows` en `path` sin duplicar y devuelve el total de filas.

    Nunca pisa lo ya acumulado: una descarga vacía no borra el histórico.
    """
    frames = []
    if path.exists():
        old = pd.read_csv(path)
        if not old.empty:
            frames.append(old)
    if new_rows is not None and not new_rows.empty:
        frames.append(new_rows)
    if not frames:
        return 0
    merged = _dedupe_news(pd.concat(frames, ignore_index=True))
    merged.to_csv(path, index=False)
    return len(merged)


def run_sentiment_pipeline(
    ticker: str,
    source: str = "rss",
    start_date: str = "2024-01-01",
    end_date: str = "2024-06-01",
    news_csv: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    fetch: bool = True,
    score_method: str = "both",
    market_tz: str = "America/New_York",
    archive: bool = True,
) -> dict[str, Any]:
    """Ejecuta el pipeline de sentimiento y guarda artefactos.

    Con `fetch=True` la descarga no pisa el histórico (bug B3): las noticias
    nuevas se acumulan con dedupe en `news_<T>.csv` (dataset canónico
    acumulado) y, si `archive=True`, también en un archivo por día de
    ejecución `news_archive/news_<T>_<YYYYMMDD>.csv` (idempotente dentro del
    día: relanzar el cron varias veces no duplica filas).

    Devuelve un dict con rutas y conteos (útil para CLI/tests).
    """
    ticker = str(ticker).upper()
    out_dir = Path(out_dir) if out_dir else paths.RAW_DATA_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    raw_path = Path(news_csv) if news_csv else (out_dir / f"news_{ticker}.csv")
    scored_path = out_dir / f"news_{ticker}_scored.csv"
    daily_path = out_dir / f"news_{ticker}_daily_sentiment.csv"
    archive_path: Optional[Path] = None

    if fetch:
        fetched_path = out_dir / f".news_{ticker}_fetched.csv"
        try:
            if source == "gdelt":
                from inversion.sentiment.fetch import fetch_historical_gdelt

                fetch_historical_gdelt(ticker, start_date=start_date, end_date=end_date, out_path=fetched_path)
            elif source == "rss":
                from inversion.sentiment.fetch import fetch_news

                fetch_news(ticker, out_path=fetched_path)
            else:
                raise ValueError("source debe ser 'rss' o 'gdelt'")
            fetched = pd.read_csv(fetched_path) if fetched_path.exists() else pd.DataFrame(columns=NEWS_COLUMNS)
        finally:
            fetched_path.unlink(missing_ok=True)

        # B3: se archiva por día y se acumula al CSV canónico con dedupe,
        # en vez de sobrescribirlo con el snapshot del último run.
        if archive:
            archive_dir = raw_path.parent / "news_archive"
            archive_dir.mkdir(parents=True, exist_ok=True)
            archive_path = archive_dir / f"news_{ticker}_{_utc_now():%Y%m%d}.csv"
            _accumulate_news_csv(archive_path, fetched)
        _accumulate_news_csv(raw_path, fetched)
        if not raw_path.exists():
            pd.DataFrame(columns=NEWS_COLUMNS).to_csv(raw_path, index=False)
    else:
        if not raw_path.exists():
            raise FileNotFoundError(f"No existe el CSV de noticias: {raw_path}")

    news = pd.read_csv(raw_path)
    if news.empty:
        daily = _empty_daily_sentiment()
        daily.to_csv(daily_path, index=False)
        return {
            "ticker": ticker,
            "raw_path": str(raw_path),
            "scored_path": str(scored_path),
            "daily_path": str(daily_path),
            "archive_path": str(archive_path) if archive_path else None,
            "news_rows": 0,
            "daily_rows": 0,
        }

    news = normalize_news_timestamps(news, date_col="fecha", market_tz=market_tz)
    scored = score_news(news, method=score_method)
    scored.to_csv(scored_path, index=False)

    daily = aggregate_daily_sentiment(scored, ticker=ticker, date_col="news_date")
    daily.to_csv(daily_path, index=False)

    logger.info("Sentimiento %s: %d noticias -> %d días", ticker, len(scored), len(daily))
    return {
        "ticker": ticker,
        "raw_path": str(raw_path),
        "scored_path": str(scored_path),
        "daily_path": str(daily_path),
        "archive_path": str(archive_path) if archive_path else None,
        "news_rows": int(len(scored)),
        "daily_rows": int(len(daily)),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Pipeline de sentimiento de noticias (fetch + score + aggregate + merge)")
    p.add_argument("--ticker", required=True, help="Ticker (ej. NVDA)")
    p.add_argument("--source", choices=["rss", "gdelt"], default="rss", help="Fuente de noticias")
    p.add_argument("--start", default="2024-01-01", help="Inicio (GDELT, YYYY-MM-DD)")
    p.add_argument("--end", default="2024-06-01", help="Fin (GDELT, YYYY-MM-DD)")
    p.add_argument("--news-csv", default=None, help="CSV de noticias ya descargado (usar con --no-fetch)")
    p.add_argument("--out-dir", default=None, help="Directorio de salida (default: data/raw)")
    p.add_argument("--no-fetch", action="store_true", help="No descargar; usar --news-csv o data/raw/news_<TICKER>.csv")
    p.add_argument("--no-archive", action="store_true", help="No archivar los crudos por día en news_archive/ (solo el CSV canónico acumulado)")
    p.add_argument("--score", choices=["vader", "lm", "both"], default="both", help="Método de scoring")
    p.add_argument("--market-tz", default="America/New_York", help="Zona horaria del mercado para el cutoff de cierre")
    p.add_argument("--enrich", default=None, help="CSV de precios a enriquecer con sentimiento diario (output *_sentiment.csv)")
    return p


def main(argv: list[str] | None = None) -> dict[str, Any]:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _build_arg_parser().parse_args(argv)

    result = run_sentiment_pipeline(
        ticker=args.ticker,
        source=args.source,
        start_date=args.start,
        end_date=args.end,
        news_csv=Path(args.news_csv) if args.news_csv else None,
        out_dir=Path(args.out_dir) if args.out_dir else None,
        fetch=not args.no_fetch,
        score_method=args.score,
        market_tz=args.market_tz,
        archive=not args.no_archive,
    )

    if args.enrich:
        price_df = pd.read_csv(args.enrich)
        daily = pd.read_csv(result["daily_path"]) if Path(result["daily_path"]).exists() else None
        enriched = enrich_dataset_with_sentiment(price_df, ticker=args.ticker, sentiment_daily_df=daily, market_tz=args.market_tz)
        out_path = Path(args.enrich).with_name(Path(args.enrich).stem + "_sentiment.csv")
        enriched.to_csv(out_path, index=False)
        result["enriched_path"] = str(out_path)
        result["enriched_rows"] = int(len(enriched))
        print(f"Dataset enriquecido: {out_path} ({len(enriched)} filas)")

    print(f"Noticias: {result['news_rows']}  |  Días con sentimiento: {result['daily_rows']}")
    print(f"Scored: {result['scored_path']}")
    print(f"Daily:  {result['daily_path']}")
    return result


if __name__ == "__main__":
    main()
