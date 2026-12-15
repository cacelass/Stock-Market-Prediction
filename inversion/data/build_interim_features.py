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

Si la entrada no trae ``target``, se construye igual que
``make_dataset.build_ml_ready`` (sube > ``TARGET_THRESHOLD`` en
``TARGET_HORIZON_DAYS`` días; se descartan las últimas filas sin futuro).
Si ya lo trae (caso ``data/processed/``), se conserva intacto.

Uso::

    uv run python -m inversion.data.build_interim_features
    uv run python -m inversion.data.build_interim_features --tickers AAPL NVDA
    uv run python -m inversion.data.build_interim_features --macro-dir data/macro
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from inversion.data.make_dataset import TARGET_HORIZON_DAYS, TARGET_THRESHOLD
from inversion.features.build_features import add_derived_features
from inversion.features.macro_features import MACRO_COLUMNS, add_macro_features
from inversion.models.constants import FEATURE_COLS
from inversion.utils import paths

REQUIRED_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]

# Columnas de FEATURE_COLS que produce add_derived_features (sin macro).
COMMON_FEATURE_COLS: list[str] = [c for c in FEATURE_COLS if c not in MACRO_COLUMNS]

MACRO_ABSENT_NOTE = "ausentes a propósito: sin fuente macro local no se descarga de la red ni se rellenan ceros; available_feature_cols() las omite de forma segura"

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


def build_interim_features(
    df: pd.DataFrame,
    *,
    macro: dict[str, pd.DataFrame | None] | None = None,
) -> pd.DataFrame:
    """Construye el interim de un ticker desde su ``*_ml_ready`` procesado.

    Aplica ``add_derived_features`` (features comunes del contrato), cablea
    macro solo si hay fuentes reales en ``macro``, conserva el ``target``
    entrante o lo construye como ``make_dataset.build_ml_ready``, y devuelve
    el resultado ordenado por fecha con índice limpio. No toca la red.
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

    return out.sort_values("timestamp").reset_index(drop=True)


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
) -> tuple[Path, int, str]:
    """Genera un ``features_*_ml_ready.csv``; devuelve (ruta, filas, macro)."""
    df = pd.read_csv(input_path, parse_dates=["timestamp"])
    interim = build_interim_features(df, macro=macro)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    interim.to_csv(output_path, index=False)
    return output_path, len(interim), macro_status(interim)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construye data/interim/features_* desde data/processed/ (sin red).")
    parser.add_argument("--input-dir", type=Path, default=paths.PROCESSED_DATA_DIR, help="Directorio de *_ml_ready.csv procesados.")
    parser.add_argument("--output-dir", type=Path, default=paths.INTERIM_DATA_DIR, help="Directorio de features_* de salida.")
    parser.add_argument("--tickers", nargs="*", default=None, help="Tickers a construir (por defecto: todos los encontrados).")
    parser.add_argument(
        "--macro-dir", type=Path, default=None, help="Fuentes macro locales opcionales (vix/sector/treasury/usd.csv). Sin esto, macro queda ausente declarado."
    )
    args = parser.parse_args(argv)

    try:
        macro = load_macro_dir(args.macro_dir) if args.macro_dir is not None else None
        inputs = discover_inputs(args.input_dir, args.tickers)
        if not inputs:
            print(f"❌ Sin *_ml_ready.csv en {args.input_dir} (tickers={args.tickers or 'todos'}). Ejecuta antes 'make data'.")
            return 1
        for input_path in inputs:
            output_path = args.output_dir / f"features_{input_path.name}"
            written, rows, status = build_interim_file(input_path, output_path, macro=macro)
            print(f"   ✔ {input_path.name} → {written} ({rows} filas · {status})")
    except (FileNotFoundError, ValueError) as exc:
        print(f"❌ Error construyendo features interim: {exc}")
        return 1

    if macro is None:
        print(f"   ℹ Macro: {MACRO_ABSENT_NOTE}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
