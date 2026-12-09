"""Registro centralizado de semillas para reproducibilidad (Gate 11)."""

from __future__ import annotations

import random

import numpy as np

_SEED_REGISTRY: dict[str, int] = {}


def get_seed(name: str, base_seed: int = 42) -> int:
    """Obtiene una seed determinística para un componente."""
    import hashlib

    h = hashlib.sha256(f"{base_seed}:{name}".encode()).hexdigest()
    seed = int(h[:8], 16)
    _SEED_REGISTRY[name] = seed
    return seed


def set_all_seeds(seed: int = 42) -> None:
    """Fija todas las semillas para reproducibilidad."""
    random.seed(seed)
    np.random.seed(seed)
    _SEED_REGISTRY.clear()
    _SEED_REGISTRY["_global"] = seed


def get_seed_registry() -> dict[str, int]:
    """Retorna copia del registro de semillas."""
    return dict(_SEED_REGISTRY)
