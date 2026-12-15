"""Destilación de una política RL a un árbol de decisión compacto.

Adaptado de Vyetrenko & Xu (arXiv:1906.02312v2), recortado a este
componente: ajusta un ``DecisionTreeClassifier`` somero de sklearn sobre
las acciones que la política educativa de ``inversion/rl/`` toma en un
conjunto de estados visitados, para poder inspeccionar/resumir la
política como reglas legibles. Sin simulador LOB ni ejecución: alcance
experimental, fuera del pipeline de producción.

Una política puede ser:
- un callable ``estado -> acción``,
- un agente con ``act(estado, greedy=True)`` (p. ej. ``DQNAgent``), o
- un objeto con ``q_values(estado)`` (se toma ``argmax``).
"""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text

__all__ = [
    "collect_policy_actions",
    "distill_policy",
    "fit_policy_tree",
    "tree_to_text",
]


def _validate_tree_params(max_depth: int | None, min_samples_split: int, random_state: int | None) -> None:
    if max_depth is not None and (isinstance(max_depth, bool) or not isinstance(max_depth, (int, np.integer)) or max_depth < 1):
        raise ValueError("max_depth debe ser None o un entero >= 1")
    if isinstance(min_samples_split, bool) or not isinstance(min_samples_split, (int, np.integer)) or min_samples_split < 2:
        raise ValueError("min_samples_split debe ser un entero >= 2")
    if random_state is not None and (isinstance(random_state, bool) or not isinstance(random_state, (int, np.integer)) or random_state < 0):
        raise ValueError("random_state debe ser None o un entero >= 0")


def _as_state_matrix(states: np.ndarray | list[list[float]]) -> np.ndarray:
    try:
        arr = np.asarray(states, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("states debe ser numérico") from exc
    if arr.ndim != 2:
        raise ValueError("states debe ser una matriz 2D (n_samples, n_features)")
    if arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError("states no puede estar vacío")
    if not np.all(np.isfinite(arr)):
        raise ValueError("states debe ser finito")
    return arr


def _as_action_vector(actions: np.ndarray | list[int], n_samples: int) -> np.ndarray:
    arr = np.asarray(actions).ravel()
    if arr.size != n_samples:
        raise ValueError(f"actions tiene {arr.size} elementos y states {n_samples} muestras")
    if arr.dtype.kind == "f":
        if not np.all(np.isfinite(arr)) or not np.all(arr == np.round(arr)):
            raise ValueError("actions debe contener enteros")
    elif arr.dtype.kind not in "iub":
        raise ValueError("actions debe contener enteros")
    arr = arr.astype(int)
    if np.any(arr < 0):
        raise ValueError("actions debe ser >= 0")
    return arr


def _checked_action(value: Any) -> int:
    try:
        arr = np.asarray(value, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("la política debe devolver acciones enteras") from exc
    if arr.ndim != 0 or not np.isfinite(float(arr)) or float(arr) != int(float(arr)):
        raise ValueError("la política debe devolver acciones enteras")
    action = int(float(arr))
    if action < 0:
        raise ValueError("las acciones deben ser >= 0")
    return action


def collect_policy_actions(policy: Any, states: np.ndarray | list[list[float]]) -> np.ndarray:
    """Acciones enteras de ``policy`` sobre cada estado de ``states``."""
    matrix = _as_state_matrix(states)
    if hasattr(policy, "act"):
        chosen = [_checked_action(policy.act(state, greedy=True)) for state in matrix]
    elif hasattr(policy, "q_values"):

        def _greedy(state: np.ndarray) -> int:
            return _checked_action(int(np.argmax(np.asarray(policy.q_values(state), dtype=float))))

        chosen = [_greedy(state) for state in matrix]
    elif callable(policy):
        chosen = [_checked_action(policy(state)) for state in matrix]
    else:
        raise TypeError("policy debe ser callable, tener act(state, greedy=True) o q_values(state)")
    return np.asarray(chosen, dtype=int)


def fit_policy_tree(
    states: np.ndarray | list[list[float]],
    actions: np.ndarray | list[int],
    *,
    max_depth: int | None = 3,
    min_samples_split: int = 2,
    random_state: int | None = 0,
) -> DecisionTreeClassifier:
    """Ajusta un árbol somero (``max_depth=3`` por defecto) sobre estados/acciones."""
    _validate_tree_params(max_depth, min_samples_split, random_state)
    matrix = _as_state_matrix(states)
    labels = _as_action_vector(actions, matrix.shape[0])
    tree = DecisionTreeClassifier(
        max_depth=max_depth,
        min_samples_split=int(min_samples_split),
        random_state=random_state,
    )
    return tree.fit(matrix, labels)


def distill_policy(
    policy: Any,
    states: np.ndarray | list[list[float]],
    *,
    max_depth: int | None = 3,
    min_samples_split: int = 2,
    random_state: int | None = 0,
) -> DecisionTreeClassifier:
    """Destila ``policy`` sobre ``states`` en un ``DecisionTreeClassifier`` ajustado."""
    matrix = _as_state_matrix(states)
    actions = collect_policy_actions(policy, matrix)
    return fit_policy_tree(
        matrix,
        actions,
        max_depth=max_depth,
        min_samples_split=min_samples_split,
        random_state=random_state,
    )


def tree_to_text(tree: DecisionTreeClassifier, feature_names: list[str] | None = None) -> str:
    """Reglas legibles del árbol ajustado (``sklearn.tree.export_text``)."""
    if not hasattr(tree, "tree_"):
        raise ValueError("tree no está ajustado")
    return str(export_text(tree, feature_names=feature_names))
