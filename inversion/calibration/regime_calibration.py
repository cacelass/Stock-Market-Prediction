"""CAL-009: calibración condicional por régimen con bootstrap clusterizado.

Ajusta pendientes logísticas de recalibración ``y ~ b + a·logit(p)`` por
segmento (régimen de mercado, liquidez, fold temporal) sobre probabilidades
OOS walk-forward de los 7 tickers, con bootstrap clusterizado por fecha y
ticker para separar señal de ruido, y compara Brier/ECE frente a Platt global
sin fuga (cada calibrador se ajusta solo con folds anteriores al que evalúa).

Interpretación de la pendiente: ``a < 1`` ⇒ probabilidades sobreconfiadas
(extremas de más); ``a > 1`` ⇒ infraconfiadas; ``a = 1`` ⇒ calibración
correcta en escala logit (solo puede quedar un sesgo ``b``).

Horizonte: el target del proyecto es único ("sube >2% en 5 días"), así que no
hay eje de horizonte que segmentar. Se documenta en el informe y se usa el
fold temporal como tercer eje.

Nota: este checkout no puede importar ``inversion.models`` (import roto
preexistente), así que la selección de features y los hiperparámetros se
resuelven localmente desde el dataset y el JSON de Optuna. Ver el informe.

Salidas (``reports/``): ``calibration_by_regime.csv``, ``oos_predictions.csv``
y ``calibracion_condicional.md``.
"""

from __future__ import annotations

import json
import logging
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from inversion.calibration.calibrators import brier_score, expected_calibration_error
from inversion.market_regime import MarketRegime, build_regime_features, get_regime_label
from inversion.utils import paths

logger = logging.getLogger(__name__)

TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "NVDA"]
N_FOLDS = 5
OOS_START_FRAC = 0.60
N_BOOT = 500
SEED = 42
MIN_SEGMENT_N = 100
MIN_FIT_N = 100
ECE_BINS = 20
CI_PERCENTILES = (2.5, 97.5)
MAX_ABS_SLOPE = 20.0  # una réplica bootstrap con |a| mayor se trata como no fiable


# ── Recalibración logística y ~ b + a·logit(p) ────────────────────────────────


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    z = np.log(p / (1 - p))
    return np.asarray(z, dtype=float)


def fit_recalibration(p: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Ajusta ``y ~ b + a·logit(p)`` por máxima verosimilitud (sin regularización).

    Devuelve ``(a, b)``. Con una sola clase en ``y`` devuelve ``(nan, nan)``.
    """
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=int)
    if y.size == 0 or y.min() == y.max():
        return float("nan"), float("nan")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        lr = LogisticRegression(C=1e10, solver="lbfgs", max_iter=1000)
        lr.fit(_logit(p).reshape(-1, 1), y)
    return float(lr.coef_[0, 0]), float(lr.intercept_[0])


def apply_recalibration(p: np.ndarray, slope: float, intercept: float) -> np.ndarray:
    """Aplica ``sigmoide(a·logit(p) + b)`` (identidad si ``a=1, b=0``)."""
    z = slope * _logit(p) + intercept
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


# ── Bootstrap clusterizado ───────────────────────────────────────────────────


def _cluster_groups(cluster_ids: np.ndarray) -> list[np.ndarray]:
    ids = np.asarray(cluster_ids)
    if ids.size == 0:
        return []
    _, inverse = np.unique(ids, return_inverse=True)
    return [np.flatnonzero(inverse == k) for k in range(int(inverse.max()) + 1)]


def _resample_indices(groups: list[np.ndarray], rng: np.random.Generator) -> np.ndarray:
    picks = rng.integers(0, len(groups), size=len(groups))
    return np.concatenate([groups[k] for k in picks])


def bootstrap_slope_distribution(
    p: np.ndarray,
    y: np.ndarray,
    cluster_ids: np.ndarray,
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> np.ndarray:
    """Distribución bootstrap de ``a`` remuestreando clusters completos.

    Remuestrear el cluster entero (fecha o ticker) preserva la dependencia
    intra-cluster que un bootstrap fila-a-fila destruiría. Réplicas sin ambas
    clases o con pendiente no fiable quedan como ``nan``.
    """
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=int)
    groups = _cluster_groups(cluster_ids)
    out = np.full(n_boot, np.nan, dtype=float)
    if not groups:
        return out
    rng = np.random.default_rng(seed)
    for i in range(n_boot):
        idx = _resample_indices(groups, rng)
        yy = y[idx]
        if yy.min() == yy.max():
            continue
        a, _ = fit_recalibration(p[idx], yy)
        if np.isfinite(a) and abs(a) <= MAX_ABS_SLOPE:
            out[i] = a
    return out


@dataclass(frozen=True)
class SlopeSummary:
    """Pendiente de recalibración de un segmento con su incertidumbre."""

    slope: float
    intercept: float
    n: int
    se_date: float
    se_ticker: float
    ci_lo: float
    ci_hi: float
    significant: bool
    n_boot_valid: int


def _nan_safe_percentiles(values: np.ndarray, q: tuple[float, float]) -> tuple[float, float]:
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return float("nan"), float("nan")
    lo, hi = np.percentile(finite, q)
    return float(lo), float(hi)


def _nan_safe_std(values: np.ndarray) -> float:
    finite = values[np.isfinite(values)]
    if finite.size < 2:
        return float("nan")
    return float(np.std(finite, ddof=1))


def summarize_slope(
    p: np.ndarray,
    y: np.ndarray,
    dates: np.ndarray,
    tickers: np.ndarray,
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> SlopeSummary:
    """Ajusta la pendiente del segmento y resume el bootstrap por fecha y ticker.

    El IC es el conservador: la unión de ambos esquemas de clustering (mínimo
    límite inferior, máximo superior). Una pendiente es significativa solo si
    ese IC excluye 1.
    """
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=int)
    slope, intercept = fit_recalibration(p, y)
    boot_date = bootstrap_slope_distribution(p, y, np.asarray(dates), n_boot=n_boot, seed=seed)
    boot_ticker = bootstrap_slope_distribution(p, y, np.asarray(tickers), n_boot=n_boot, seed=seed + 1)
    lo_d, hi_d = _nan_safe_percentiles(boot_date, CI_PERCENTILES)
    lo_t, hi_t = _nan_safe_percentiles(boot_ticker, CI_PERCENTILES)
    if np.isfinite(lo_d) and np.isfinite(lo_t):
        ci_lo, ci_hi = min(lo_d, lo_t), max(hi_d, hi_t)
    else:
        ci_lo, ci_hi = (lo_d, hi_d) if np.isfinite(lo_d) else (lo_t, hi_t)
    significant = bool(np.isfinite(ci_lo) and np.isfinite(ci_hi) and (ci_lo > 1.0 or ci_hi < 1.0))
    n_valid = min(int(np.sum(np.isfinite(boot_date))), int(np.sum(np.isfinite(boot_ticker))))
    return SlopeSummary(
        slope=slope,
        intercept=intercept,
        n=len(p),
        se_date=_nan_safe_std(boot_date),
        se_ticker=_nan_safe_std(boot_ticker),
        ci_lo=ci_lo,
        ci_hi=ci_hi,
        significant=significant,
        n_boot_valid=n_valid,
    )


def _cluster_bootstrap_mean_ci(delta: np.ndarray, cluster_ids: np.ndarray, n_boot: int, seed: int) -> tuple[float, float]:
    """IC bootstrap del error medio de un delta por fila, remuestreando clusters."""
    delta = np.asarray(delta, dtype=float)
    groups = _cluster_groups(cluster_ids)
    if not groups:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    stats = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        idx = _resample_indices(groups, rng)
        stats[i] = float(delta[idx].mean())
    lo, hi = np.percentile(stats, CI_PERCENTILES)
    return float(lo), float(hi)


# ── Datos: OOS walk-forward + segmentos ──────────────────────────────────────

# Columnas del ml_ready que no son features: precio/volumen crudos y target.
NON_FEATURE_COLS = {"timestamp", "target", "open", "high", "low", "close", "volume"}


def _load_best_params(ticker: str) -> dict[str, Any]:
    """Lee los mejores hiperparámetros de Optuna, si existen.

    Réplica de ``inversion.tuning.tune_model.load_best_params``: ese módulo no
    se puede importar en este checkout porque ``inversion.models`` tiene un
    import roto preexistente (``train_ensemble`` → ``fit_and_save_scaler``).
    """
    best = paths.ARTIFACTS_DIR / f"best_params_{ticker}.json"
    if not best.exists():
        return {}
    data = json.loads(best.read_text(encoding="utf-8"))
    params = data.get("params")
    return dict(params) if isinstance(params, dict) else {}


def load_ticker(ticker: str) -> tuple[pd.DataFrame, list[str]]:
    """Carga el dataset ml_ready de un ticker con sus columnas de features.

    El filtro replica ``available_feature_cols`` (columnas numéricas salvo
    precio/volumen y target) sin importar ``inversion.models``, que no importa
    en este checkout. Ver limitaciones del informe.
    """
    df = pd.read_csv(paths.INTERIM_DATA_DIR / f"features_{ticker}_ml_ready.csv")
    feature_cols = [c for c in df.columns if c not in NON_FEATURE_COLS and pd.api.types.is_numeric_dtype(df[c])]
    df = df.dropna(subset=[*feature_cols, "target"]).sort_values("timestamp").reset_index(drop=True)
    return df, feature_cols


def walk_forward_oos(ticker: str, df: pd.DataFrame, feature_cols: list[str], n_folds: int = N_FOLDS) -> pd.DataFrame:
    """Probabilidades OOS expanding-window (réplica de notebooks/model_improvement.py).

    Cada fold entrena con todo el pasado y evalúa el bloque siguiente: sin
    shuffle y sin fuga. Devuelve una fila por observación OOS con ``p``, ``y``,
    ``fold`` y ``row_index`` (índice en ``df``) para unir régimen y liquidez.
    """
    params = _load_best_params(ticker)
    hp: dict[str, Any] = {"n_estimators": 200, "max_depth": 5, "min_samples_leaf": 50, "max_features": "sqrt"}
    hp.update(params or {})
    start = int(len(df) * OOS_START_FRAC)
    fold_size = (len(df) - start) // n_folds
    parts = []
    for k in range(n_folds):
        lo = start + k * fold_size
        hi = start + (k + 1) * fold_size if k < n_folds - 1 else len(df)
        train, test = df.iloc[:lo], df.iloc[lo:hi]
        if len(train) < 250 or len(test) < 20:
            continue
        model = RandomForestClassifier(
            n_estimators=int(hp["n_estimators"]),
            max_depth=int(hp["max_depth"]),
            min_samples_leaf=int(hp["min_samples_leaf"]),
            max_features=hp["max_features"],
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
        model.fit(train[feature_cols], train["target"])
        p = model.predict_proba(test[feature_cols])[:, 1]
        parts.append(
            pd.DataFrame(
                {
                    "row_index": test.index.to_numpy(),
                    "timestamp": test["timestamp"].to_numpy(),
                    "ticker": ticker,
                    "fold": k,
                    "y": test["target"].to_numpy(),
                    "p": p,
                }
            )
        )
    return pd.concat(parts, ignore_index=True)


def assign_regime(df: pd.DataFrame, train_end: int, n_states: int = 5, seed: int = SEED) -> pd.Series:
    """Régimen GMM por fila, con el modelo ajustado SOLO en el tramo pre-OOS.

    El GMM que etiqueta el tramo OOS nunca ve esos días (sin lookahead). Las
    filas con features incompletas de calentamiento quedan como ``unknown``.
    """
    features = build_regime_features(df)
    valid = features.dropna().index
    regime = pd.Series("unknown", index=df.index, dtype=object)
    model = MarketRegime(n_states=n_states)
    model.fit(df.iloc[:train_end], walk_forward=False, random_state=seed)
    gmm = model.gmm_
    assert gmm is not None
    oos_valid = valid[valid >= train_end]
    if len(oos_valid) > 0:
        states = gmm.predict(features.loc[oos_valid])
        regime.loc[oos_valid] = [get_regime_label(int(s)) for s in states]
    return regime


def amihud_illiquidity(df: pd.DataFrame, window: int = 20) -> pd.Series:
    """Amihud (2002): media móvil de |return| / volumen en dólares (millones).

    Misma definición que ``inversion.features.advanced_features.add_amihud_illiquidity``
    (la columna no viene cableada en el dataset ml_ready).
    """
    dollar_vol = (df["volume"] * df["close"] / 1e6).replace(0, 1e-9)
    ratio = (df["return"].abs().fillna(0.0) / dollar_vol).rolling(window, min_periods=5).mean()
    return ratio.fillna(0.0)


def liquidity_buckets(illiquidity: pd.Series, train_end: int) -> pd.Series:
    """Terciles de iliquidez calculados en el tramo de entrenamiento (sin lookahead)."""
    q1, q2 = np.quantile(illiquidity.iloc[:train_end].to_numpy(), [1 / 3, 2 / 3])
    values = illiquidity.to_numpy()
    labels = np.where(values <= q1, "liquid", np.where(values <= q2, "mid", "illiquid"))
    return pd.Series(labels, index=illiquidity.index, dtype=object)


def build_oos_frame(tickers: list[str] = TICKERS) -> pd.DataFrame:
    """Genera el OOS walk-forward de todos los tickers con sus segmentos."""
    frames = []
    for ticker in tickers:
        logger.info("walk-forward OOS %s", ticker)
        df, feature_cols = load_ticker(ticker)
        train_end = int(len(df) * OOS_START_FRAC)
        oos = walk_forward_oos(ticker, df, feature_cols)
        regime = assign_regime(df, train_end)
        liq = liquidity_buckets(amihud_illiquidity(df), train_end)
        oos["regime"] = regime.loc[oos["row_index"]].to_numpy()
        oos["liq_bucket"] = liq.loc[oos["row_index"]].to_numpy()
        frames.append(oos)
    out = pd.concat(frames, ignore_index=True)
    out["segment"] = out["regime"].astype(str) + "|" + out["liq_bucket"].astype(str)
    return out


# ── Tabla de pendientes por segmento ─────────────────────────────────────────


def segment_slope_table(oos: pd.DataFrame, n_boot: int = N_BOOT, seed: int = SEED, min_n: int = MIN_SEGMENT_N) -> pd.DataFrame:
    """Pendiente, intercepto, n y SE bootstrap por eje de segmentación.

    Ejes: ``all``, ``regime``, ``liq_bucket``, ``fold``, ``segment``
    (régimen×liquidez) y ``segment_x_fold``. Solo se ajustan celdas con
    ``n >= min_n``.
    """
    specs: list[tuple[str, str, pd.DataFrame]] = [("all", "all", oos)]
    for axis in ("regime", "liq_bucket", "fold", "segment"):
        for value, grp in oos.groupby(axis):
            specs.append((axis, str(value), grp))
    for (segment, fold), grp in oos.groupby(["segment", "fold"]):
        specs.append(("segment_x_fold", f"{segment}|fold={fold}", grp))

    rows = []
    for axis, label, grp in specs:
        if len(grp) < min_n:
            continue
        summary = summarize_slope(
            grp["p"].to_numpy(),
            grp["y"].to_numpy(),
            grp["timestamp"].to_numpy(),
            grp["ticker"].to_numpy(),
            n_boot=n_boot,
            seed=seed,
        )
        rows.append(
            {
                "axis": axis,
                "segment": label,
                "n": summary.n,
                "slope_a": summary.slope,
                "intercept_b": summary.intercept,
                "se_date": summary.se_date,
                "se_ticker": summary.se_ticker,
                "ci_lo": summary.ci_lo,
                "ci_hi": summary.ci_hi,
                "slope_ne_1_significant": summary.significant,
                "n_boot_valid": summary.n_boot_valid,
            }
        )
    return pd.DataFrame(rows)


# ── Comparación Brier/ECE sin fuga ───────────────────────────────────────────


@dataclass(frozen=True)
class ComparisonResult:
    """Métricas de la comparación OOS entre calibración global y por segmento."""

    per_fold: pd.DataFrame
    pooled: pd.DataFrame
    delta_brier: float
    delta_brier_lo: float
    delta_brier_hi: float
    delta_ece: float


def _metrics_rows(y: np.ndarray, probs: dict[str, np.ndarray]) -> list[dict[str, Any]]:
    return [
        {
            "method": name,
            "n": int(len(y)),
            "brier": brier_score(y, p),
            "ece": expected_calibration_error(y, p, n_bins=ECE_BINS),
        }
        for name, p in probs.items()
    ]


def cross_fold_compare(oos: pd.DataFrame, min_fit_n: int = MIN_FIT_N, n_boot: int = N_BOOT, seed: int = SEED) -> ComparisonResult:
    """Compara raw vs Platt global vs calibración por segmento, sin fuga.

    Para cada fold ``k >= 1`` los calibradores se ajustan SOLO con las filas OOS
    de folds anteriores y se evalúan en el fold ``k``. El segmento del
    calibrador es régimen×liquidez (el fold no puede ser segmento del
    calibrador sin fuga: un fold nunca se ha visto antes). Si un segmento no
    alcanza ``min_fit_n`` filas en el pasado, cae al Platt global.
    """
    folds = sorted(int(f) for f in oos["fold"].unique())
    eval_folds = folds[1:]
    if not eval_folds:
        raise ValueError("cross_fold_compare: hacen falta al menos 2 folds OOS")
    parts = []
    for k in eval_folds:
        train = oos[oos["fold"] < k]
        test = oos[oos["fold"] == k]
        if len(train) < 2 * min_fit_n or len(test) == 0:
            continue
        a_g, b_g = fit_recalibration(train["p"].to_numpy(), train["y"].to_numpy())
        seg_params: dict[str, tuple[float, float]] = {}
        for seg, grp in train.groupby("segment"):
            if len(grp) >= min_fit_n:
                seg_params[str(seg)] = fit_recalibration(grp["p"].to_numpy(), grp["y"].to_numpy())
        p_raw = test["p"].to_numpy()
        p_platt = apply_recalibration(p_raw, a_g, b_g)
        default = (a_g, b_g)
        p_segment = np.array([apply_recalibration(np.array([pi]), *seg_params.get(str(s), default))[0] for pi, s in zip(p_raw, test["segment"])])
        parts.append(
            pd.DataFrame(
                {
                    "timestamp": test["timestamp"].to_numpy(),
                    "ticker": test["ticker"].to_numpy(),
                    "fold": k,
                    "y": test["y"].to_numpy(),
                    "p_raw": p_raw,
                    "p_platt": p_platt,
                    "p_segment": p_segment,
                    "n_segments_fitted": len(seg_params),
                }
            )
        )
    eval_df = pd.concat(parts, ignore_index=True)
    y = eval_df["y"].to_numpy()
    probs = {"raw": eval_df["p_raw"].to_numpy(), "platt": eval_df["p_platt"].to_numpy(), "segment": eval_df["p_segment"].to_numpy()}

    per_fold_rows = []
    for k, grp in eval_df.groupby("fold"):
        for row in _metrics_rows(grp["y"].to_numpy(), {name: grp[f"p_{name}"].to_numpy() for name in ("raw", "platt", "segment")}):
            per_fold_rows.append({"fold": int(k), **row})
    per_fold = pd.DataFrame(per_fold_rows)
    pooled = pd.DataFrame(_metrics_rows(y, probs))
    pooled_brier = dict(zip(pooled["method"], pooled["brier"]))
    pooled_ece = dict(zip(pooled["method"], pooled["ece"]))

    delta_row = (eval_df["p_segment"].to_numpy() - y) ** 2 - (eval_df["p_platt"].to_numpy() - y) ** 2
    lo_d, hi_d = _cluster_bootstrap_mean_ci(delta_row, eval_df["timestamp"].to_numpy(), n_boot, seed)
    lo_t, hi_t = _cluster_bootstrap_mean_ci(delta_row, eval_df["ticker"].to_numpy(), n_boot, seed + 1)
    lo = min(lo_d, lo_t) if np.isfinite(lo_d) and np.isfinite(lo_t) else (lo_d if np.isfinite(lo_d) else lo_t)
    hi = max(hi_d, hi_t) if np.isfinite(hi_d) and np.isfinite(hi_t) else (hi_d if np.isfinite(hi_d) else hi_t)
    return ComparisonResult(
        per_fold=per_fold,
        pooled=pooled,
        delta_brier=float(pooled_brier["segment"] - pooled_brier["platt"]),
        delta_brier_lo=float(lo),
        delta_brier_hi=float(hi),
        delta_ece=float(pooled_ece["segment"] - pooled_ece["platt"]),
    )


# ── Informe ──────────────────────────────────────────────────────────────────


def _md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for row in df.itertuples(index=False):
        cells = []
        for value in row:
            if isinstance(value, (float, np.floating)):
                cells.append("nan" if not np.isfinite(value) else f"{float(value):.3f}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _verdict(comparison: ComparisonResult) -> str:
    if comparison.delta_brier_hi < 0 and comparison.delta_ece < 0:
        return "**Sí:** la calibración por segmento mejora Brier y ECE frente a Platt global fuera de muestra."
    if comparison.delta_brier_lo > 0:
        return "**No:** la calibración por segmento empeora el Brier de forma significativa (el IC del ΔBrier excluye 0 por arriba); el condicionamiento no aporta."
    if comparison.delta_ece > 0 and comparison.delta_brier_hi >= 0:
        return "**No:** la calibración por segmento no mejora frente a Platt global (ECE peor y Brier sin mejora fuera de muestra)."
    return "**No concluyente:** la diferencia de Brier cae dentro del ruido del bootstrap (el IC contiene 0)."


def per_ticker_summary(oos: pd.DataFrame) -> pd.DataFrame:
    """AUC y medias por ticker: contexto de cuánta señal OOS tiene el modelo."""
    from sklearn.metrics import roc_auc_score

    rows = []
    for ticker, grp in oos.groupby("ticker"):
        y, p = grp["y"].to_numpy(), grp["p"].to_numpy()
        auc = float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else float("nan")
        rows.append({"ticker": str(ticker), "n": len(grp), "auc": auc, "mean_p": float(p.mean()), "mean_y": float(y.mean())})
    return pd.DataFrame(rows)


def _write_report(
    report_path: Path,
    table: pd.DataFrame,
    comparison: ComparisonResult,
    per_ticker: pd.DataFrame,
    n_tickers: int,
    n_oos: int,
) -> str:
    def show(axis: str) -> pd.DataFrame:
        sub = table[table["axis"] == axis][["segment", "n", "slope_a", "intercept_b", "se_date", "se_ticker", "ci_lo", "ci_hi", "slope_ne_1_significant"]]
        return sub.rename(
            columns={
                "segment": "segmento",
                "slope_a": "a",
                "intercept_b": "b",
                "slope_ne_1_significant": "a≠1 sig.",
            }
        )

    seg_table = table[table["axis"] == "segment"]
    n_sig = int(seg_table["slope_ne_1_significant"].sum())
    n_seg = int(len(seg_table))

    md = f"""# Calibración condicional por régimen (CAL-009)

Generado por `inversion/calibration/regime_calibration.py` sobre {n_tickers} tickers
({", ".join(TICKERS)}) y {n_oos} observaciones OOS walk-forward.

## Protocolo

- **Probabilidades OOS**: RandomForest expanding-window (5 folds, último 40% del
  histórico), sin shuffle. Cada fold entrena solo con el pasado.
- **Segmentos**: régimen GMM de 5 estados (`inversion/market_regime.py`) ajustado
  **solo** en el tramo pre-OOS; liquidez de Amihud en terciles del tramo de
  entrenamiento; fold temporal.
- **Horizonte**: el target del proyecto es único ("sube >2% en 5 días"), así que
  no existe un eje de horizonte que segmentar. Se usa el fold como tercer eje
  temporal y se documenta aquí en vez de inventar horizontes.
- **Pendiente de recalibración**: `y ~ b + a·logit(p)` por máxima verosimilitud.
  `a<1` ⇒ sobreconfianza; `a>1` ⇒ infraconfianza; `a=1` ⇒ escala correcta.
- **Bootstrap**: {N_BOOT} réplicas remuestreando **fechas** completas (dependencia
  cross-ticker) y, por separado, **tickers** completos (dependencia serial). El IC
  es el conservador (unión de ambos). Una pendiente es significativa solo si su
  IC excluye 1.
- **Comparación sin fuga**: para cada fold k≥1, Platt global y calibración por
  segmento se ajustan solo con folds anteriores y se evalúan en k.

### Señal OOS por ticker

{_md_table(per_ticker)}

Si el AUC es ≈0.5 el modelo OOS apenas discrimina: la pendiente de
recalibración baja hacia 0 no es un fallo del ajuste, sino que las
probabilidades no ordenan los outcomes.

## Pendientes por segmento

### Global

{_md_table(show("all"))}

### Por régimen

{_md_table(show("regime"))}

### Por liquidez

{_md_table(show("liq_bucket"))}

### Por fold

{_md_table(show("fold"))}

### Régimen × liquidez

{_md_table(show("segment"))}

De {n_seg} segmentos régimen×liquidez con n≥{MIN_SEGMENT_N}, **{n_sig}** tienen
pendiente significativamente distinta de 1 (IC bootstrap sin 1). El detalle por
fold está en `reports/calibration_by_regime.csv`.

## Brier/ECE: raw vs Platt global vs segmento

### Agregado (folds evaluados)

{_md_table(comparison.pooled)}

### Por fold

{_md_table(comparison.per_fold)}

ΔBrier (segmento − Platt) = **{comparison.delta_brier:+.5f}**
(IC bootstrap conservador [{comparison.delta_brier_lo:+.5f}, {comparison.delta_brier_hi:+.5f}]).
ΔECE (segmento − Platt) = **{comparison.delta_ece:+.5f}**.
Negativo = el segmento mejora.

## Veredicto

{_verdict(comparison)}

## Limitaciones

- La comparación sin fuga solo puede evaluar folds 1-4: el primer fold OOS no
  tiene pasado OOS con el que ajustar calibradores.
- Los terciles de liquidez se fijan en el tramo de entrenamiento; como el
  volumen en dólares crece con el tiempo, el tramo OOS cae mayoritariamente en
  el bucket líquido y los otros dos son pequeños (SE anchos).
- `inversion.models` no importa en este checkout (import roto preexistente en
  `train_ensemble.py` → `fit_and_save_scaler`), así que las features se
  seleccionan del propio dataset ml_ready (numéricas salvo OHLCV y target) en
  vez de con `available_feature_cols`, y los mejores hiperparámetros se leen
  del JSON de Optuna directamente.
- El régimen es una etiqueta descriptiva del GMM, no una señal tradeable; el
  mapeo estado→nombre es el fijo del repo y no se reordena por datos.
- La liquidez de Amihud se calcula desde `return`, `close` y `volume` porque la
  columna `amihud_illiquidity` no está cableada en el dataset ml_ready.
- Con 7 tickers, el bootstrap por ticker es grueso (7 clusters); por eso se
  reporta junto al de fecha y se usa el IC conservador.
- El bootstrap condiciona en los segmentos observados: no cubre incertidumbre
  sobre la asignación de régimen.
"""
    report_path.write_text(md, encoding="utf-8")
    return md


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    reports = paths.REPORTS_DIR
    reports.mkdir(parents=True, exist_ok=True)

    oos = build_oos_frame()
    oos_out = oos[["ticker", "timestamp", "fold", "p", "y", "regime", "liq_bucket"]].copy()
    oos_out["p"] = oos_out["p"].round(6)
    oos_out.to_csv(reports / "oos_predictions.csv", index=False)
    folds = sorted(int(f) for f in oos["fold"].unique())
    print(f"[CAL-009] OOS: {len(oos)} filas · {oos['ticker'].nunique()} tickers · folds {folds}")

    table = segment_slope_table(oos)
    table.to_csv(reports / "calibration_by_regime.csv", index=False)

    comparison = cross_fold_compare(oos)
    per_ticker = per_ticker_summary(oos)
    report_path = reports / "calibracion_condicional.md"
    _write_report(report_path, table, comparison, per_ticker, n_tickers=len(TICKERS), n_oos=len(oos))

    print("\n[CAL-009] Pendientes principales (a=1 ⇒ bien calibrado):")
    for axis in ("all", "regime", "liq_bucket", "fold"):
        sub = table[table["axis"] == axis]
        for row in sub.itertuples(index=False):
            flag = "*" if row.slope_ne_1_significant else " "
            print(f"  {axis:<11} {str(row.segment):<12} n={row.n:<5} a={row.slope_a:6.3f}{flag} b={row.intercept_b:+.3f} IC=[{row.ci_lo:.3f}, {row.ci_hi:.3f}]")

    print("\n[CAL-009] Brier/ECE OOS (sin fuga):")
    for row in comparison.pooled.itertuples(index=False):
        print(f"  {row.method:<8} n={row.n:<6} Brier={row.brier:.5f} ECE={row.ece:.5f}")
    print(f"  ΔBrier segmento−Platt = {comparison.delta_brier:+.5f} IC=[{comparison.delta_brier_lo:+.5f}, {comparison.delta_brier_hi:+.5f}]")
    print(f"  ΔECE   segmento−Platt = {comparison.delta_ece:+.5f}")
    print(f"[CAL-009] Artefactos en {reports}: calibration_by_regime.csv · oos_predictions.csv · calibracion_condicional.md")


if __name__ == "__main__":
    main()
