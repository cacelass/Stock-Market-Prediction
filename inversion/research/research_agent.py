"""Research Agent — detección de errores y propuestas experimentales (RESEARCH-002).

Monitorea los errores del modelo, detecta patrones de fallo y propone
experimentos concretos. No modifica código ni configuración de producción;
solo genera un informe Markdown con hipótesis y evidencias.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

# ── Aliases de claves en las predicciones ──────────────────────────────────────

_ACTUAL_KEYS = (
    "actual", "actual_outcome", "outcome", "result", "y_true", "true",
    "target", "real", "label", "ground_truth", "observed", "ftr",
)
_PREDICTED_KEYS = (
    "predicted", "prediction", "pred", "y_pred", "model_prediction",
    "forecast", "pick", "predicted_outcome", "model_pick", "pred_outcome",
)
_ODDS_KEYS = ("odds", "odd", "market_odds", "price", "decimal_odds", "bet_odds", "odds_taken")
_SECTOR_KEYS = ("sector", "sector_col", "comp", "tournament", "division", "liga")
_DATE_KEYS = ("date", "match_date", "datetime", "timestamp", "time", "matchday_date")
_MONTH_KEYS = ("month", "month_of_year", "mes")
_PROB_KEYS = ("probs", "probabilities", "proba", "probability", "p")

_HOME_TOKENS = {"h", "home", "1", "home win", "hw", "casa", "local"}
_DRAW_TOKENS = {"d", "draw", "x", "tie", "empate", "e"}
_AWAY_TOKENS = {"a", "away", "2", "away win", "aw", "visita", "visitante"}


def _get(d: dict[str, Any], *keys: str) -> Any:
    for k in keys:
        if k in d and d.get(k) is not None:
            return d[k]
    lowered = {str(k).lower(): v for k, v in d.items()}
    for k in keys:
        lk = k.lower()
        if lk in lowered and lowered[lk] is not None:
            return lowered[lk]
    return None


def _canonical_outcome(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        iv = int(value)
        if iv in (0, 1, 2):
            return ("home", "draw", "away")[iv]
        return None
    s = str(value).strip().lower()
    if s in _HOME_TOKENS:
        return "home"
    if s in _DRAW_TOKENS:
        return "draw"
    if s in _AWAY_TOKENS:
        return "away"
    if s.startswith("h"):
        return "home"
    if s.startswith("d") or s.startswith("x"):
        return "draw"
    if s.startswith("a"):
        return "away"
    return None


def _to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extract_month(pred: dict[str, Any]) -> Optional[int]:
    m = _get(pred, *_MONTH_KEYS)
    if m is not None:
        try:
            mi = int(m)
            if 1 <= mi <= 12:
                return mi
        except (TypeError, ValueError):
            s = str(m).strip()
            if s.isdigit():
                mi = int(s)
                if 1 <= mi <= 12:
                    return mi
    d = _get(pred, *_DATE_KEYS)
    if d is None:
        return None
    s = str(d).strip()
    if "T" in s:
        s = s.split("T")[0]
    if " " in s:
        s = s.split(" ")[0]
    if "-" in s:
        parts = s.split("-")
        if len(parts) >= 2 and parts[1].isdigit():
            mi = int(parts[1])
            if 1 <= mi <= 12:
                return mi
    try:
        if hasattr(d, "month"):
            mi = int(d.month)
            if 1 <= mi <= 12:
                return mi
    except Exception:
        import logging
        logging.getLogger(__name__).debug('silenced: edgebet/research/research_agent.py:117')
        pass
    return None


def _extract_odds(pred: dict[str, Any], predicted_canonical: Optional[str]) -> Optional[float]:
    o = _get(pred, *_ODDS_KEYS)
    if o is not None:
        f = _to_float(o)
        if f is not None and f > 0:
            return f
    if predicted_canonical == "home":
        f = _to_float(_get(pred, "home_odds", "odds_home", "homeOdd"))
        if f is not None and f > 0:
            return f
    if predicted_canonical == "away":
        f = _to_float(_get(pred, "away_odds", "odds_away", "awayOdd"))
        if f is not None and f > 0:
            return f
    if predicted_canonical == "draw":
        f = _to_float(_get(pred, "draw_odds", "odds_draw", "drawOdd"))
        if f is not None and f > 0:
            return f
    return None


def _extract_predicted(pred: dict[str, Any]) -> tuple[Any, Optional[str]]:
    p = _get(pred, *_PREDICTED_KEYS)
    if p is not None:
        return p, _canonical_outcome(p)
    probs = _get(pred, *_PROB_KEYS)
    if isinstance(probs, (list, tuple)) and len(probs) == 3:
        try:
            idx = int(max(range(3), key=lambda i: float(probs[i])))
            return idx, ("home", "draw", "away")[idx]
        except Exception:
            import logging
            logging.getLogger(__name__).debug('silenced: edgebet/research/research_agent.py:153')
            pass
    ph = _to_float(_get(pred, "prob_home", "p_home", "p_h"))
    pd_ = _to_float(_get(pred, "prob_draw", "p_draw", "p_d"))
    pa = _to_float(_get(pred, "prob_away", "p_away", "p_a"))
    if ph is not None and pd_ is not None and pa is not None:
        vals = [ph, pd_, pa]
        idx = int(max(range(3), key=lambda i: vals[i]))
        return idx, ("home", "draw", "away")[idx]
    return None, None


@dataclass(frozen=True)
class ErrorPattern:
    pattern_id: str
    description: str
    scenario: str
    n_errors: int
    error_rate: float
    baseline_error_rate: float
    lift: float
    evidence: dict[str, Any]


@dataclass(frozen=True)
class Hypothesis:
    hypothesis_id: str
    title: str
    description: str
    evidence: ErrorPattern
    suggested_experiment: str
    priority: str
    metric_to_track: str


@dataclass(frozen=True)
class ResearchReport:
    generated_at: str
    n_patterns: int
    n_hypotheses: int
    hypotheses: list[Hypothesis]
    summary: str


class ResearchAgent:
    def __init__(self, min_samples: int = 30, min_lift: float = 1.5) -> None:
        self.min_samples = int(min_samples) if min_samples is not None else 0
        self.min_lift = float(min_lift)

    def _enrich(self, predictions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for raw in predictions or []:
            p = dict(raw) if isinstance(raw, dict) else {}
            actual_raw = _get(p, *_ACTUAL_KEYS)
            actual_canonical = _canonical_outcome(actual_raw)
            predicted_raw, predicted_canonical = _extract_predicted(p)
            if actual_canonical is not None and predicted_canonical is not None:
                is_error = bool(actual_canonical != predicted_canonical)
            else:
                a = "" if actual_raw is None else str(actual_raw).strip().lower()
                pr = "" if predicted_raw is None else str(predicted_raw).strip().lower()
                is_error = a != pr
            odds = _extract_odds(p, predicted_canonical)
            sector = _get(p, *_SECTOR_KEYS)
            sector = None if sector is None else str(sector)
            month = _extract_month(p)
            out.append(
                {
                    "_raw": p,
                    "actual_raw": actual_raw,
                    "actual_canonical": actual_canonical,
                    "predicted_raw": predicted_raw,
                    "predicted_canonical": predicted_canonical,
                    "error": is_error,
                    "odds": odds,
                    "sector": sector,
                    "month": month,
                }
            )
        return out

    def _odds_bucket(self, odds: Optional[float]) -> Optional[str]:
        if odds is None:
            return None
        if odds < 1.5:
            return "favorite"
        if odds > 3.0:
            return "underdog"
        return "neutral"

    def _result_label(self, actual_canonical: Optional[str], actual_raw: Any) -> str:
        if actual_canonical is not None:
            return actual_canonical
        if actual_raw is None:
            return "unknown"
        return str(actual_raw).strip().lower()

    def _make_pattern(
        self,
        scenario: str,
        group: list[dict[str, Any]],
        baseline: float,
        description: str,
        evidence_extra: Optional[dict[str, Any]] = None,
    ) -> Optional[ErrorPattern]:
        n = len(group)
        if n < self.min_samples:
            return None
        n_err = sum(1 for e in group if e["error"])
        er = n_err / n if n else 0.0
        if er <= baseline:
            return None
        if baseline > 0:
            lift = er / baseline
        else:
            lift = float("inf") if er > 0 else 0.0
        if lift <= 1.0:
            return None
        evidence = {
            "n": n,
            "n_errors": n_err,
            "error_rate": er,
            "baseline_error_rate": baseline,
        }
        if evidence_extra:
            evidence.update(evidence_extra)
        return ErrorPattern(
            pattern_id=scenario,
            description=description,
            scenario=scenario,
            n_errors=n_err,
            error_rate=float(er),
            baseline_error_rate=float(baseline),
            lift=float(lift) if lift != float("inf") else float("inf"),
            evidence=evidence,
        )

    def detect_error_patterns(self, predictions: list[dict[str, Any]]) -> list[ErrorPattern]:
        enriched = self._enrich(predictions or [])
        n_total = len(enriched)
        if n_total == 0:
            return []
        baseline = sum(1 for e in enriched if e["error"]) / n_total

        patterns: list[ErrorPattern] = []

        by_sector: dict[str, list[dict[str, Any]]] = {}
        for e in enriched:
            if e["sector"]:
                by_sector.setdefault(e["sector"], []).append(e)
        for sector, grp in by_sector.items():
            pat = self._make_pattern(
                scenario=f"sector:{sector}",
                group=grp,
                baseline=baseline,
                description=f"Mayor tasa de error en la sector {sector}.",
                evidence_extra={"sector": sector},
            )
            if pat is not None:
                patterns.append(pat)

        by_odds: dict[str, list[dict[str, Any]]] = {}
        for e in enriched:
            bucket = self._odds_bucket(e["odds"])
            if bucket is not None:
                by_odds.setdefault(bucket, []).append(e)
        for bucket, grp in by_odds.items():
            labels = {
                "favorite": "favorito (odds < 1.5)",
                "underdog": "underdog (odds > 3.0)",
                "neutral": "neutral (1.5 <= odds <= 3.0)",
            }
            pat = self._make_pattern(
                scenario=f"odds:{bucket}",
                group=grp,
                baseline=baseline,
                description=f"Mayor tasa de error en escenario {labels[bucket]}.",
                evidence_extra={"odds_bucket": bucket},
            )
            if pat is not None:
                patterns.append(pat)

        by_result: dict[str, list[dict[str, Any]]] = {}
        for e in enriched:
            label = self._result_label(e["actual_canonical"], e["actual_raw"])
            by_result.setdefault(label, []).append(e)
        for label, grp in by_result.items():
            pat = self._make_pattern(
                scenario=f"result:{label}",
                group=grp,
                baseline=baseline,
                description=f"Mayor tasa de error cuando el resultado real es {label}.",
                evidence_extra={"result": label},
            )
            if pat is not None:
                patterns.append(pat)

        by_month: dict[int, list[dict[str, Any]]] = {}
        for e in enriched:
            if e["month"] is not None:
                by_month.setdefault(e["month"], []).append(e)
        for month, grp in by_month.items():
            pat = self._make_pattern(
                scenario=f"month:{month}",
                group=grp,
                baseline=baseline,
                description=f"Mayor tasa de error en el mes {month}.",
                evidence_extra={"month": month},
            )
            if pat is not None:
                patterns.append(pat)

        seen: set[str] = set()
        unique: list[ErrorPattern] = []
        for pat in patterns:
            if pat.scenario in seen:
                continue
            seen.add(pat.scenario)
            unique.append(pat)
        return unique

    def generate_hypotheses(self, patterns: list[ErrorPattern]) -> list[Hypothesis]:
        hyps: list[Hypothesis] = []
        idx = 0
        for pat in patterns or []:
            if pat.lift != float("inf") and not (pat.lift > self.min_lift):
                continue
            idx += 1
            if pat.lift == float("inf") or pat.lift >= 2 * self.min_lift:
                priority = "high"
            elif pat.lift >= self.min_lift:
                priority = "medium"
            else:
                priority = "low"

            metric = "error_rate"
            title = f"High error rate in scenario '{pat.scenario}'"
            if pat.lift == float("inf"):
                lift_str = "inf"
            else:
                lift_str = f"{pat.lift:.2f}"
            description = (
                f"El modelo falla más de lo esperado en el escenario "
                f"'{pat.scenario}' (error_rate={pat.error_rate:.3f} vs "
                f"baseline={pat.baseline_error_rate:.3f}, lift={lift_str})."
            )
            suggested = (
                f"Analizar features y datos del escenario '{pat.scenario}': "
                f"añadir variables específicas, reentrenar y medir {metric} "
                f"(objetivo: reducir por debajo de {pat.baseline_error_rate:.3f})."
            )
            hyps.append(
                Hypothesis(
                    hypothesis_id=f"H-{idx:03d}",
                    title=title,
                    description=description,
                    evidence=pat,
                    suggested_experiment=suggested,
                    priority=priority,
                    metric_to_track=metric,
                )
            )
        return hyps

    def run(self, predictions: list[dict[str, Any]]) -> ResearchReport:
        patterns = self.detect_error_patterns(predictions)
        hypotheses = self.generate_hypotheses(patterns)
        summary = (
            f"Detectados {len(patterns)} patrones de error y "
            f"{len(hypotheses)} hipótesis (min_lift={self.min_lift})."
        )
        return ResearchReport(
            generated_at=datetime.now().isoformat(),
            n_patterns=len(patterns),
            n_hypotheses=len(hypotheses),
            hypotheses=hypotheses,
            summary=summary,
        )

    def to_markdown(self, report: ResearchReport) -> str:
        lines: list[str] = []
        lines.append("# Research Report — Detección de errores del modelo")
        lines.append("")
        lines.append(f"**Generado:** {report.generated_at}")
        lines.append("")
        lines.append("## Summary / Resumen")
        lines.append("")
        lines.append(report.summary)
        lines.append("")
        lines.append(
            f"Patrones detectados: {report.n_patterns} · "
            f"Hipótesis: {report.n_hypotheses}"
        )
        lines.append("")
        lines.append("## Hypotheses (Hipótesis)")
        lines.append("")
        if not report.hypotheses:
            lines.append("_No se detectaron hipótesis._")
            lines.append("")
        for i, h in enumerate(report.hypotheses, start=1):
            p = h.evidence
            lines.append(f"### {i}. {h.title}")
            lines.append("")
            lines.append(h.description)
            lines.append("")
            lines.append(f"- **Scenario / Escenario:** {p.scenario}")
            lines.append(f"- **n_errors:** {p.n_errors}")
            lines.append(f"- **error_rate:** {p.error_rate:.4f}")
            lines.append(f"- **baseline_error_rate:** {p.baseline_error_rate:.4f}")
            if p.lift == float("inf"):
                lines.append("- **lift:** inf")
            else:
                lines.append(f"- **lift:** {p.lift:.4f}")
            lines.append(f"- **priority:** {h.priority}")
            lines.append(f"- **metric_to_track:** {h.metric_to_track}")
            lines.append("")
            lines.append("**Evidence / Evidencia:**")
            lines.append("")
            lines.append(f"```json\n{p.evidence}\n```")
            lines.append("")
            lines.append("**Suggested experiment / Experimento sugerido:**")
            lines.append("")
            lines.append(h.suggested_experiment)
            lines.append("")
        return "\n".join(lines)

    def save_report(self, report: ResearchReport, path: str) -> str:
        content = self.to_markdown(report)
        parent = os.path.dirname(os.path.abspath(path))
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return str(path)
