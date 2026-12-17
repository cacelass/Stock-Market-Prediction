"""Cartera multi-activo: asignación de capital y rebalanceo (TRADE-002).

Trabaja con el catálogo de config/tickers.yaml y con cantidades
fraccionarias de acciones: no se redondea a lotes reales (ver `rebalance`).

La asignación top-k por probabilidad (TopKAllocator) es el modo por defecto
cuando se pasan probabilidades; sin ellas el reparto es a pesos iguales.
"""

import pandas as pd
import yaml

from inversion.trading.topk_strategy import TopKAllocator
from inversion.utils import paths


def load_catalog() -> list[str]:
    """Tickers del catálogo (config/tickers.yaml), en orden."""
    cfg = paths.PROJECT_DIR / "config" / "tickers.yaml"
    with cfg.open(encoding="utf-8") as fh:
        return [str(t) for t in yaml.safe_load(fh).get("tickers", [])]


def equal_weights(tickers: list[str]) -> dict[str, float]:
    """Pesos iguales por ticker (suman 1)."""
    w = 1.0 / len(tickers)
    return {t.upper(): w for t in tickers}


def _topk_weights(
    probas: pd.DataFrame,
    tickers: list[str],
    k: int,
    rebalance: str,
) -> dict[str, float] | None:
    """Pesos top-k de la última fecha, o None si no hay k nombres usables.

    Restringe las probabilidades a `tickers` (si se dan) y respeta el
    calendario de rebalanceo del allocator: una fecha intermedia conserva la
    selección del último rebalanceo. Devuelve None si faltan nombres o si el
    allocator rechaza el frame (p. ej. NaN): el llamador cae a pesos iguales.
    """
    frame = pd.DataFrame(probas)
    frame.columns = [str(c).upper() for c in frame.columns]
    wanted = {t.upper() for t in tickers}
    frame = frame[[c for c in frame.columns if c in wanted]]
    if frame.empty or frame.shape[1] < k:
        return None
    try:
        latest = TopKAllocator(k=k, rebalance=rebalance).weights(frame).iloc[-1]
    except ValueError:
        return None
    selected = {str(t): float(w) for t, w in latest.items() if w > 0.0}
    return selected or None


def allocate_capital(
    capital: float,
    tickers: list[str] | None = None,
    weights: dict[str, float] | None = None,
    probas: pd.DataFrame | None = None,
    topk_k: int = 2,
    rebalance: str = "weekly",
    use_topk: bool = True,
) -> dict[str, float]:
    """Reparte capital entre los tickers del catálogo.

    Precedencia del reparto:

    1. `weights` explícitos (se normalizan).
    2. Top-k por probabilidad (por defecto): con `probas` (fechas x tickers,
       P(subida)) se usan los pesos de la última fila de
       `TopKAllocator(k=topk_k, rebalance=rebalance)` mapeados a `tickers`.
       Modo promovido por decisión del usuario
       (ver docs/research/promotion_decisions.md), con la salvedad del
       control aleatorio p=0.070.
    3. Pesos iguales: sin `probas`, con `use_topk=False`, o si el top-k no
       puede seleccionar `topk_k` nombres (menos tickers/columnas usables,
       k > tickers, probabilidades no finitas...) → mismo reparto que antes.

    Args:
        capital : capital total a repartir.
        tickers : lista de tickers; solo se usa si no se pasan `weights`.
            También restringe las columnas de `probas` consideradas.
        weights : pesos por ticker (no es necesario que sumen 1: se
            normalizan para que el capital asignado sume exactamente
            `capital`).
        probas : probabilidades P(subida) por fecha y ticker (la última fila
            es la última fecha conocida). Si falta o no es suficiente, pesos
            iguales.
        topk_k : número de nombres del top-k (2 por defecto, el brazo
            `top2_weekly` del experimento).
        rebalance : ``"weekly"`` o ``"daily"``, calendario del allocator.
        use_topk : desactiva el top-k (vuelve siempre a pesos iguales).

    Returns:
        {ticker: capital_asignado}. Con top-k solo aparecen los nombres
        seleccionados; el resto recibe 0 implícito.
    """
    if weights is None:
        names = tickers if tickers is not None else load_catalog()
        if probas is not None and use_topk:
            weights = _topk_weights(probas, names, topk_k, rebalance)
        if weights is None:
            weights = equal_weights(names)

    total = sum(weights.values())
    if total <= 0:
        raise ValueError("los pesos deben sumar un valor positivo")
    return {t.upper(): capital * (w / total) for t, w in weights.items()}


def rebalance(
    target_weights: dict[str, float],
    prices: dict[str, float],
    capital: float,
    current_shares: dict[str, float] | None = None,
) -> dict[str, float]:
    """Acciones objetivo por ticker para igualar los pesos.

    Simplificación: se trabaja con fracciones de acción (shares = peso *
    capital / precio); no se redondea a acciones enteras porque la cartera
    es en papel y no hay lotes reales.

    Args:
        target_weights : pesos objetivo por ticker.
        prices : precio actual por ticker.
        capital : capital total de la cartera.
        current_shares : tenencias actuales por ticker. Si se pasan, el
            resultado es el delta a operar (positivo = comprar, negativo =
            vender); si no, son las acciones objetivo a mantener.

    Returns:
        {ticker: acciones} — objetivo o delta según `current_shares`.
    """
    alloc = allocate_capital(capital, weights=target_weights)
    target = {t: alloc[t] / prices[t] for t in alloc}
    if current_shares is None:
        return target
    return {t: target[t] - current_shares.get(t, 0.0) for t in target}
