from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from inversion.sentiment import pipeline as pipeline_mod
from inversion.sentiment.pipeline import (
    DAILY_SENTIMENT_COLUMNS,
    _build_arg_parser,
    aggregate_daily_sentiment,
    enrich_dataset_with_sentiment,
    normalize_news_timestamps,
    run_sentiment_pipeline,
    score_news,
    strip_html,
)
from inversion.sentiment.social import social_csv_to_daily_sentiment


def _news_df():
    # Dos noticias el mismo día: una antes del cierre NY (14:30 UTC = 10:30 ET)
    # y otra después del cierre NY (21:30 UTC = 17:30 ET).
    return pd.DataFrame(
        {
            "fecha": [
                "2025-01-10 14:30:00+00:00",  # vie pre-close 09:30 ET -> 2025-01-10
                "2025-01-10 21:30:00+00:00",  # vie post-close 16:30 ET -> 2025-01-13 (lun)
                "2025-01-11 15:00:00+00:00",  # sáb 10:00 ET -> 2025-01-13 (lun, rueda fin de semana)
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
    # post-close 21:30 UTC (16:30 ET, viernes) -> siguiente día HÁBIL: lunes 13.
    # (Antes: +1 día natural = sábado 11, huérfano en el join con precios — bug B1.)
    assert out.loc[1, "news_date"] == pd.Timestamp("2025-01-13")
    # sábado 15:00 UTC (10:00 ET): fin de semana rueda al lunes 13
    # (antes se quedaba en sábado 11 con la regla de +1 día natural).
    assert out.loc[2, "news_date"] == pd.Timestamp("2025-01-13")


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
    # 2025-01-10 (vie) solo tiene la pre-close; la post-close del vie y la del
    # sábado ruedan al lunes 13 (antes caían en sábado 11 con +1 día natural).
    day10 = daily[daily["date"] == pd.Timestamp("2025-01-10")].iloc[0]
    day13 = daily[daily["date"] == pd.Timestamp("2025-01-13")].iloc[0]
    assert day10["sentiment_news_count"] == 1
    assert day13["sentiment_news_count"] == 2  # post-close del vie 10 + sábado
    assert pd.Timestamp("2025-01-11") not in set(daily["date"])


def test_enrich_dataset_with_sentiment_no_leakage_and_neutral_fill():
    # Barras en días de trading reales (vie/lun/mar). Antes el fixture usaba
    # sáb/dom (11/12) porque la regla vieja +1 día natural asignaba ahí la
    # noticia post-close; ahora esa noticia rueda al lunes 13, así que el
    # fixture sigue las barras reales para preservar la intención del test.
    price = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2025-01-10", "2025-01-13", "2025-01-14"]),
            "close": [100.0, 101.0, 102.0],
        }
    )
    news = _news_df()
    enriched = enrich_dataset_with_sentiment(price, ticker="NVDA", news_df=news, date_col="timestamp")

    # La noticia post-close del 10 NO debe contaminar la barra del 10
    row10 = enriched[enriched["timestamp"] == pd.Timestamp("2025-01-10")].iloc[0]
    row13 = enriched[enriched["timestamp"] == pd.Timestamp("2025-01-13")].iloc[0]
    row14 = enriched[enriched["timestamp"] == pd.Timestamp("2025-01-14")].iloc[0]

    assert row10["sentiment_news_count"] == 1  # solo pre-close
    assert row13["sentiment_news_count"] == 2  # post-close del vie 10 + noticia del sábado
    # día sin noticias -> neutro/0
    assert row14["sentiment_news_count"] == 0
    assert row14["sentiment_compound"] == 0.0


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
    # post-close del viernes se mueve al siguiente día hábil (lunes 13;
    # antes +1 día natural = sábado 11)
    assert set(daily["date"]) == {pd.Timestamp("2025-01-10"), pd.Timestamp("2025-01-13")}


def _normalize_fechas(fechas):
    news = pd.DataFrame(
        {
            "fecha": list(fechas),
            "titulo": ["x"] * len(fechas),
            "cuerpo": [""] * len(fechas),
            "fuente": ["rss"] * len(fechas),
        }
    )
    return normalize_news_timestamps(news, date_col="fecha", market_tz="America/New_York")


def test_normalize_friday_post_close_goes_to_monday():
    # Enero = EST (UTC-5): viernes 17:00 ET = 22:00 UTC.
    out = _normalize_fechas(["2025-01-10 22:00:00+00:00"])
    assert out.loc[0, "news_date"] == pd.Timestamp("2025-01-13")  # lunes, no sábado


def test_normalize_weekend_news_rolls_to_monday():
    out = _normalize_fechas(
        [
            "2025-01-11 22:00:00+00:00",  # sábado 17:00 ET (post-close-equivalente)
            "2025-01-11 15:00:00+00:00",  # sábado 10:00 ET (diurna de fin de semana)
            "2025-01-12 15:00:00+00:00",  # domingo 10:00 ET
            "2025-01-12 04:00:00+00:00",  # sábado 23:00 ET
        ]
    )
    for i in range(4):
        assert out.loc[i, "news_date"] == pd.Timestamp("2025-01-13")


def test_normalize_weekday_post_close_and_pre_close():
    out = _normalize_fechas(
        [
            "2025-01-13 14:30:00+00:00",  # lunes 09:30 ET pre-close -> mismo día
            "2025-01-13 22:00:00+00:00",  # lunes 17:00 ET post-close -> martes
            "2025-01-10 21:00:00+00:00",  # viernes 16:00 ET, justo en el cierre (>=) -> lunes
        ]
    )
    assert out.loc[0, "news_date"] == pd.Timestamp("2025-01-13")
    assert out.loc[1, "news_date"] == pd.Timestamp("2025-01-14")
    assert out.loc[2, "news_date"] == pd.Timestamp("2025-01-13")


def test_normalize_no_weekend_news_date_over_weekend_span():
    # Una noticia cada hora desde el viernes 00:00 ET hasta el martes 00:00 ET.
    fechas = pd.date_range("2025-01-10 05:00:00+00:00", periods=96, freq="h")
    out = _normalize_fechas(list(fechas))
    assert (out["news_date"].dt.weekday < 5).all()  # nunca sáb (5) ni dom (6)
    assert set(out["news_date"]) <= {
        pd.Timestamp("2025-01-10"),  # vie pre-close
        pd.Timestamp("2025-01-13"),  # lun (vie post-close + fin de semana + lun pre-close)
        pd.Timestamp("2025-01-14"),  # mar (lun post-close)
    }


def test_normalize_post_close_before_holiday_skips_holiday():
    # Independencia de EE. UU. 2024: jueves 4 de julio (NYSE cerrado).
    # El post-close del miércoles 3 debe caer en el viernes 5, no en el festivo
    # (antes, con BDay, se quedaba en el jueves 4).
    out = _normalize_fechas(
        [
            "2024-07-03 22:00:00+00:00",  # mié 18:00 ET post-close -> vie 5
            "2024-07-04 15:00:00+00:00",  # jue 11:00 ET, festivo -> vie 5
            "2024-07-04 22:00:00+00:00",  # jue post-close en festivo -> vie 5
            "2024-07-05 14:00:00+00:00",  # vie 10:00 ET pre-close -> vie 5
        ]
    )
    assert list(out["news_date"]) == [pd.Timestamp("2024-07-05")] * 4


def test_normalize_good_friday_and_weekend_roll_to_monday():
    # Viernes Santo 2024 = 29-mar (NYSE cerrado): el post-close del jueves 28,
    # la noticia del propio viernes festivo y la del sábado caen en el lunes 1.
    out = _normalize_fechas(
        [
            "2024-03-28 22:00:00+00:00",  # jue 18:00 ET post-close
            "2024-03-29 15:00:00+00:00",  # vie 11:00 ET, festivo
            "2024-03-30 15:00:00+00:00",  # sáb 11:00 ET
        ]
    )
    assert list(out["news_date"]) == [pd.Timestamp("2024-04-01")] * 3


# --- Bug B2: el `cuerpo` RSS de Google News es HTML de anchors; VADER/LM no
# deben puntuar el markup, solo el texto visible (título + cuerpo limpio). ---

# Forma real del RSS de Google News (data/raw/news_AAPL.csv).
_GOOGLE_ANCHOR_BODY = (
    '<a href="https://news.google.com/rss/articles/CBMi123?oc=5" target="_blank">'
    "Apple Stock (AAPL) Falls Despite New Chapter</a>"
    '&nbsp;&nbsp;<font color="#6f6f6f">TipRanks</font>'
)


def test_strip_html_google_anchor_exact_text():
    assert strip_html(_GOOGLE_ANCHOR_BODY) == "Apple Stock (AAPL) Falls Despite New Chapter TipRanks"


def test_strip_html_entities_and_nested_tags():
    assert strip_html("Fish &amp; Chips &lt;great&gt; &#39;good&#39;") == "Fish & Chips <great> 'good'"
    assert strip_html("<p>Strong <b>profit</b></p><p>growth &amp; rally</p>") == "Strong profit growth & rally"
    # texto plano (sin markup) queda intacto salvo colapso de espacios
    assert strip_html("NVDA  surges\non strong earnings") == "NVDA surges on strong earnings"


def test_strip_html_empty_none_nan_safe():
    assert strip_html(None) == ""
    assert strip_html("") == ""
    assert strip_html("   ") == ""
    assert strip_html(float("nan")) == ""
    assert strip_html(np.nan) == ""


def _html_body_df(cuerpo):
    return pd.DataFrame(
        {
            "fecha": ["2025-01-10 14:30:00+00:00"],
            "titulo": ["NVDA surges on strong earnings"],
            "cuerpo": [cuerpo],
            "fuente": ["rss"],
        }
    )


def test_score_news_strips_html_before_scoring_both_paths():
    raw = _html_body_df(_GOOGLE_ANCHOR_BODY)
    scored_html = score_news(raw, method="both")
    # el texto que llega al scoring ya no contiene markup
    assert scored_html.loc[0, "cuerpo"] == "Apple Stock (AAPL) Falls Despite New Chapter TipRanks"
    assert "<" not in scored_html.loc[0, "cuerpo"]
    assert "href" not in scored_html.loc[0, "cuerpo"].lower()
    assert "google" not in scored_html.loc[0, "cuerpo"].lower()
    # el DataFrame de entrada no se muta (el CSV crudo en disco tampoco)
    assert raw.loc[0, "cuerpo"] == _GOOGLE_ANCHOR_BODY

    # VADER y LM puntúan el texto limpio: mismos scores que con el cuerpo ya limpio
    scored_clean = score_news(_html_body_df(strip_html(_GOOGLE_ANCHOR_BODY)), method="both")
    assert scored_html.loc[0, "compound"] == scored_clean.loc[0, "compound"]
    assert scored_html.loc[0, "lm_polarity"] == scored_clean.loc[0, "lm_polarity"]
    assert scored_html.loc[0, "lm_pos_count"] == scored_clean.loc[0, "lm_pos_count"]
    assert scored_html.loc[0, "lm_neg_count"] == scored_clean.loc[0, "lm_neg_count"]


def test_score_news_empty_and_none_body_safe():
    news = pd.DataFrame(
        {
            "fecha": ["2025-01-10 14:30:00+00:00"] * 3,
            "titulo": ["NVDA surges on strong earnings", "NVDA crash loss fears", "NVDA news"],
            "cuerpo": [None, "", np.nan],
            "fuente": ["rss"] * 3,
        }
    )
    scored = score_news(news, method="both")
    assert list(scored["cuerpo"].fillna("")) == ["", "", ""]
    assert scored["compound"].notna().all()
    assert scored["lm_polarity"].notna().all()


# --- Bug B3: la ruta RSS sobrescribía news_<T>.csv en cada run. Ahora el CSV
# canónico acumula con dedupe y cada día de ejecución tiene su archivo. ---


def _article(fecha, titulo):
    return {"fecha": fecha, "titulo": titulo, "cuerpo": "", "fuente": "rss"}


def _patch_fetch(monkeypatch, runs):
    """Sustituye fetch_news por una secuencia de snapshots (sin red)."""
    pending = [list(run) for run in runs]

    def fake_fetch_news(ticker, out_path=None):
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(pending.pop(0), columns=["fecha", "titulo", "cuerpo", "fuente"]).to_csv(out, index=False)
        return out

    monkeypatch.setattr("inversion.sentiment.fetch.fetch_news", fake_fetch_news)


def _patch_clock(monkeypatch, *days):
    pending = iter(datetime(y, m, d, 12, 0, tzinfo=timezone.utc) for y, m, d in days)
    monkeypatch.setattr(pipeline_mod, "_utc_now", lambda: next(pending))


def test_fetch_runs_accumulate_union_and_archive_per_day(tmp_path, monkeypatch):
    run1 = [
        _article("2025-01-10 14:30:00+00:00", "NVDA surges"),
        _article("2025-01-10 15:30:00+00:00", "NVDA dips"),
    ]
    run2 = [
        _article("2025-01-10 15:30:00+00:00", "NVDA dips"),  # solapa con run1
        _article("2025-01-10 16:30:00+00:00", "NVDA lawsuit"),
    ]
    _patch_fetch(monkeypatch, [run1, run2])
    _patch_clock(monkeypatch, (2025, 1, 10), (2025, 1, 11))

    run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path)
    result = run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path)

    raw = pd.read_csv(tmp_path / "news_NVDA.csv")
    assert len(raw) == 3  # unión de ambos runs, no el último snapshot
    assert set(raw["titulo"]) == {"NVDA surges", "NVDA dips", "NVDA lawsuit"}
    # El diario también acumula: las 3 noticias caen en el mismo día de trading.
    assert result["news_rows"] == 3
    daily = pd.read_csv(Path(result["daily_path"]))
    assert daily["sentiment_news_count"].sum() == 3

    archive = sorted((tmp_path / "news_archive").glob("news_NVDA_*.csv"))
    assert [p.name for p in archive] == ["news_NVDA_20250110.csv", "news_NVDA_20250111.csv"]
    assert len(pd.read_csv(archive[0])) == 2  # run 1
    assert len(pd.read_csv(archive[1])) == 2  # run 2 (el solape se deduplica)


def test_rerun_same_articles_is_idempotent(tmp_path, monkeypatch):
    articles = [
        _article("2025-01-10 14:30:00+00:00", "NVDA surges"),
        _article("2025-01-10 15:30:00+00:00", "NVDA dips"),
    ]
    _patch_fetch(monkeypatch, [articles, articles])
    _patch_clock(monkeypatch, (2025, 1, 10), (2025, 1, 10))

    run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path)
    first = pd.read_csv(tmp_path / "news_NVDA.csv")
    run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path)
    second = pd.read_csv(tmp_path / "news_NVDA.csv")

    assert len(first) == len(second) == 2
    archive = tmp_path / "news_archive" / "news_NVDA_20250110.csv"
    assert len(pd.read_csv(archive)) == 2  # mismo día: se reescribe sin duplicar


def test_empty_fetch_does_not_wipe_history(tmp_path, monkeypatch):
    _patch_fetch(
        monkeypatch,
        [[_article("2025-01-10 14:30:00+00:00", "NVDA surges")], []],
    )
    _patch_clock(monkeypatch, (2025, 1, 10), (2025, 1, 11))

    run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path)
    run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path)

    raw = pd.read_csv(tmp_path / "news_NVDA.csv")
    assert len(raw) == 1
    assert raw.loc[0, "titulo"] == "NVDA surges"


def test_no_archive_writes_only_canonical_but_still_accumulates(tmp_path, monkeypatch):
    _patch_fetch(
        monkeypatch,
        [
            [_article("2025-01-10 14:30:00+00:00", "NVDA surges")],
            [_article("2025-01-10 15:30:00+00:00", "NVDA dips")],
        ],
    )
    result = run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path, archive=False)
    run_sentiment_pipeline("NVDA", source="rss", out_dir=tmp_path, archive=False)

    assert result["archive_path"] is None
    assert not (tmp_path / "news_archive").exists()
    assert len(pd.read_csv(tmp_path / "news_NVDA.csv")) == 2


def test_cli_no_archive_flag():
    parser = _build_arg_parser()
    assert parser.parse_args(["--ticker", "NVDA"]).no_archive is False
    assert parser.parse_args(["--ticker", "NVDA", "--no-archive"]).no_archive is True
