# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""
Feature Engineering Agent — análisis automatizado de features.

Analiza: correlación, VIF, mutual information, SHAP, leakage,
estabilidad temporal, PSI, y genera nuevas features derivadas.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Any
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr, kendalltau
from sklearn.feature_selection import mutual_info_classif, mutual_info_regression
from sklearn.inspection import permutation_importance
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import LabelEncoder

try:
    import shap
    _HAS_SHAP = True
except ImportError:
    _HAS_SHAP = False

logger = logging.getLogger(__name__)

REPORTS_DIR = Path("reports") / "feature_agent"


class FeatureEngineeringAgent:
    """
    Feature Engineering Agent — Análisis completo del conjunto de features.

    Análisis implementados:
      ✅ Correlación con target (Pearson, Spearman, Kendall)
      ✅ Correlación entre variables (Pearson, Spearman, Kendall)
      ✅ Multicolinealidad (VIF)
      ✅ Mutual Information
      ✅ Importancia por permutación
      ✅ SHAP values
      ✅ Importancia del modelo (RandomForest)
      ✅ Data leakage detection (correlación+patrones)
      ✅ Variables constantes / casi constantes
      ✅ Variables altamente desbalanceadas
      ✅ Categorías raras
      ✅ Estabilidad temporal
      ✅ PSI (Population Stability Index)
      ✅ Generación de nuevas features derivadas
    """

    def __init__(
        self,
        target_type: str = "regression",
        random_state: int = 42,
        vif_threshold: float = 10.0,
        const_threshold: float = 1e-6,
        imbalance_threshold: float = 0.95,
        rare_category_threshold: float = 0.01,
        psi_threshold: float = 0.25,
    ):
        self.target_type = target_type
        self.random_state = random_state
        self.vif_threshold = vif_threshold
        self.const_threshold = const_threshold
        self.imbalance_threshold = imbalance_threshold
        self.rare_category_threshold = rare_category_threshold
        self.psi_threshold = psi_threshold
        self.report = {}
        self._feature_imp = None

    def analyze(
        self,
        X: pd.DataFrame,
        y: Optional[pd.Series] = None,
        feature_cols: Optional[list[str]] = None,
        league: str = "",
        X_ref: Optional[pd.DataFrame] = None,
        time_col: Optional[str] = None,
        generate_features: bool = True,
        save_report: bool = True,
    ) -> dict[str, Any]:
        """Ejecuta análisis completo y devuelve report."""
        if feature_cols is None:
            feature_cols = [c for c in X.columns if c.startswith("f_")]

        self._validate_inputs(X, y, feature_cols)

        self.report = {
            "league": league,
            "timestamp": datetime.now().isoformat(),
            "n_features_initial": len(feature_cols),
            "n_samples": len(X),
            "target_type": self.target_type,
        }

        X_num = X[feature_cols].select_dtypes(include=[np.number]).copy()

        if y is not None and len(y) > 0:
            self._analyze_target_correlation(X_num, y, feature_cols)
            self._analyze_mutual_information(X_num, y)
            self._analyze_model_importance(X_num, y, feature_cols)
            self._analyze_permutation_importance(X_num, y, feature_cols)
            self._analyze_shap(X_num, y, feature_cols)
            self._detect_leakage(X_num, y, feature_cols)
            self._detect_imbalanced_variables(y)

        self._analyze_intercorrelation(X_num, feature_cols)
        self._analyze_vif(X_num, feature_cols)
        self._detect_constant_variables(X_num, feature_cols)
        self._detect_rare_categories(X, feature_cols)

        if time_col is not None and time_col in X.columns:
            self._analyze_temporal_stability(X, X_num, feature_cols, time_col)

        if X_ref is not None:
            self._analyze_psi(X, X_ref, feature_cols)

        self.report["n_features_final"] = len(feature_cols)
        self._compute_recommendations(feature_cols)

        if generate_features:
            new_feats = self._generate_derived_features(X, feature_cols, y)
            self.report["n_new_features_generated"] = len(new_feats)
            self.report["new_features"] = new_feats

        if save_report:
            self._save_report(league)

        return self.report

    # ── Validación ───────────────────────────────────────────────────

    def _validate_inputs(self, X, y, cols):
        if not cols:
            raise ValueError("No feature columns found")

    # ── 1. Correlación con target ────────────────────────────────────

    def _analyze_target_correlation(self, X_num, y, feature_cols):
        yf = y.astype(float)
        results = []
        for c in X_num.columns:
            xv = X_num[c].dropna()
            yv = yf.loc[xv.index]
            if len(xv) < 10:
                continue
            try:
                pr, _ = pearsonr(xv, yv)
                sr, _ = spearmanr(xv, yv)
                kt, _ = kendalltau(xv, yv)
            except Exception:
                continue
            results.append({
                "feature": c, "pearson": round(pr, 4),
                "spearman": round(sr, 4), "kendall": round(kt, 4),
            })

        df = pd.DataFrame(results)
        self.report["target_correlation"] = {
            "n_analyzed": len(df),
            "high_pearson": df[df["pearson"].abs() > 0.7].to_dict("records")
                if len(df) else [],
            "high_spearman": df[df["spearman"].abs() > 0.7].to_dict("records")
                if len(df) else [],
            "all": df.to_dict("records") if len(df) else [],
        }

    # ── 2. Correlación entre variables ───────────────────────────────

    def _analyze_intercorrelation(self, X_num, feature_cols):
        if X_num.shape[1] < 2:
            return

        corr_p = X_num.corr(method="pearson").abs()
        corr_s = X_num.corr(method="spearman").abs()
        corr_k = X_num.corr(method="kendall").abs()

        high_pairs = []
        for i in range(len(corr_p.columns)):
            for j in range(i + 1, len(corr_p.columns)):
                c1, c2 = corr_p.columns[i], corr_p.columns[j]
                pc = corr_p.iloc[i, j]
                sc = corr_s.iloc[i, j]
                kc = corr_k.iloc[i, j]
                if pc > 0.95 or sc > 0.95:
                    high_pairs.append({
                        "var1": c1, "var2": c2,
                        "pearson": round(pc, 4), "spearman": round(sc, 4), "kendall": round(kc, 4),
                    })

        self.report["intercorrelation"] = {
            "pearson_matrix": corr_p.to_dict() if len(corr_p) <= 30 else "truncated",
            "high_corr_pairs": high_pairs,
        }

    # ── 3. VIF ───────────────────────────────────────────────────────

    def _analyze_vif(self, X_num, feature_cols):
        from statsmodels.stats.outliers_influence import variance_inflation_factor
        try:
            Xc = X_num.dropna().replace([np.inf, -np.inf], np.nan).fillna(0)
            Xc = Xc.loc[:, Xc.std() > self.const_threshold]
            if Xc.shape[1] < 2:
                return
            Xc = Xc.iloc[:, :min(Xc.shape[1], 100)]
            vif_data = []
            for i in range(Xc.shape[1]):
                vif = variance_inflation_factor(Xc.values, i)
                vif_data.append({"feature": Xc.columns[i], "vif": round(float(vif), 2)})
            df_vif = pd.DataFrame(vif_data)
            self.report["vif"] = {
                "high_vif": df_vif[df_vif["vif"] > self.vif_threshold].to_dict("records")
                    if len(df_vif) else [],
                "all": df_vif.to_dict("records") if len(df_vif) else [],
            }
        except Exception as e:
            self.report["vif"] = {"error": str(e)}
            logger.warning("VIF failed: %s", e)

    # ── 4. Mutual Information ────────────────────────────────────────

    def _analyze_mutual_information(self, X_num, y):
        Xc = X_num.dropna().replace([np.inf, -np.inf], np.nan).fillna(0)
        Xc = Xc.loc[:, Xc.std() > self.const_threshold]
        if Xc.shape[1] < 2 or Xc.shape[0] < 10:
            return
        yf = y.astype(float).loc[Xc.index]
        if self.target_type == "classification":
            mi = mutual_info_classif(Xc.values, (yf > yf.median()).astype(int),
                                      random_state=self.random_state)
        else:
            mi = mutual_info_regression(Xc.values, yf, random_state=self.random_state)

        mi_df = pd.DataFrame({"feature": Xc.columns, "mutual_info": mi.round(5)})
        self.report["mutual_information"] = {
            "top20": mi_df.sort_values("mutual_info", ascending=False).head(20).to_dict("records"),
            "all": mi_df.to_dict("records"),
        }

    # ── 5. Shap ──────────────────────────────────────────────────────

    def _analyze_shap(self, X_num, y, feature_cols):
        if not _HAS_SHAP:
            self.report["shap"] = {"note": "shap not installed"}
            return
        try:
            Xs = X_num.dropna().replace([np.inf, -np.inf], np.nan).fillna(0)
            Xs = Xs.iloc[:, :min(Xs.shape[1], 50)]
            if Xs.shape[0] < 100 or Xs.shape[1] < 2:
                return
            yf = y.astype(float).loc[Xs.index]
            model = RandomForestRegressor(n_estimators=50, max_depth=6,
                                           random_state=self.random_state)
            model.fit(Xs, yf)
            explainer = shap.TreeExplainer(model)
            shap_vals = explainer.shap_values(Xs.sample(min(200, len(Xs)), random_state=42))
            importances = np.abs(shap_vals).mean(axis=0)
            si = pd.DataFrame({"feature": Xs.columns, "shap_importance": importances.round(6)})
            self.report["shap"] = {
                "top20": si.sort_values("shap_importance", ascending=False).head(20).to_dict("records"),
            }
        except Exception as e:
            self.report["shap"] = {"error": str(e)}

    # ── 6. Model Importance (RandomForest) ───────────────────────────

    def _analyze_model_importance(self, X_num, y, feature_cols):
        Xc = X_num.dropna().replace([np.inf, -np.inf], np.nan).fillna(0)
        Xc = Xc.loc[:, Xc.std() > self.const_threshold]
        if Xc.shape[1] < 2 or Xc.shape[0] < 20:
            return
        yf = y.astype(float).loc[Xc.index]
        model = RandomForestRegressor(n_estimators=100, max_depth=8,
                                       random_state=self.random_state, n_jobs=-1)
        model.fit(Xc, yf)
        imp = pd.DataFrame({
            "feature": Xc.columns,
            "importance": model.feature_importances_.round(6),
        }).sort_values("importance", ascending=False)
        self.report["model_importance"] = {
            "top20": imp.head(20).to_dict("records"),
            "zero_importance": imp[imp["importance"] == 0]["feature"].tolist(),
        }
        self._feature_imp = imp

    # ── 7. Permutation Importance ────────────────────────────────────

    def _analyze_permutation_importance(self, X_num, y, feature_cols):
        Xc = X_num.dropna().replace([np.inf, -np.inf], np.nan).fillna(0)
        Xc = Xc.loc[:, Xc.std() > self.const_threshold]
        if Xc.shape[1] < 2 or Xc.shape[0] < 20:
            return
        yf = y.astype(float).loc[Xc.index]
        model = RandomForestRegressor(n_estimators=50, max_depth=6,
                                       random_state=self.random_state, n_jobs=-1)
        model.fit(Xc, yf)
        try:
            r = permutation_importance(model, Xc, yf, n_repeats=5,
                                       random_state=self.random_state, n_jobs=-1)
            pi = pd.DataFrame({
                "feature": Xc.columns,
                "perm_importance": r.importances_mean.round(6),
                "perm_std": r.importances_std.round(6),
            }).sort_values("perm_importance", ascending=False)
            self.report["permutation_importance"] = {
                "top20": pi.head(20).to_dict("records"),
            }
        except Exception as e:
            self.report["permutation_importance"] = {"error": str(e)}

    # ── 8. Data Leakage ──────────────────────────────────────────────

    def _detect_leakage(self, X_num, y, feature_cols):
        LEAKAGE_PATTERNS = [
            r"close", r"closing", r"psch", r"pscd", r"psca",
            r"_result$", r"fthg", r"ftag", r"^target", r"^label",
            r"f_prob_mkt", r"f_close", r"mkt_close",
        ]
        pattern_leaks = []
        for c in feature_cols:
            for pat in LEAKAGE_PATTERNS:
                import re
                if re.search(pat, c, re.IGNORECASE):
                    pattern_leaks.append(c)
                    break

        yf = y.astype(float)
        corr_leaks = []
        for c in X_num.columns:
            xv = X_num[c].dropna()
            yv = yf.loc[xv.index]
            if len(xv) < 10:
                continue
            try:
                r, _ = pearsonr(xv, yv)
                if abs(r) > 0.70:
                    corr_leaks.append({"feature": c, "correlation": round(r, 4)})
            except Exception:
                continue

        self.report["data_leakage"] = {
            "pattern_based": pattern_leaks,
            "high_target_correlation": corr_leaks,
            "total_suspicious": len(pattern_leaks) + len(corr_leaks),
        }

    # ── 9. Constantes / casi constantes ──────────────────────────────

    def _detect_constant_variables(self, X_num, feature_cols):
        const = []
        near_const = []
        for c in X_num.columns:
            if X_num[c].nunique() <= 1:
                const.append(c)
            elif X_num[c].std() < self.const_threshold:
                near_const.append(c)
        self.report["constant_variables"] = {
            "constant": const,
            "near_constant": near_const,
        }

    # ── 10. Variables desbalanceadas ─────────────────────────────────

    def _detect_imbalanced_variables(self, y):
        if self.target_type != "classification":
            return
        vc = y.value_counts(normalize=True)
        max_pct = vc.max()
        self.report["target_imbalance"] = {
            "max_class_pct": round(max_pct, 4),
            "is_imbalanced": max_pct > self.imbalance_threshold,
        }

    # ── 11. Categorías raras ─────────────────────────────────────────

    def _detect_rare_categories(self, X, feature_cols):
        rare = {}
        for c in X.columns:
            if X[c].dtype == "object" or pd.api.types.is_categorical_dtype(X[c]):
                vc = X[c].value_counts(normalize=True)
                rare_cats = vc[vc < self.rare_category_threshold].index.tolist()
                if rare_cats:
                    rare[c] = {
                        "n_rare": len(rare_cats),
                        "rare_freq": round(float(vc[rare_cats].sum()), 4),
                        "examples": rare_cats[:5],
                    }
        self.report["rare_categories"] = rare

    # ── 12. Estabilidad temporal ─────────────────────────────────────

    def _analyze_temporal_stability(self, X, X_num, feature_cols, time_col):
        dates = pd.to_datetime(X[time_col])
        periods = pd.qcut(dates.rank(method="first"), q=4, labels=["q1", "q2", "q3", "q4"])

        unstable = []
        for c in X_num.columns:
            means = X_num.groupby(periods)[c].mean()
            if means.std() > means.mean() * 0.5 and means.mean() > 0:
                unstable.append({
                    "feature": c,
                    "mean_cv": round(float(means.std() / (means.mean() + 1e-8)), 4),
                    "means": {str(k): round(float(v), 4) for k, v in means.items()},
                })

        self.report["temporal_stability"] = {
            "unstable_features": unstable,
        }

    # ── 13. PSI ──────────────────────────────────────────────────────

    def _analyze_psi(self, X, X_ref, feature_cols):
        def _psi(expected, actual, bins=10):
            eps = 1e-8
            expected = np.clip(expected, eps, 1 - eps)
            actual = np.clip(actual, eps, 1 - eps)
            return np.sum((actual - expected) * np.log(actual / expected))

        psi_results = []
        for c in feature_cols:
            if c not in X.columns or c not in X_ref.columns:
                continue
            if X[c].dtype not in [np.float64, np.float32, np.int64, np.int32]:
                continue
            try:
                combined = pd.concat([X[c], X_ref[c]])
                bins = np.linspace(combined.min(), combined.max(), 11)
                actual_hist = np.histogram(X[c].dropna(), bins=bins)[0] + 1
                expected_hist = np.histogram(X_ref[c].dropna(), bins=bins)[0] + 1
                actual_pct = actual_hist / actual_hist.sum()
                expected_pct = expected_hist / expected_hist.sum()
                psi_val = _psi(expected_pct, actual_pct)
                if psi_val > self.psi_threshold:
                    psi_results.append({"feature": c, "psi": round(float(psi_val), 4)})
            except Exception:
                continue

        self.report["psi"] = {
            "high_psi_features": psi_results,
            "threshold": self.psi_threshold,
        }

    # ── 14. Generación de nuevas features ────────────────────────────

    def _generate_derived_features(
        self, X: pd.DataFrame, feature_cols: list[str],
        y: Optional[pd.Series] = None,
    ) -> list[str]:
        new_feats = []

        Xnum = X[feature_cols].select_dtypes(include=[np.number])
        prefix = "f_agent_"

        for c1 in list(Xnum.columns)[:10]:
            for c2 in list(Xnum.columns)[:10]:
                if c1 >= c2:
                    continue
                name = f"{prefix}interact_{c1[2:]}_{c2[2:]}"
                if name not in X.columns:
                    try:
                        X[name] = Xnum[c1] * Xnum[c2]
                        new_feats.append(name)
                    except Exception:
                        logger.debug('silenced: edgebet/features/feature_agent.py:468')
                        pass

                name = f"{prefix}ratio_{c1[2:]}_{c2[2:]}"
                if name not in X.columns:
                    try:
                        denom = Xnum[c2].replace(0, np.nan)
                        X[name] = Xnum[c1] / denom
                        new_feats.append(name)
                    except Exception:
                        logger.debug('silenced: edgebet/features/feature_agent.py:478')
                        pass

        # Mean encoding de categorías si existen
        for c in X.columns:
            if X[c].dtype == "object" and y is not None:
                name = f"{prefix}mean_encode_{c}"
                if name not in X.columns:
                    try:
                        le = LabelEncoder()
                        X[name] = le.fit_transform(X[c].astype(str))
                        new_feats.append(name)
                    except Exception:
                        logger.debug('silenced: feature_agent:491')
                        pass

        self.report["derived_features"] = new_feats
        return new_feats

    # ── 15. Recomendaciones ──────────────────────────────────────────

    def _compute_recommendations(self, feature_cols):
        rec = {"eliminar": [], "fusionar": [], "crear": [], "alta_correlacion": [], "posible_leakage": []}

        # Eliminar: constantes
        const = self.report.get("constant_variables", {})
        rec["eliminar"].extend(const.get("constant", []))
        rec["eliminar"].extend(const.get("near_constant", []))

        # Eliminar: target leakage
        leak = self.report.get("data_leakage", {})
        rec["posible_leakage"].extend(leak.get("pattern_based", []))

        # Alta correlación
        inter = self.report.get("intercorrelation", {})
        for pair in inter.get("high_corr_pairs", []):
            rec["alta_correlacion"].append(f"{pair['var1']} / {pair['var2']} (r={pair['pearson']})")

        # Alta VIF
        vif = self.report.get("vif", {})
        for item in vif.get("high_vif", []):
            rec["eliminar"].append(f"{item['feature']} (VIF={item['vif']})")

        # Crear: nuevas features
        deriv = self.report.get("derived_features", [])
        rec["crear"].extend(deriv[:10])

        self.report["recommendations"] = rec

    # ── 16. Reporte ──────────────────────────────────────────────────

    def _save_report(self, league: str = ""):
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        suffix = f"_{league}" if league else ""
        path = REPORTS_DIR / f"feature_agent_report{suffix}.json"
        with open(path, "w") as f:
            json.dump(self.report, f, indent=2, default=str)
        logger.info("Feature agent report saved to %s", path)
        self._print_summary()

    def _print_summary(self):
        r = self.report
        logger.info(f"\n{'═' * 60}")
        logger.info(f"  FEATURE ENGINEERING AGENT — {r.get('league', 'general').upper()}")
        logger.info(f"{'═' * 60}")
        logger.info(f"  Features: {r.get('n_features_initial')} → {r.get('n_features_final')}")
        logger.info(f"  Muestras: {r.get('n_samples')}")
        logger.info("")

        leak = r.get("data_leakage", {})
        logger.info(f"  🔴 Posible leakage:  {leak.get('total_suspicious', 0)} features")
        if leak.get("pattern_based"):
            logger.info(f"       Patrones: {leak['pattern_based']}")

        const = r.get("constant_variables", {})
        logger.info(f"  ⚪ Constantes:        {len(const.get('constant', []))}")
        logger.info(f"  ⚪ Casi constantes:   {len(const.get('near_constant', []))}")

        inter = r.get("intercorrelation", {})
        logger.info(f"  🔵 Alta correlación:  {len(inter.get('high_corr_pairs', []))} pares")

        vif = r.get("vif", {})
        logger.info(f"  🟣 Alta VIF (>10):    {len(vif.get('high_vif', []))}")

        mi = r.get("mutual_information", {})
        if mi.get("top20"):
            logger.info(f"  🟢 Top MI features:   {[m['feature'] for m in mi['top20'][:5]]}")

        mod_imp = r.get("model_importance", {})
        if mod_imp.get("top20"):
            logger.info(f"  🟢 Top RF importance: {[m['feature'] for m in mod_imp['top20'][:5]]}")

        if mod_imp.get("zero_importance"):
            logger.info(f"  ⚪ Zero RF importance:{len(mod_imp['zero_importance'])} features")

        rare = r.get("rare_categories", {})
        logger.info(f"  🟡 Categorías raras:  {len(rare)} columnas")

        temporal = r.get("temporal_stability", {})
        logger.info(f"  🟡 Inestables temporales: {len(temporal.get('unstable_features', []))}")

        psi = r.get("psi", {})
        logger.info(f"  🟡 Alto PSI:          {len(psi.get('high_psi_features', []))}")

        deriv = r.get("derived_features", [])
        logger.info(f"  🟢 Nuevas features:   {len(deriv)} (mostradas en report)")

        logger.info(f"\n{'═' * 60}")
        recs = r.get("recommendations", {})
        for action, items in recs.items():
            if items:
                logger.info(f"  {action.upper()}: {items[:5]}{'...' if len(items) > 5 else ''}")
        logger.info(f"{'═' * 60}\n")

