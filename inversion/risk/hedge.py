"""
hedge.py — LIT-004: hedging / early-exit como control de riesgo del bankroll.

Modelo de referencia: Axén & Cortis (2020), "Hedging on Betting Markets",
Risks 8(3):88 (DOI 10.3390/risks8030088).

El paper modela el hedging in-play: se toma un back a cuota α_i y se cierra con
una lay a cuota β'_i, obteniendo un retorno garantizado α_i/β'_i − 1 (positivo
si β'_i < α_i). Sin opción lay (bookmakers), el cierre se replica con Dutching:
  lock = (α − 1) − α / C_other,   C_other = cuota de back del lado contrario.

ESTADO DE LA COBERTURA (explorer-LIT-004, verificado 2026-09-12):
  NO hay snapshots in-play en la infraestructura. reports/odds_history/*.jsonl
  son 100% pre-match (task_grab_odds_history filtra hours_to_kickoff < 0 en
  edgebet/cli/agents.py:1880; _collapse_ah_snapshot siempre devuelve None porque
  OddsProvider.fetch_events pide solo h2h). Los datos AH (FDCO) solo traen
  apertura + cierre: nada intermedio.

Por tanto este módulo implementa el análogo PRE-MATCH del hedge del paper:
la única salida posterior a la apertura disponible y ejecutable es la cuota de
CIERRE (AvgCAHH/AvgCAHA). La decisión de salida usa SOLO información disponible
al cierre (pre-kickoff), cero leakage temporal: la selección de lado usa cuotas
de apertura, la decisión de salida usa cuotas de cierre y la evaluación del
dinero no cerrado usa el resultado real (igual que el status quo).

`hedge_decision(fila_senal, ctx)` es la función de regla explícita que pide la
AC-2 de LIT-004 ("salir si X") operando sobre el cierre pre-match, documentando
que no hay cobertura in-play real donde ejecutarla en vivo.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Any, TypeGuard
# Modos de replicación del cierre del paper:
#   "dutch" → salir respaldando al lado contrario a su cuota de cierre real
#             (back price transaccionable). lock = (α−1) − α/C_other.
#   "lay"   → salir a la cuota de cierre del propio lado (modelo del paper;
#             requiere exchange/cash-out a la cuota de back del propio lado).
#             lock = α/β' − 1. En un mercado 2-way consistente ambas fórmulas
#             coinciden.
HedgeMode = Literal["dutch", "lay"]

# Formas del trigger de salida ("salir si X"):
#   "lock"  → salir si el retorno garantizado bloqueable > min_lock (default 0).
#   "paper" → salir si se cumple la condición con comisión del paper:
#             (α − 1)/(β' − 1) > 1/(1 − τ)²  (axén-cortis 2020, ec. del paper).
TriggerStyle = Literal["lock", "paper"]


@dataclass
class HedgeContext:
    """Contexto de decisión de hedge.

    Attributes:
        mode: "dutch" (por defecto) o "lay" — ver HedgeMode.
        commission: comisión por apuesta τ (0.0 = sin comisión; solo usada con
            trigger="paper").
        min_lock: umbral mínimo del retorno garantizado para salir (default 0.0).
            Con trigger="lock", salir si lock > min_lock.
        fraction: fracción de la posición a cerrar (default 1.0 = salida total).
        trigger: estilo del trigger ("lock" o "paper").
    """
    mode: HedgeMode = "dutch"
    commission: float = 0.0
    min_lock: float = 0.0
    fraction: float = 1.0
    trigger: TriggerStyle = "lock"


@dataclass
class HedgeDecision:
    """Decisión de hedge para una señal (una apuesta AH).

    Attributes:
        exit: True si la regla dispara la salida.
        fraction: fracción de la posición que se cierra (0..1).
        lock_return: retorno garantizado por unidad de stake en la fracción
            cerrada (neto, p.ej. 0.05 = +5%). NaN si no hay salida.
        mode: modo de replicación usado.
        reason: texto corto (trigger, lock, umbral) para auditoría.
    """
    exit: bool
    fraction: float = 0.0
    lock_return: float = float("nan")
    mode: HedgeMode = "dutch"
    reason: str = ""


def dutch_exit_lock(alpha_entry: float, other_side_close: float) -> float:
    """Retorno garantizado de salir por Dutching desde un back a α.

    Entrada: back al lado S a cuota α. Salida: back al lado contrario a su
    cuota de cierre C_other, con stake s = α / C_other. El resultado neto es
    constante gane quien gane:

        lock = (α − 1) − α / C_other

    Positivo si C_other > α / (α − 1) (el mercado ha movido el precio del lado
    contrario hacia arriba = nuestro lado es más probable al cierre).
    Es la fórmula del paper para el caso sin lay (Dutching sobre el otro
    outcome).

    Args:
        alpha_entry: cuota de entrada del back (α > 1).
        other_side_close: cuota de cierre del lado contrario (C_other > 1).

    Returns:
        float — retorno garantizado por unidad apostada en la posición original.

    Raises:
        ValueError: si alguna cuota <= 1.
    """
    if alpha_entry <= 1.0 or other_side_close <= 1.0:
        raise ValueError(
            f"Cuotas deben ser > 1: alpha_entry={alpha_entry}, "
            f"other_side_close={other_side_close}"
        )
    return (alpha_entry - 1.0) - alpha_entry / other_side_close


def lay_exit_lock(alpha_entry: float, own_side_close: float) -> float:
    """Retorno garantizado de cerrar con lay a la cuota de cierre del propio lado.

    Modelo del paper: back a α, lay a β' → retorno garantizado α/β' − 1,
    positivo si β' < α. Con comisión τ por apuesta, el paper exige
    (α − 1)/(β' − 1) > 1/(1 − τ)² — ver `paper_trigger`.

    Args:
        alpha_entry: cuota de entrada del back (α > 1).
        own_side_close: cuota de cierre del propio lado (β' > 1).

    Returns:
        float — retorno garantizado por unidad apostada.

    Raises:
        ValueError: si alguna cuota <= 1.
    """
    if alpha_entry <= 1.0 or own_side_close <= 1.0:
        raise ValueError(
            f"Cuotas deben ser > 1: alpha_entry={alpha_entry}, "
            f"own_side_close={own_side_close}"
        )
    return alpha_entry / own_side_close - 1.0


def lock_return(row: dict[str, Any], ctx: HedgeContext) -> float:
    """Retorno garantizado bloqueable para una fila y contexto.

    Args:
        row: dict con claves según ctx.mode:
            "dutch": {"odds_entry": float, "odds_close_other": float}
            "lay":   {"odds_entry": float, "odds_close_own": float}
        ctx: contexto de hedge.

    Returns:
        float — lock (NaN si faltan cuotas).
    """
    alpha = row.get("odds_entry")
    if alpha is None or not _finite_gt1(alpha):
        return float("nan")
    if ctx.mode == "dutch":
        c_other = row.get("odds_close_other")
        if not _finite_gt1(c_other):
            return float("nan")
        return dutch_exit_lock(float(alpha), float(c_other))
    # modo "lay"
    c_own = row.get("odds_close_own")
    if not _finite_gt1(c_own):
        return float("nan")
    return lay_exit_lock(float(alpha), float(c_own))


def paper_trigger(alpha_entry: float, exit_odds: float, commission: float) -> bool:
    """Trigger del paper con comisión por apuesta: (α−1)/(β'−1) > 1/(1−τ)².

    Con τ=0 la condición es α > β'  (cuota de salida menor que la de entrada).

    Args:
        alpha_entry: cuota de entrada del back.
        exit_odds: cuota de cierre usada como β' (propio lado en modo lay;
            derivada del lado contrario en modo dutch).
        commission: fracción de comisión τ en [0, 1).

    Returns:
        bool — True si el trigger del paper dispara.
    """
    if alpha_entry <= 1.0 or exit_odds <= 1.0:
        return False
    if not (0.0 <= commission < 1.0):
        raise ValueError("commission debe estar en [0, 1)")
    threshold = 1.0 / (1.0 - commission) ** 2
    return (alpha_entry - 1.0) / (exit_odds - 1.0) > threshold


def hedge_decision(fila_senal: dict[str, Any], ctx: HedgeContext | None = None) -> HedgeDecision:
    """Regla de salida explícita ("salir si X") para una señal AH.

    LIT-004 AC-2. Ejecuta la regla del paper (Axén & Cortis 2020) sobre el
    ÚNICO snapshot posterior a la apertura disponible: la cuota de cierre
    pre-match. NO usa el resultado del partido: la decisión es función solo de
    cuotas de apertura y cierre (disponibles antes del kickoff). La evaluación
    del dinero no cerrado se hace después, con el resultado real (igual que el
    status quo sin hedge).

    Reglas:
      - trigger="lock" (default): salir si lock_return > ctx.min_lock.
      - trigger="paper": salir si (α−1)/(β'−1) > 1/(1−ctx.commission)², usando
        β' = cuota de cierre del propio lado (modo lay) o la derivada del lado
        contrario (modo dutch: β' = C_other/(C_other−1)).
      - Si faltan cuotas de cierre → no hay salida posible (exit=False).

    Args:
        fila_senal: dict con al menos:
            "odds_entry": cuota de apertura del lado apostado (α).
            "odds_close_own": cuota de cierre del lado apostado (β').
            "odds_close_other": cuota de cierre del lado contrario.
            El lazo del backtest añade estas claves; un dict de señal del scan
            puede pasarse con un adaptador que resuelva el lado.
        ctx: contexto (HedgeContext). Default: modo dutch, min_lock=0, fracción 1.

    Returns:
        HedgeDecision con exit, fraction, lock_return y reason.

    Raises:
        ValueError: si falta odds_entry o ctx inválido.
    """
    ctx = ctx or HedgeContext()
    if ctx.fraction < 0.0 or ctx.fraction > 1.0:
        raise ValueError(f"fraction debe estar en [0, 1]: {ctx.fraction}")
    if not (0.0 <= ctx.commission < 1.0):
        raise ValueError(f"commission debe estar en [0, 1): {ctx.commission}")

    alpha = fila_senal.get("odds_entry")
    if not _finite_gt1(alpha):
        raise ValueError(f"odds_entry inválida: {alpha} (debe ser > 1)")

    lock = lock_return(fila_senal, ctx)
    if not _finite(lock):
        return HedgeDecision(
            exit=False, fraction=0.0, lock_return=float("nan"),
            mode=ctx.mode, reason="sin cuota de cierre para ejecutar la salida",
        )

    if ctx.trigger == "paper":
        if ctx.mode == "dutch":
            beta = _beta_implied(fila_senal.get("odds_close_other"))
        else:
            beta = fila_senal.get("odds_close_own")
        if not _finite_gt1(beta):
            return HedgeDecision(
                exit=False, fraction=0.0, lock_return=lock,
                mode=ctx.mode, reason="sin cuota de cierre para evaluar trigger",
            )
        fired = paper_trigger(float(alpha), float(beta), ctx.commission)
        reason = f"paper τ={ctx.commission:.2f} (α−1)/(β'−1)=" \
                 f"{(float(alpha)-1)/(float(beta)-1):.3f} > " \
                 f"1/(1−τ)^2={1/(1-ctx.commission)**2:.3f}"
    else:
        fired = bool(lock > ctx.min_lock)
        reason = (
            f"lock={lock:+.4f} > min_lock={ctx.min_lock:+.4f}"
            if fired else
            f"lock={lock:+.4f} <= min_lock={ctx.min_lock:+.4f}"
        )

    if fired:
        return HedgeDecision(
            exit=True, fraction=ctx.fraction, lock_return=lock,
            mode=ctx.mode, reason=reason,
        )
    return HedgeDecision(
        exit=False, fraction=0.0, lock_return=lock,
        mode=ctx.mode, reason=reason,
    )


def apply_hedge_pnl(decision: HedgeDecision, full_settle_return: float) -> float:
    """P&L neto por unidad de stake tras aplicar la decisión de hedge.

    Args:
        decision: decisión de hedge (fraction y lock_return).
        full_settle_return: retorno neto por unidad si la posición se mantiene
            hasta liquidación (p.ej. 0.5 = +50%, -1.0 = pérdida total).

    Returns:
        float — retorno neto por unidad: la fracción cerrada cobra el lock
        garantizado; el resto queda expuesto al resultado real.
    """
    if decision.exit:
        return decision.fraction * decision.lock_return + \
            (1.0 - decision.fraction) * full_settle_return
    return full_settle_return


def _finite(x: float) -> bool:
    import math
    return isinstance(x, (int, float)) and math.isfinite(float(x))


def _finite_gt1(x: object) -> TypeGuard[int | float]:
    import math
    if isinstance(x, bool):
        return False
    return isinstance(x, (int, float)) and math.isfinite(float(x)) and float(x) > 1.0


def _beta_implied(c_other: object) -> float | None:
    """Cuota de lay del propio lado derivada del back del lado contrario.

    En un mercado 2-way consistente, back del contrario a C implica un lay del
    propio lado a β' = C/(C−1). Devuelve None si C <= 1.
    """
    if not _finite_gt1(c_other):
        return None
    c = float(c_other)
    return c / (c - 1.0)


__all__ = [
    "HedgeContext",
    "HedgeDecision",
    "apply_hedge_pnl",
    "dutch_exit_lock",
    "hedge_decision",
    "lay_exit_lock",
    "lock_return",
    "paper_trigger",
]
