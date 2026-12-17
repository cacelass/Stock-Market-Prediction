"""Descompone el EV estimado de cada apuesta en contribuciones por fuente.

Permite identificar qué partes del sistema (modelo base, forma reciente,
alineaciones, mercado) producen realmente valor y cuáles generan
oportunidades falsas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Any

@dataclass(frozen=True)
class EdgeComponent:
    """Componente de contribución al EV."""

    source: str  # "base_model", "recent_form", "lineup", "market_edge", etc.
    contribution: float  # contribución al EV (puede ser negativa)
    description: str


@dataclass(frozen=True)
class EdgeAttribution:
    """Descomposición del EV de una apuesta."""

    bet_id: str
    total_ev: float
    components: list[EdgeComponent]
    dominant_source: str  # fuente con mayor contribución absoluta
    is_false_positive: bool  # True si base_model < 0 pero total_ev > 0


@dataclass(frozen=True)
class AttributionReport:
    """Informe agregado de atribución."""

    n_bets: int
    total_ev: float
    by_source: dict[str, float]  # source → contribución total
    false_positive_rate: float
    top_source: str
    summary: str


def _opt_float(bet: dict[str, Any], key: str) -> float:
    val = bet.get(key, None)
    if val is None:
        return 0.0
    return float(val)


class EdgeAttributor:
    def __init__(self) -> None:
        pass

    def attribute(self, bet: dict[str, Any]) -> EdgeAttribution:
        bet_id = str(bet.get("bet_id", bet.get("id", "")))
        p_model = float(bet["p_model"])
        p_implied = float(bet["p_implied"])
        odds = float(bet["odds"])

        total_ev = p_model * odds - 1.0

        base_model = p_model - p_implied
        recent_form = _opt_float(bet, "recent_form_delta")
        lineup = _opt_float(bet, "lineup_delta")
        market_edge = _opt_float(bet, "market_edge")

        components = [
            EdgeComponent(
                source="base_model",
                contribution=base_model,
                description="Contribución del modelo base (p_model - p_implied).",
            ),
            EdgeComponent(
                source="recent_form",
                contribution=recent_form,
                description="Ajuste por forma reciente.",
            ),
            EdgeComponent(
                source="lineup",
                contribution=lineup,
                description="Ajuste por alineaciones.",
            ),
            EdgeComponent(
                source="market_edge",
                contribution=market_edge,
                description="Ventaja de mercado.",
            ),
        ]

        residual = total_ev - sum(c.contribution for c in components)
        components.append(
            EdgeComponent(
                source="residual",
                contribution=residual,
                description="Residuo no explicado por las fuentes anteriores.",
            )
        )

        dominant_source = max(components, key=lambda c: abs(c.contribution)).source

        is_false_positive = bool(base_model < 0 and total_ev > 0)

        return EdgeAttribution(
            bet_id=bet_id,
            total_ev=total_ev,
            components=components,
            dominant_source=dominant_source,
            is_false_positive=is_false_positive,
        )

    def batch_attribute(self, bets: list[dict[str, Any]]) -> list[EdgeAttribution]:
        return [self.attribute(bet) for bet in bets]

    def aggregate(self, attributions: list[EdgeAttribution]) -> AttributionReport:
        n_bets = len(attributions)
        total_ev = sum(a.total_ev for a in attributions)

        by_source: dict[str, float] = {}
        for attr in attributions:
            for comp in attr.components:
                by_source[comp.source] = by_source.get(comp.source, 0.0) + comp.contribution

        n_false = sum(1 for a in attributions if a.is_false_positive)
        false_positive_rate = (n_false / n_bets) if n_bets > 0 else 0.0

        if by_source:
            top_source = max(by_source, key=lambda s: by_source[s])
        else:
            top_source = ""

        summary = f"{n_bets} apuestas, EV total {total_ev:.4f}, fuente principal {top_source}, tasa de falsos positivos {false_positive_rate:.2%}."

        return AttributionReport(
            n_bets=n_bets,
            total_ev=total_ev,
            by_source=by_source,
            false_positive_rate=false_positive_rate,
            top_source=top_source,
            summary=summary,
        )

    def to_markdown(self, report: AttributionReport) -> str:
        lines = []
        lines.append("# Informe de atribución de edge")
        lines.append("")
        lines.append(f"- Apuestas: {report.n_bets}")
        lines.append(f"- EV total: {report.total_ev:.4f}")
        lines.append(f"- Tasa de falsos positivos: {report.false_positive_rate:.2%}")
        lines.append(f"- Fuente principal: {report.top_source}")
        lines.append("")
        lines.append("## Contribución por fuente")
        lines.append("")
        lines.append("| Fuente | Contribución total |")
        lines.append("|---|---:|")
        for source, contrib in report.by_source.items():
            lines.append(f"| {source} | {contrib:.4f} |")
        lines.append("")
        lines.append(report.summary)
        return "\n".join(lines)
