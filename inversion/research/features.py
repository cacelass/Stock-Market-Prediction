"""Research helpers: base de conocimiento evolutiva y evolución de features.

Extraído de ``edgebet/cli/agents.py`` (REFACTOR-003).
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from inversion.cli.base import (
    SCAN_LOG_PATH,
    _model_name_for_sectors,
    _normalize_team,
    _primary_sector,
    logger,
)
from typing import Any
class EvolvingKnowledgeBase:
    """
    RD-Agent inspired evolving knowledge base.
    Registra cada iteración de mejora: qué se probó, resultado, decisión.
    """

    def __init__(self, path: Path):
        self.path = path
        self.history: list[dict[str, Any]] = []
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                import json
                self.history = json.loads(self.path.read_text())
            except Exception:
                self.history = []

    def save(self) -> None:
        import json
        self.path.write_text(json.dumps(self.history, indent=2))

    def add_step(self, proposal: str, result: dict[str, Any], verdict: str) -> None:
        from datetime import datetime, timezone
        self.history.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "proposal": proposal,
            "result": result,
            "verdict": verdict,
        })
        self.save()

    def get_best(self, metric: str = "brier_delta") -> dict[str, Any]:
        best = None
        for step in self.history:
            r = step.get("result", {})
            val = r.get(metric, 999)
            if best is None or val < best.get(metric, 999):
                best = {**r, "proposal": step["proposal"], "verdict": step["verdict"]}
        return best or {}

    def summary(self) -> str:
        lines = [f"EvolvingKB: {len(self.history)} pasos"]
        for i, step in enumerate(self.history[-5:], 1):
            lines.append(f"  {i}. {step['proposal'][:60]} → {step['verdict']}")
        return "\n".join(lines)


class FeatureEvolver:
    """
    Estrategias de evolución de features (RD-Agent pattern).
    Propone, implementa, evalúa y decide si mantener o descartar.
    """

    STRATEGIES = [
        "drop_constant_features",
        "drop_high_vif",
        "merge_highly_correlated",
        "add_interaction_features",
        "add_rolling_ratios",
    ]

    def __init__(self, sector: str, kb: EvolvingKnowledgeBase):
        self.sector = sector
        self.kb = kb

    def propose(self) -> str:
        tried = {s["proposal"] for s in self.kb.history}
        for s in self.STRATEGIES:
            if s not in tried:
                return s
        return "retrain_with_best_params"

    def implement(self, strategy: str) -> dict[str, Any]:
        import json
        import subprocess
        from inversion.utils.paths import REPORTS_DIR

        if strategy == "drop_constant_features":
            report_path = REPORTS_DIR / "feature_agent" / f"feature_agent_report_{self.sector}.json"
            if report_path.exists():
                report = json.loads(report_path.read_text())
                const = report.get("constant_variables", {}).get("constant", [])
                return {"action": "add_to_exclusion", "features": const[:20], "n": len(const)}

        elif strategy == "merge_highly_correlated":
            report_path = REPORTS_DIR / "feature_agent" / f"feature_agent_report_{self.sector}.json"
            if report_path.exists():
                report = json.loads(report_path.read_text())
                pairs = report.get("intercorrelation", {}).get("high_corr_pairs", [])
                return {"action": "note_collinear", "pairs": pairs[:10], "n": len(pairs)}

        elif strategy == "retrain_with_best_params":
            result = subprocess.run(
                ["python", "tasks.py", "train", "--sectors", self.sector],
                capture_output=True, text=True, timeout=300,
            )
            return {"stdout": result.stdout[-200:], "returncode": result.returncode}

        return {"action": "skipped", "reason": "no data"}

    def evaluate(self, strategy: str, result: dict[str, Any]) -> tuple[str, str]:
        if result.get("returncode") == 0:
            return "kept", "entrenamiento exitoso"
        if result.get("action") == "add_to_exclusion" and result.get("n", 0) > 0:
            return "kept", f"{result['n']} features candidatas a excluir"
        if result.get("action") == "note_collinear":
            return "kept", f"{result['n']} pares colineales identificados"
        return "discarded", "sin impacto"

    def run(self) -> dict[str, Any]:
        proposal = self.propose()
        logger.info("🧪 [%s] Evolver propone: %s", self.sector, proposal)
        result = self.implement(proposal)
        verdict, note = self.evaluate(proposal, result)
        self.kb.add_step(proposal, result, verdict)
        logger.info("   → %s: %s", verdict, note)
        return {"proposal": proposal, "result": result, "verdict": verdict}


def task_auto_improve(
    sectors: str = "technology,healthcare,finance",
    force: bool = False,
    min_days_between_runs: int = 7,
) -> None:
    import json as _json_ai
    from datetime import datetime, timezone
    from inversion.utils.paths import REPORTS_DIR, MODELS_DIR

    _evolving_path = REPORTS_DIR / "evolving_kb.json"
    _log_path  = REPORTS_DIR / "auto_improve_log.json"

    kb = EvolvingKnowledgeBase(_evolving_path)

    if not force:
        _last_run = {}
        if _log_path.exists():
            with contextlib.suppress(Exception):
                _last_run = _json_ai.loads(_log_path.read_text())
        _last_ts   = _last_run.get("last_run", "2000-01-01T00:00")
        _last_date = datetime.fromisoformat(_last_ts)
        _days_since = (datetime.now(timezone.utc) - _last_date).days
        if _days_since < min_days_between_runs:
            logger.info("⏳ Auto-improve: solo pasaron %d días (mín. %d). Usa force=True para forzar.",
                        _days_since, min_days_between_runs)
            return

    import inversion.cli.audit as _audit_mod
    import inversion.cli.train as _train_mod

    logger.info("═══ AUTO-IMPROVE (Evolving) ═══")
    logger.info(kb.summary())

    sector_list = [item.strip() for item in sectors.split(",") if item.strip()]
    results = []

    for lg in sector_list:
        # Paso 1: Auditoría actual
        try:
            _audit_mod.task_audit(sectors=lg)
            results.append(f"✅ {lg}: audit OK")
        except Exception as e:
            results.append(f"❌ {lg}: audit falló ({e})")
            continue

        # Paso 2: Feature Evolver (solo cada 3+ iteraciones)
        _prev_evolutions = len([h for h in kb.history if lg in h.get("proposal", "")])
        if _prev_evolutions < 3:
            evolver = FeatureEvolver(lg, kb)
            evo_result = evolver.run()
            results.append(f"   {lg}: evolver → {evo_result['verdict']} ({evo_result['proposal']})")

        # Paso 3: Re-entrenamiento
        try:
            _train_mod.task_train(sectors=lg, fast=False)
            results.append(f"   {lg}: re-train OK")
        except Exception as e:
            results.append(f"   {lg}: re-train falló ({e})")

        # Paso 4: Post-audit
        try:
            _audit_mod.task_audit(sectors=lg)
            results.append(f"   {lg}: post-audit OK")
        except Exception as e:
            results.append(f"   {lg}: post-audit falló ({e})")

    # Actualizar edge_config.json con nuevos valores
    try:
        for lg in sector_list:
            _mn = _model_name_for_sectors(lg)
            _mp = MODELS_DIR / f"{_mn}_meta.json"
            if _mp.exists():
                meta = _json_ai.loads(_mp.read_text())
                bvm = meta.get("brier_vs_market", {})
                ec_path = REPORTS_DIR / "edge_config.json"
                if ec_path.exists():
                    ec = _json_ai.loads(ec_path.read_text())
                    if lg not in ec:
                        ec[lg] = {}
                    ec[lg]["brier_delta"] = bvm.get("delta_global", 0)
                    ec[lg]["brier_model"] = bvm.get("brier_model_global")
                    ec[lg]["brier_market"] = bvm.get("brier_market_global")
                    ec[lg]["model_beats_market"] = bvm.get("model_beats_market_global", False)
                    ec_path.write_text(_json_ai.dumps(ec, indent=2))
                    results.append(f"   {lg}: config actualizado (Δ={bvm.get('delta_global', 0):+.5f})")
    except Exception as e:
        logger.warning("Error actualizando edge_config: %s", e)

    _log_path.write_text(_json_ai.dumps({
        "last_run": datetime.now(timezone.utc).isoformat(),
        "results": results,
        "sectors": sector_list,
    }, indent=2))

    logger.info("✅ Auto-improve evolutivo completado")
    for r in results:
        logger.info("  %s", r)

    try:
        from inversion.notifications.telegram import send_message
        _msg = "🔄 <b>Auto-improve evolutivo</b>\n" + "\n".join(results)
        send_message(_msg)
    except Exception:
        logger.debug('silenced: edgebet/cli/agents.py:1783')
        pass


def task_auto_fix(
    sectors: str = "technology,healthcare,finance,laliga2,bundesliga,bundesliga2,premier,seriea,ligue1,championship",
    dry_run: bool = False,
) -> None:
    import json as _json_af
    from inversion.utils.paths import MODELS_DIR, REPORTS_DIR

    sector_list = [item.strip() for item in sectors.split(",") if item.strip()]
    logger.info("═══ AUTO-FIX %s ═══", "DRY-RUN" if dry_run else "EXECUTING")

    fixes = []

    # ── Fix 1: under-dispersion en meta.json ─────────────────────────────
    for lg in sector_list:
        _mn = _model_name_for_sectors(lg)
        _mp = MODELS_DIR / f"{_mn}_meta.json"
        if not _mp.exists():
            continue
        try:
            meta = _json_af.loads(_mp.read_text())
            dh = meta.get("cv_scores", {}).get("lambda_dispersion_home", {})
            da = meta.get("cv_scores", {}).get("lambda_dispersion_away", {})
            dh_app = meta.get("dispersion_factor_home", 1.0)
            da_app = meta.get("dispersion_factor_away", 1.0)
            dh_rec = dh.get("recommended_dispersion_factor", 1.0)
            da_rec = da.get("recommended_dispersion_factor", 1.0)

            if dh_rec > dh_app * 1.25 and dh_rec > 1.05:
                fixes.append(f"{lg}: dispersion_home {dh_app:.2f} -> {dh_rec:.2f}")
                if not dry_run:
                    meta["dispersion_factor_home"] = round(dh_rec, 2)
            if da_rec > da_app * 1.25 and da_rec > 1.05:
                fixes.append(f"{lg}: dispersion_away {da_app:.2f} -> {da_rec:.2f}")
                if not dry_run:
                    meta["dispersion_factor_away"] = round(da_rec, 2)

            if not dry_run and (fixes or True):
                _mp.write_text(_json_af.dumps(meta, indent=2, ensure_ascii=False))
        except Exception as e:
            logger.warning("auto-fix %s meta: %s", lg, e)

    # ── Fix 2: bad_zones.json vacío ──────────────────────────────────────
    _bz_path = REPORTS_DIR / "bad_zones.json"
    if not _bz_path.exists():
        fixes.append("bad_zones.json: creado vacío")
        if not dry_run:
            _bz_path.write_text(_json_af.dumps({}, indent=2))

    # ── Fix 3: edge_config.json faltante ─────────────────────────────────
    _ec_path = REPORTS_DIR / "edge_config.json"
    if not _ec_path.exists():
        fixes.append("edge_config.json: creado")
        if not dry_run:
            _ec_data = {
                "_betting_params": {"kelly_ev_fraction": 0.10, "max_stake_pct": 0.03},
                "_feature_params": {"ewma_alpha": 0.15, "ewma_alpha_fast": 0.30},
                "_risk_params": {"kgr_both_threshold": 0.005, "corr_stake_factor": 0.6},
                "_scoring_params": {"threshold_premium": 80, "threshold_valid": 60, "threshold_marginal": 40},
            }
            _ec_path.write_text(_json_af.dumps(_ec_data, indent=2))

    if not fixes:
        logger.info("✅ Sin correcciones necesarias.")
    else:
        for f in fixes:
            logger.info("  %s %s", "🔧" if not dry_run else "📋", f)
        if dry_run:
            logger.info("Ejecuta sin --dry-run para aplicar las correcciones.")
