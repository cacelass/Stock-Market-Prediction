"""Builder reproducible de las features interim de mercado (FEAT-PIPE-001).

Entrypoint canónico de ``make features``: lee los ``*_ml_ready.csv`` de
``data/processed/`` (esquema fijo de 20 columnas de
:mod:`inversion.data.make_dataset`, con ``target`` ya construido) y escribe
``data/interim/features_<TICKER>_ml_ready.csv`` aplicando la función de
acciones existente ``add_derived_features``. No usa la ruta de fútbol de
``inversion/features/build_features.py`` como script (ese módulo no tiene
``__main__``); solo reutiliza su función de mercado.

Macro (vix/sector/treasury/usd) — decisión explícita: es **opcional y solo
offline**. Solo se añaden columnas macro si el llamante pasa fuentes reales
(``macro=`` en la API o ``--macro-dir`` en la CLI, con CSVs locales
``vix.csv``/``sector.csv``/``treasury.csv``/``usd.csv``); nunca se descarga
de la red (determinista) ni se rellenan ceros haciéndolos pasar por datos:
los grupos sin fuente se descartan. Sin fuentes, las 10 columnas macro
quedan ausentes a propósito — ``inversion.models.constants``
``available_feature_cols()`` las filtra por presencia — y el resumen de la
CLI lo declara por ticker.

Sentiment — **opcional y OFF por defecto** (sin cambio de comportamiento si
no se pide): solo si el llamante pasa ``sentiment_dir=`` (API) /
``--sentiment-dir`` (CLI; ``--enrich-sentiment`` = ``data/raw``) y existe
``news_<TICKER>_daily_sentiment.csv`` (salida diaria del live pipeline),
se mergea **tras** las features vía
``inversion.sentiment.pipeline.enrich_dataset_with_sentiment`` (left join
por fecha de trading, relleno neutro 0 sin noticias) y se añaden los alias
legacy ``sentiment_score`` (= ``sentiment_compound``) / ``sentiment_ma5`` /
``sentiment_vol`` (ventanas sobre el pasado estricto, como
``build_features.add_sentiment_features``) para el contrato
``constants.SENTIMENT_COLS``. Si el directorio se da pero el fichero del
ticker no existe, se declara *absent/skipped* por ticker en la CLI y la
salida queda idéntica a la de sin enriquecer. La cobertura histórica live
es ~0 (ver ``docs/research/live_sentiment_smoke.md``): en histórico el
merge rellenará casi todo a neutro, y así se declara; no se fingen datos.

Si la entrada no trae ``target``, se construye igual que
``make_dataset.build_ml_ready`` (sube > ``TARGET_THRESHOLD`` en
``TARGET_HORIZON_DAYS`` días; se descartan las últimas filas sin futuro).
Si ya lo trae (caso ``data/processed/``), se conserva intacto.

Uso::

    uv run python -m inversion.data.build_interim_features
    uv run python -m inversion.data.build_interim_features --tickers AAPL NVDA
    uv run python -m inversion.data.build_interim_features --macro-dir data/macro
    uv run python -m inversion.data.build_interim_features --sentiment-dir data/raw
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from inversion.data.make_dataset import TARGET_HORIZON_DAYS, TARGET_THRESHOLD
from inversion.features.build_features import add_derived_features
from inversion.features.macro_features import MACRO_COLUMNS, add_macro_features
from inversion.models.constants import FEATURE_COLS
from inversion.sentiment.pipeline import DAILY_SENTIMENT_COLUMNS, enrich_dataset_with_sentiment
from inversion.utils import paths

REQUIRED_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]

# Columnas de FEATURE_COLS que produce add_derived_features (sin macro).
COMMON_FEATURE_COLS: list[str] = [c for c in FEATURE_COLS if c not in MACRO_COLUMNS]

MACRO_ABSENT_NOTE = "ausentes a propósito: sin fuente macro local no se descarga de la red ni se rellenan ceros; available_feature_cols() las omite de forma segura"

# Columnas sentiment_* que añade enrich_dataset_with_sentiment (pipeline live):
# DAILY_SENTIMENT_COLUMNS sin la clave de join (date) ni el ticker.
SENTIMENT_FEATURE_COLS: list[str] = [c for c in DAILY_SENTIMENT_COLUMNS if c not in {"date", "ticker"}]

SENTIMENT_ABSENT_NOTE = "ausentes a propósito: sin --sentiment-dir no se lee ningún fichero diario ni se rellenan ceros; available_feature_cols() las omite"

_MACRO_GROUPS: dict[str, list[str]] = {
    "vix": ["vix_level", "vix_ma20", "vix_change"],
    "sector": ["sector_xlk", "sector_xlf", "sector_xle"],
    "treasury": ["treasury_yield", "treasury_change"],
    "usd": ["usd_index", "usd_change"],
}
_SECTOR_TICKERS = ["XLK", "XLF", "XLE"]
_MACRO_FILES: dict[str, str] = {
    "vix": "vix.csv",
    "sector": "sector.csv",
    "treasury": "treasury.csv",
    "usd": "usd.csv",
}


def macro_status(df: pd.DataFrame) -> str:
    """Declara el estado macro de un interim: present/partial/absent."""
    present = [c for c in MACRO_COLUMNS if c in df.columns]
    if len(present) == len(MACRO_COLUMNS):
        return f"macro: present ({len(present)}/{len(MACRO_COLUMNS)})"
    if present:
        absent = [c for c in MACRO_COLUMNS if c not in df.columns]
        return f"macro: partial ({len(present)}/{len(MACRO_COLUMNS)} present={present} absent={absent})"
    return f"macro: absent (0/{len(MACRO_COLUMNS)}) — {MACRO_ABSENT_NOTE}"


def sentiment_status(df: pd.DataFrame) -> str:
    """Declara el estado sentiment de un interim: present/partial/absent."""
    present = [c for c in SENTIMENT_FEATURE_COLS if c in df.columns]
    if len(present) == len(SENTIMENT_FEATURE_COLS):
        return f"sentiment: present ({len(present)}/{len(SENTIMENT_FEATURE_COLS)})"
    if present:
        absent = [c for c in SENTIMENT_FEATURE_COLS if c not in df.columns]
        return f"sentiment: partial ({len(present)}/{len(SENTIMENT_FEATURE_COLS)} present={present} absent={absent})"
    return f"sentiment: absent (0/{len(SENTIMENT_FEATURE_COLS)}) — {SENTIMENT_ABSENT_NOTE}"


def _apply_macro(df: pd.DataFrame, macro: dict[str, pd.DataFrame | None] | None) -> pd.DataFrame:
    """Añade macro solo para los grupos con fuente real no vacía.

    ``add_macro_features`` rellena a 0.0 los grupos sin datos; aquí se
    descartan esas columnas para no publicar ceros como si fueran datos.
    """
    if not macro:
        return df
    sources = {name: frame for name, frame in macro.items() if frame is not None and not frame.empty}
    if not sources:
        return df
    sector = sources.get("sector")
    if sector is not None:
        missing_sector = [c for c in _SECTOR_TICKERS if c not in sector.columns]
        if missing_sector:
            raise ValueError(f"Fuente macro 'sector' sin columnas {missing_sector}; se esperaban {_SECTOR_TICKERS}")
    out = add_macro_features(
        df,
        vix_data=sources.get("vix"),
        sector_data=sector,
        treasury_data=sources.get("treasury"),
        usd_data=sources.get("usd"),
        use_yf_fetch=False,  # determinista: jamás red desde el builder
    )
    keep = {col for name in sources for col in _MACRO_GROUPS.get(name, [])}
    drop = [c for c in MACRO_COLUMNS if c in out.columns and c not in keep]
    return out.drop(columns=drop) if drop else out


def _resolve_ticker(df: pd.DataFrame, ticker: str | None, daily: pd.DataFrame | None = None) -> str:
    """Ticker efectivo: el explícito o el único en ``daily``/``df``; ``""`` si no hay."""
    if ticker:
        return str(ticker).strip().upper()
    for frame in (daily, df):
        if frame is not None and "ticker" in frame.columns and not frame.empty:
            values = sorted({str(v).strip().upper() for v in pd.unique(frame["ticker"].dropna())})
            if len(values) == 1:
                return values[0]
    return ""


def _apply_sentiment(df: pd.DataFrame, daily: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Mergea el sentimiento diario (pipeline live) y añade el alias legacy.

    El merge es el de ``enrich_dataset_with_sentiment`` (left join por fecha
    de trading, neutro 0 sin noticias). Después se derivan
    ``sentiment_score`` (= ``sentiment_compound``, mismo alias que
    ``build_features.add_sentiment_features``), ``sentiment_ma5`` y
    ``sentiment_vol`` sobre el pasado estricto (``shift(1)``) para el
    contrato ``constants.SENTIMENT_COLS``.
    """
    out = enrich_dataset_with_sentiment(df, ticker=ticker, sentiment_daily_df=daily)
    out = out.sort_values("timestamp").reset_index(drop=True)
    out["sentiment_score"] = out["sentiment_compound"]
    past = out["sentiment_score"].shift(1)
    out["sentiment_ma5"] = past.rolling(5, min_periods=1).mean().fillna(0.0)
    out["sentiment_vol"] = past.rolling(7, min_periods=1).std().fillna(0.0)
    return out


def build_interim_features(
    df: pd.DataFrame,
    *,
    macro: dict[str, pd.DataFrame | None] | None = None,
    sentiment_dir: Path | str | None = None,
    ticker: str | None = None,
    sentiment_daily: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Construye el interim de un ticker desde su ``*_ml_ready`` procesado.

    Aplica ``add_derived_features`` (features comunes del contrato), cablea
    macro solo si hay fuentes reales en ``macro``, conserva el ``target``
    entrante o lo construye como ``make_dataset.build_ml_ready``, y devuelve
    el resultado ordenado por fecha con índice limpio. No toca la red.

    Sentiment (opcional, OFF por defecto): solo si se pasa
    ``sentiment_daily`` (frame diario del pipeline live) o ``sentiment_dir``
    (directorio con ``news_<ticker>_daily_sentiment.csv``; requiere
    ``ticker=`` o una columna ``ticker`` única en ``df``) se mergea el
    sentimiento tras las features vía ``enrich_dataset_with_sentiment``.
    Si ``sentiment_dir`` no trae el fichero del ticker, no se toca nada:
    la salida es idéntica a la de sin enriquecer.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas de entrada {missing}; se esperaban al menos {REQUIRED_COLUMNS}")

    out: pd.DataFrame = add_derived_features(df.copy())  # type: ignore[no-untyped-call]
    out = _apply_macro(out, macro)

    if "target" not in out.columns:
        # Mismo target que make_dataset.build_ml_ready: futuro a N días.
        future_return = out["close"].shift(-TARGET_HORIZON_DAYS) / out["close"] - 1
        has_future = future_return.notna()
        out = out.loc[has_future].copy()
        out["target"] = (future_return[has_future] > TARGET_THRESHOLD).astype(int)

    daily = sentiment_daily
    if daily is None and sentiment_dir is not None:
        if not _resolve_ticker(out, ticker):
            raise ValueError("sentiment_dir requiere ticker= (o una columna ticker única en df) para localizar news_<TICKER>_daily_sentiment.csv")
        daily = load_sentiment_daily(Path(sentiment_dir), _resolve_ticker(out, ticker))
    if daily is not None:
        resolved = _resolve_ticker(out, ticker, daily)
        if "ticker" in daily.columns and not daily.empty and not resolved:
            raise ValueError("sentiment_daily con varios tickers y sin ticker=: pasa ticker= para elegir uno")
        out = _apply_sentiment(out, daily, resolved)

    return out.sort_values("timestamp").reset_index(drop=True)


def load_sentiment_daily(sentiment_dir: Path, ticker: str) -> pd.DataFrame | None:
    """Carga ``news_<T>_daily_sentiment.csv`` de ``sentiment_dir`` (sin red).

    Devuelve ``None`` si el fichero del ticker no existe (skip declarado
    por el llamante); lanza si el directorio no existe o el CSV no trae
    la columna de fecha que espera el pipeline live.
    """
    if not sentiment_dir.is_dir():
        raise FileNotFoundError(f"No existe el directorio sentiment: {sentiment_dir}")
    path = sentiment_dir / f"news_{str(ticker).strip().upper()}_daily_sentiment.csv"
    if not path.exists():
        return None
    daily = pd.read_csv(path)
    if "date" not in daily.columns and "news_date" not in daily.columns:
        raise ValueError(f"{path} sin columna de fecha ('date'/'news_date'); se esperaban {DAILY_SENTIMENT_COLUMNS}")
    return daily


def load_macro_dir(macro_dir: Path) -> dict[str, pd.DataFrame | None]:
    """Carga las fuentes macro locales opcionales de ``macro_dir`` (sin red)."""
    if not macro_dir.is_dir():
        raise FileNotFoundError(f"No existe el directorio macro: {macro_dir}")
    loaded: dict[str, pd.DataFrame | None] = {}
    for name, filename in _MACRO_FILES.items():
        path = macro_dir / filename
        loaded[name] = pd.read_csv(path, parse_dates=["timestamp"]) if path.exists() else None
    return loaded


def discover_inputs(input_dir: Path, tickers: list[str] | None) -> list[Path]:
    """Ficheros ``*_ml_ready.csv`` de ``input_dir`` (opcionalmente filtrados)."""
    paths_found = sorted(input_dir.glob("*_ml_ready.csv")) if input_dir.is_dir() else []
    if tickers:
        wanted = {t.strip().upper() for t in tickers}
        paths_found = [p for p in paths_found if p.name.removesuffix("_ml_ready.csv").upper() in wanted]
    return paths_found


def build_interim_file(
    input_path: Path,
    output_path: Path,
    *,
    macro: dict[str, pd.DataFrame | None] | None = None,
    sentiment_dir: Path | str | None = None,
) -> tuple[Path, int, str]:
    """Genera un ``features_*_ml_ready.csv``; devuelve (ruta, filas, macro · sentiment)."""
    df = pd.read_csv(input_path, parse_dates=["timestamp"])
    ticker = input_path.name.removesuffix("_ml_ready.csv").removeprefix("features_").upper()
    interim = build_interim_features(df, macro=macro, sentiment_dir=sentiment_dir, ticker=ticker)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    interim.to_csv(output_path, index=False)
    if sentiment_dir is None:
        sentiment_decl = "sentiment: off (default; sin --sentiment-dir)"
    elif (Path(sentiment_dir) / f"news_{ticker}_daily_sentiment.csv").exists():
        sentiment_decl = f"sentiment: present (merged news_{ticker}_daily_sentiment.csv)"
    else:
        sentiment_decl = f"sentiment: absent/skipped (sin news_{ticker}_daily_sentiment.csv en {sentiment_dir})"
    return output_path, len(interim), f"{macro_status(interim)} · {sentiment_decl}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construye data/interim/features_* desde data/processed/ (sin red).")
    parser.add_argument("--input-dir", type=Path, default=paths.PROCESSED_DATA_DIR, help="Directorio de *_ml_ready.csv procesados.")
    parser.add_argument("--output-dir", type=Path, default=paths.INTERIM_DATA_DIR, help="Directorio de features_* de salida.")
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers a construir (por defecto: todos los encontrados).")
    parser.add_argument(
        "--macro-dir", type=Path, default=None, help="Fuentes macro locales opcionales (vix/sector/treasury/usd.csv). Sin esto, macro queda ausente declarado."
    )
    parser.add_argument(
        "--sentiment-dir",
        type=Path,
        default=None,
        help="Directorio con news_<TICKER>_daily_sentiment.csv (pipeline live). Sin esto, sentiment queda OFF y la salida no cambia.",
    )
    parser.add_argument(
        "--enrich-sentiment",
        action="store_true",
        help="Igual que --sentiment-dir data/raw (donde escribe el pipeline live).",
    )
    args = parser.parse_args(argv)

    sentiment_dir = args.sentiment_dir
    if sentiment_dir is None and args.enrich_sentiment:
        sentiment_dir = paths.RAW_DATA_DIR

    try:
        macro = load_macro_dir(args.macro_dir) if args.macro_dir is not None else None
        inputs = discover_inputs(args.input_dir, args.tickers)
        if not inputs:
            print(f"❌ Sin *_ml_ready.csv en {args.input_dir} (tickers={args.tickers or 'todos'}). Ejecuta antes 'make data'.")
            return 1
        for input_path in inputs:
            output_path = args.output_dir / f"features_{input_path.name}"
            written, rows, status = build_interim_file(input_path, output_path, macro=macro, sentiment_dir=sentiment_dir)
            print(f"   ✔ {input_path.name} → {written} ({rows} filas · {status})")
    except (FileNotFoundError, ValueError) as exc:
        print(f"❌ Error construyendo features interim: {exc}")
        return 1

    if macro is None:
        print(f"   ℹ Macro: {MACRO_ABSENT_NOTE}.")
    if sentiment_dir is None:
        print("   ℹ Sentiment: OFF por defecto (sin --sentiment-dir ni --enrich-sentiment); la salida es idéntica a la actual.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
