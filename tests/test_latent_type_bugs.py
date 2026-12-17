"""Regresión de bugs latentes de tipo (descubiertos en una pasada de mypy).

Cada test reproduce la llamada que antes lanzaba TypeError/AttributeError en
tiempo de ejecución y comprueba que los kwargs de cada call site encajan con la
firma real del callee vía ``inspect.signature``.
"""

from __future__ import annotations

import inspect
import math
from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest

from inversion.features import imbalance_handler
from inversion.risk import sizing_uncertainty
from inversion.risk.ev_calculator import kelly_pct_conservative
from inversion.serving import onnx_infer
from inversion.utils import onnx as onnx_utils


def _assert_kwargs_supported(func: Callable[..., object], kwargs: dict[str, object]) -> None:
    params = set(inspect.signature(func).parameters)
    unsupported = set(kwargs) - params
    assert not unsupported, f"kwargs no soportados por {func!r}: {unsupported}"


def _bets() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "p_model": [0.62, 0.55, 0.70],
            "p_implied": [0.50, 0.52, 0.60],
            "odds": [2.1, 1.9, 1.7],
            "won": [True, False, True],
            "sector": ["tech", "energy", "tech"],
            "ic_lo": [-0.10, -0.05, -0.20],
            "ic_hi": [0.02, 0.03, -0.01],
        }
    )


def _imbalanced() -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 1, (60, 4)), rng.normal(2, 1, (15, 4))])
    y = np.array([0] * 60 + [1] * 15)
    return X, y


# --- bug 1: sector= no existe en los helpers de Kelly -----------------------


def test_sizing_kelly_branch_accepts_its_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[dict[str, object]] = []

    def spy(*args: object, **kwargs: object) -> float:
        seen.append(kwargs)
        return kelly_pct_conservative(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(sizing_uncertainty, "kelly_pct_conservative", spy)
    out = sizing_uncertainty.simulate_stake_sensitivity(_bets(), fractions=(0.1,), modes=("kelly_conservative",))

    assert seen, "la rama kelly_conservative no llegó a ejecutarse"
    for kwargs in seen:
        _assert_kwargs_supported(kelly_pct_conservative, kwargs)
    assert list(out.columns) == [
        "fraction",
        "mode",
        "n_bets",
        "total_stake",
        "pnl",
        "final_bankroll",
        "yield",
        "roi",
        "max_drawdown",
    ]
    assert len(out) == 1
    assert math.isfinite(out.loc[0, "pnl"])


def test_sizing_ic_branch_accepts_its_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    real = sizing_uncertainty.kelly_pct_ic_conservative
    seen: list[dict[str, object]] = []

    def spy(*args: object, **kwargs: object) -> float:
        seen.append(kwargs)
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(sizing_uncertainty, "kelly_pct_ic_conservative", spy)
    out = sizing_uncertainty.simulate_stake_sensitivity(_bets(), fractions=(0.1,), modes=("kelly_ic_conservative",))

    assert seen, "la rama kelly_ic_conservative no llegó a ejecutarse"
    for kwargs in seen:
        _assert_kwargs_supported(real, kwargs)
    assert len(out) == 1
    assert math.isfinite(out.loc[0, "pnl"])


def test_sizing_sector_column_does_not_change_results() -> None:
    bets = _bets()
    with_sector = sizing_uncertainty.simulate_stake_sensitivity(bets)
    without_sector = sizing_uncertainty.simulate_stake_sensitivity(bets.drop(columns=["sector"]))
    pd.testing.assert_frame_equal(with_sector, without_sector)


# --- bug 2: providers= no existe en load_onnx_session -----------------------


def test_predict_onnx_file_matches_loader_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_path: list[object] = []
    captured_args: list[tuple[object, ...]] = []
    captured_kwargs: dict[str, object] = {}

    def fake_load(path: object, *args: object, **kwargs: object) -> str:
        captured_path.append(path)
        captured_args.append(args)
        captured_kwargs.update(kwargs)
        return "sess"

    # onnx_infer.onnx_utils es el mismo módulo que onnx_utils, así que el patch
    # llega al call site sin tocar la implementación.
    monkeypatch.setattr(onnx_utils, "load_onnx_session", fake_load)
    monkeypatch.setattr(
        onnx_utils,
        "predict_onnx",
        lambda sess, X: np.array([0.25, 0.75]),
    )

    out = onnx_infer.predict_onnx_file("model.onnx", np.zeros((2, 3)))

    assert captured_path == ["model.onnx"]
    assert captured_args == [()]
    assert captured_kwargs == {}
    _assert_kwargs_supported(onnx_utils.load_onnx_session, captured_kwargs)
    np.testing.assert_allclose(out, [0.25, 0.75])


def test_predict_onnx_file_documents_default_providers() -> None:
    assert "providers" not in inspect.signature(onnx_infer.predict_onnx_file).parameters
    doc = (onnx_infer.predict_onnx_file.__doc__ or "").lower()
    assert "providers" in doc and "defecto" in doc


# --- bug 3: RandomState no tiene .integers() --------------------------------


@pytest.mark.parametrize("method", ["smote", "adasyn"])
def test_resampling_seeded_path_is_deterministic(method: str) -> None:
    X, y = _imbalanced()
    X1, y1 = imbalance_handler.handle_class_imbalance(X, y, method=method, random_state=7)
    X2, y2 = imbalance_handler.handle_class_imbalance(X, y, method=method, random_state=7)

    np.testing.assert_array_equal(y1, y2)
    np.testing.assert_allclose(X1, X2)
    assert np.isfinite(X1).all()
    assert (y1 == 1).sum() >= (y == 1).sum()
    assert len(X1) == len(y1)
