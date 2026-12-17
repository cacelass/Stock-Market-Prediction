# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
edgebet/features/feature_selector.py
Feature audit: ~300 → ~230 features.

Targets:
  1. Leakage detection  — features suspiciously correlated with target (>0.7)
  2. Null filter        — features with >20% NaN in training set
  3. Variance filter    — near-zero variance (std < 1e-6)
  4. Correlation prune  — redundant pairs (|corr| > 0.95, keep the one with
                          higher mean abs correlation with target)
  5. Importance prune   — features with zero importance across all leagues
                          (reads meta.json if available)
  6. Report             — JSON + console summary, written to reports/

Usage (in audit_and_redesign.py or tasks.py):
    from inversion.features.feature_selector import run_feature_audit
    keep, report = run_feature_audit(X_train, y_train, feature_cols, league="laliga")
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional, Any, cast
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

NULL_THRESHOLD = 0.20        # Drop if >20% NaN
VARIANCE_THRESHOLD = 1e-6    # Drop near-zero variance
CORR_LEAKAGE_THRESHOLD = 0.70  # Suspicious target correlation
CORR_REDUNDANCY_THRESHOLD = 0.95  # Redundant feature pair

# Patterns that should NEVER appear as features (known leakage sources)
LEAKAGE_PATTERNS = [
    r"^FT",           # Full-time result columns
    r"^HT",           # Half-time (if using same-match HT data in FT model)
    r"FTHG$", r"FTAG$",  # Goals of current match
    r"_result$",      # Any encoded result
    r"^target",
    r"^label",
    r"^y_",
    r"_prob_true",    # Post-match calibration outputs
]


# ---------------------------------------------------------------------------
# 1. Leakage detection
# ---------------------------------------------------------------------------

def detect_leakage(
    X: pd.DataFrame,
    y: pd.Series,
    feature_cols: list[str],
    threshold: float = CORR_LEAKAGE_THRESHOLD,
) -> list[str]:
    """
    Returns features with |Pearson corr| > threshold with target.
    Also flags columns matching LEAKAGE_PATTERNS regardless of correlation.
    """
    leaky: list[str] = []

    # Pattern-based
    for col in feature_cols:
        for pat in LEAKAGE_PATTERNS:
            if re.search(pat, col, re.IGNORECASE):
                leaky.append(col)
                break

    # Statistical: high correlation with target
    available = [c for c in feature_cols if c in X.columns and c not in leaky]
    if available:
        numeric = X[available].select_dtypes(include=[np.number])
        corrs = numeric.corrwith(y.astype(float)).abs()
        stat_leaky = corrs[corrs > threshold].index.tolist()
        leaky.extend(stat_leaky)

    return list(set(leaky))


# ---------------------------------------------------------------------------
# 2. Null filter
# ---------------------------------------------------------------------------

def detect_high_nulls(
    X: pd.DataFrame,
    feature_cols: list[str],
    threshold: float = NULL_THRESHOLD,
) -> list[str]:
    """Features with null rate > threshold."""
    avail = [c for c in feature_cols if c in X.columns]
    null_rates = X[avail].isnull().mean()
    return cast(list[str], null_rates[null_rates > threshold].index.tolist())


# ---------------------------------------------------------------------------
# 3. Variance filter
# ---------------------------------------------------------------------------

def detect_low_variance(
    X: pd.DataFrame,
    feature_cols: list[str],
    threshold: float = VARIANCE_THRESHOLD,
) -> list[str]:
    """Features with std < threshold (near-constant)."""
    avail = [c for c in feature_cols if c in X.columns]
    numeric = X[avail].select_dtypes(include=[np.number])
    stds = numeric.std()
    return cast(list[str], stds[stds < threshold].index.tolist())


# ---------------------------------------------------------------------------
# 4. Correlation pruning
# ---------------------------------------------------------------------------

def detect_redundant_pairs(
    X: pd.DataFrame,
    feature_cols: list[str],
    y: pd.Series,
    threshold: float = CORR_REDUNDANCY_THRESHOLD,
) -> list[str]:
    """
    For each highly-correlated pair (|corr| > threshold), drop the one
    with LOWER mean absolute correlation with the target.
    """
    avail = [c for c in feature_cols if c in X.columns]
    numeric = X[avail].select_dtypes(include=[np.number]).fillna(0)

    # Feature-target correlations
    feat_target_corr = numeric.corrwith(y.astype(float)).abs()

    corr_matrix = numeric.corr().abs()
    upper = corr_matrix.where(np.triu(np.ones(corr_matrix.shape), k=1).astype(bool))

    to_drop: set[str] = set()
    for col in upper.columns:
        redundant = upper[col][upper[col] > threshold].index.tolist()
        for other in redundant:
            # Drop the one with lower target correlation
            score_col = feat_target_corr.get(col, 0.0)
            score_other = feat_target_corr.get(other, 0.0)
            drop = other if score_col >= score_other else col
            to_drop.add(drop)

    return list(to_drop)


# ---------------------------------------------------------------------------
# 5. Importance-based pruning (reads meta.json)
# ---------------------------------------------------------------------------

def detect_zero_importance(
    feature_cols: list[str],
    league: Optional[str] = None,
    meta_dir: Path = Path("reports"),
    min_importance: float = 0.0,
) -> list[str]:
    """
    Features with zero (or near-zero) importance in saved meta.json.
    Only applied if meta.json has feature_importances key.
    """
    zero_imp: list[str] = []

    leagues = [league] if league else []
    if not leagues:
        # Try all leagues from reports/
        for p in meta_dir.glob("meta_*.json"):
            m = re.match(r"meta_(.+)\.json", p.name)
            if m:
                leagues.append(m.group(1))

    importances: dict[str, float] = {}
    for lg in leagues:
        meta_path = meta_dir / f"meta_{lg}.json"
        if not meta_path.exists():
            continue
        try:
            with open(meta_path) as f:
                meta = json.load(f)
            fi = meta.get("feature_importances", {})
            for feat, imp in fi.items():
                importances[feat] = importances.get(feat, 0.0) + imp
        except (json.JSONDecodeError, KeyError):
            pass

    if importances:
        for col in feature_cols:
            if importances.get(col, -1.0) <= min_importance:
                zero_imp.append(col)

    return zero_imp


# ---------------------------------------------------------------------------
# 6. Population Stability Index (PSI) — detección de drift de features (#18)
# ---------------------------------------------------------------------------
# Ref: revisión sistemática — el drift de distribución de una feature entre
# entrenamiento y producción degrada la fiabilidad de las predicciones sin que
# las métricas in-sample lo detecten. El PSI cuantifica ese drift por feature.
#
# Interpretación estándar del PSI por feature:
#   < 0.10 → distribución estable (sin cambio significativo)
#   0.10–0.25 → drift moderado (revisar / vigilar)
#   > 0.25 → drift alto (feature sospechosa; la señal pierde fiabilidad)

PSI_STABLE_THRESHOLD    = 0.10
PSI_MODERATE_THRESHOLD  = 0.25
PSI_BUCKETS             = 10


def compute_psi(
    expected: pd.Series,
    actual: pd.Series,
    buckets: int = PSI_BUCKETS,
) -> float:
    """
    Population Stability Index de una feature numérica.

    La feature se segmenta en `buckets` intervalos definidos por el % de
    la distribución *esperada* (típicamente entrenamiento). Se comparan las
    proporciones observadas (pct_actual) contra las esperadas (pct_expected)
    por bucket:

        PSI = Σ (pct_actual - pct_expected) * ln(pct_actual / pct_expected)

    Reglas de robustez:
      - PCA/expected sin varianza → PSI = 0 (no hay drift medible).
      - Buckets vacíos → se añade un epsilon (1e-4) para evitar log(0).
      - Cualquier feature para la que no se pueda calcular el PSI de forma
        fiable devuelve 0.0 (sin drift → no se elimina por pánico ni se
        bloquea una feature válida).
    """
    expected = pd.to_numeric(expected, errors="coerce").dropna()
    actual   = pd.to_numeric(actual,   errors="coerce").dropna()

    if expected.empty or actual.empty:
        return 0.0

    exp_std = float(expected.std())
    if not np.isfinite(exp_std) or exp_std < 1e-12:
        # Feature prácticamente constante en la referencia: no hay buckets
        # con sentido. Si la actual también es estable, PSI ≈ 0.
        act_std = float(actual.std())
        if not np.isfinite(act_std) or act_std < 1e-6:
            return 0.0
        return PSI_MODERATE_THRESHOLD  # referencia plana, actual con varianza

    # Buckets por cuantiles de la distribución esperada
    edges = np.quantile(expected, np.linspace(0.0, 1.0, buckets + 1))
    edges[0]  = -np.inf
    edges[-1] =  np.inf

    pct_exp = np.zeros(buckets, dtype=float)
    pct_act = np.zeros(buckets, dtype=float)

    for i in range(buckets):
        lo, hi = edges[i], edges[i + 1]
        pct_exp[i] = ((expected >= lo) & (expected <= hi)).mean()
        pct_act[i] = ((actual   >= lo) & (actual   <= hi)).mean()

    # Evitar log(0): epsilon simétrico
    eps = 1e-4
    pct_exp = np.clip(pct_exp, eps, 1.0)
    pct_act = np.clip(pct_act, eps, 1.0)

    psi = float(np.sum((pct_act - pct_exp) * np.log(pct_act / pct_exp)))
    return round(psi, 6)


def detect_drift_features(
    X_ref: pd.DataFrame,
    X_new: pd.DataFrame,
    feature_cols: list[str],
    moderate_threshold: float = PSI_MODERATE_THRESHOLD,
    buckets: int = PSI_BUCKETS,
) -> dict[str, float]:
    """
    Calcula el PSI de cada feature entre la referencia (X_ref) y los datos
    nuevos (X_new). Devuelve {feature: psi} solo para features cuyo PSI
    supere `moderate_threshold` (drift moderado/alto).

    X_ref  — distribución de entrenamiento (baseline).
    X_new  — distribución de producción / datos recientes a comparar.
    feature_cols — lista de features numéricas a evaluar.
    """
    result: dict[str, float] = {}
    for col in feature_cols:
        if col not in X_ref.columns or col not in X_new.columns:
            continue
        if not pd.api.types.is_numeric_dtype(X_ref[col]) or \
           not pd.api.types.is_numeric_dtype(X_new[col]):
            continue
        try:
            psi = compute_psi(X_ref[col], X_new[col], buckets=buckets)
        except Exception as exc:  # no dejar que una feature rompa el audit
            logger.debug("PSI no calculable para %s: %s", col, exc)
            psi = 0.0
        if psi > moderate_threshold:
            result[col] = psi
    return result


# ---------------------------------------------------------------------------
# 7. Full audit
# ---------------------------------------------------------------------------

def run_feature_audit(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    feature_cols: list[str],
    league: Optional[str] = None,
    reports_dir: Path = Path("reports"),
    verbose: bool = True,
    X_new: Optional[pd.DataFrame] = None,
    psi_threshold: float = PSI_MODERATE_THRESHOLD,
) -> tuple[list[str], dict[str, Any]]:
    """
    Run full feature audit. Returns (keep_features, report_dict).

    Pipeline:
      1. Leakage detection
      2. Null filter (>20%)
      3. Variance filter
      4. Redundancy pruning (|corr| > 0.95)
      5. Zero-importance pruning (from meta.json)
      6. (opcional) Drift por PSI vs X_new — solo informativo/monitoreo

    Note: steps are applied sequentially — each step operates on the
    survivors of the previous step to avoid double-counting.

    X_new: si se proporciona, compara cada feature del entrenamiento contra
    los datos de producción mediante PSI (#18) y registra en el reporte las
    features con drift (PSI > psi_threshold). El PSI NO elimina features del
    conjunto `kept` — es una señal de vigilancia, no un filtro — para no
    devaluar features válidas por pánico y mantener la compatibilidad con el
    pipeline de entrenamiento existente.
    """
    report: dict[str, Any] = {
        "initial_count": len(feature_cols),
        "dropped_leakage": [],
        "dropped_nulls": [],
        "dropped_low_variance": [],
        "dropped_redundant": [],
        "dropped_zero_importance": [],
        "drift_features": {},
        "psi_buckets": PSI_BUCKETS,
        "kept": [],
    }

    remaining = list(feature_cols)

    # Step 1: Leakage
    leaky = detect_leakage(X_train, y_train, remaining)
    report["dropped_leakage"] = sorted(leaky)
    remaining = [c for c in remaining if c not in leaky]

    # Step 2: Nulls
    high_null = detect_high_nulls(X_train, remaining)
    report["dropped_nulls"] = sorted(high_null)
    remaining = [c for c in remaining if c not in high_null]

    # Step 3: Variance
    low_var = detect_low_variance(X_train, remaining)
    report["dropped_low_variance"] = sorted(low_var)
    remaining = [c for c in remaining if c not in low_var]

    # Step 4: Redundancy
    redundant = detect_redundant_pairs(X_train, remaining, y_train)
    report["dropped_redundant"] = sorted(redundant)
    remaining = [c for c in remaining if c not in redundant]

    # Step 5: Zero importance
    zero_imp = detect_zero_importance(remaining, league=league, meta_dir=reports_dir)
    report["dropped_zero_importance"] = sorted(zero_imp)
    remaining = [c for c in remaining if c not in zero_imp]

    # Step 6 (opcional): drift por PSI vs datos de producción (#18).
    # Solo informativo/monitoreo: NO elimina features del conjunto `kept`.
    if X_new is not None and len(X_new) > 0:
        drift = detect_drift_features(
            X_train, X_new,
            feature_cols=remaining,
            moderate_threshold=psi_threshold,
            buckets=PSI_BUCKETS,
        )
        report["drift_features"] = {k: v for k, v in sorted(drift.items(), key=lambda kv: -kv[1])}

    report["kept"] = remaining
    report["final_count"] = len(remaining)
    report["total_dropped"] = report["initial_count"] - report["final_count"]

    if verbose:
        _print_audit_report(report)

    # Write JSON
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_{league}" if league else ""
    out_path = reports_dir / f"feature_audit{suffix}.json"
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2)
    logger.info("Feature audit written to %s", out_path)

    return remaining, report


def _print_audit_report(report: dict[str, Any]) -> None:
    n_init = report["initial_count"]
    n_final = report["final_count"]
    logger.info(f"\n{'='*55}")
    logger.info(f"  FEATURE AUDIT  {n_init} → {n_final}  (−{report['total_dropped']})")
    logger.info(f"{'='*55}")

    groups = [
        ("Leakage",        "dropped_leakage"),
        ("Nulls >20%",     "dropped_nulls"),
        ("Low variance",   "dropped_low_variance"),
        ("Redundant",      "dropped_redundant"),
        ("Zero importance","dropped_zero_importance"),
    ]
    for label, key in groups:
        dropped = report[key]
        if dropped:
            logger.info(f"  {label:20s}: {len(dropped):3d}  {dropped[:5]}{'…' if len(dropped)>5 else ''}")

    drift = report.get("drift_features", {})
    if drift:
        _top = list(drift.items())[:5]
        _sum = ", ".join(f"{k}={v:.2f}" for k, v in _top)
        logger.info(f"  {'Drift PSI (#18)':20s}: {len(drift):3d}  {_sum}{'…' if len(drift)>5 else ''}")

    logger.info(f"{'='*55}")
    logger.info(f"  Kept: {n_final} features")
    logger.info(f"{'='*55}\n")


# ---------------------------------------------------------------------------
# Feature name normalizer (team names → canonical IDs)
# ---------------------------------------------------------------------------

def normalize_feature_names(df: pd.DataFrame) -> pd.DataFrame:
    """
    Rename any feature with spaces or special chars to snake_case.
    Prevents LightGBM warnings on feature names.
    """
    rename = {}
    for col in df.columns:
        new = re.sub(r"[^a-zA-Z0-9_]", "_", col).lower().strip("_")
        new = re.sub(r"__+", "_", new)
        if new != col:
            rename[col] = new
    if rename:
        df = df.rename(columns=rename)
        logger.debug("Renamed %d columns: %s", len(rename), list(rename.items())[:5])
    return df


# ---------------------------------------------------------------------------
# Null imputation strategy (per feature type)
# ---------------------------------------------------------------------------

def impute_features(
    df: pd.DataFrame,
    feature_cols: list[str],
    strategy: str = "median",
) -> pd.DataFrame:
    """
    Impute NaN in feature_cols.
    strategy: 'median' (default), 'zero', 'mean'
    LightGBM handles NaN natively but XGBoost/stacking needs filled values.
    """
    avail = [c for c in feature_cols if c in df.columns]
    df = df.copy()

    for col in avail:
        if df[col].isnull().any():
            if strategy == "zero":
                df[col] = df[col].fillna(0.0)
            elif strategy == "mean":
                df[col] = df[col].fillna(df[col].mean())
            else:  # median
                df[col] = df[col].fillna(df[col].median())

    return df
