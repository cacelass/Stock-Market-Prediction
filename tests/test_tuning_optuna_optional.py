"""test_tuning_optuna_optional.py — Optuna es un extra opcional.

Prueba que los módulos de tuning se pueden importar sin Optuna y que las
funciones que lo necesitan fallan con RuntimeError y la instrucción de
instalación, en vez de romper el import del módulo.

Se usa un subproceso porque Optuna SÍ está instalado en este entorno: un
bloqueador en ``sys.meta_path`` instalado antes de cualquier import simula su
ausencia de forma determinista, sin recargar módulos ya importados ni dejar el
proceso de pytest en un estado a medias.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

_BLOCK_OPTUNA_SCRIPT = textwrap.dedent(
    """
    import sys


    class _BlockOptuna:
        def find_spec(self, fullname, path=None, target=None):
            if fullname == "optuna" or fullname.startswith("optuna."):
                raise ImportError("optuna bloqueado a propósito por el test")
            return None


    sys.meta_path.insert(0, _BlockOptuna())

    from inversion.tuning import tune_hgb_model, tune_model

    assert tune_model._OPTUNA_IMPORT_ERROR is not None
    assert tune_hgb_model._OPTUNA_IMPORT_ERROR is not None

    # Lo que no depende de optuna sigue funcionando sin él.
    assert tune_model.load_best_params("NOEXISTE") is None
    assert tune_hgb_model.load_best_hgb_params("NOEXISTE") is None
    assert tune_model._walk_forward_folds(1000)
    assert tune_hgb_model._walk_forward_folds(1000)

    calls = {
        "tune_model.tune_ticker": lambda: tune_model.tune_ticker("AAA"),
        "tune_model.tune_all": tune_model.tune_all,
        "tune_hgb_model.tune_hgb_ticker": lambda: tune_hgb_model.tune_hgb_ticker("AAA"),
        "tune_hgb_model.tune_all_hgb": tune_hgb_model.tune_all_hgb,
    }
    for label, call in calls.items():
        try:
            call()
        except RuntimeError as exc:
            assert "uv sync --extra optuna" in str(exc), f"{label}: {exc}"
        else:
            raise AssertionError(f"{label} no lanzó RuntimeError sin optuna")

    print("OPTUNA-OPTIONAL-OK")
    """
)


def test_tuning_modules_import_without_optuna():
    """Import sin optuna OK; las funciones de tuning fallan con RuntimeError."""
    proc = subprocess.run(
        [sys.executable, "-c", _BLOCK_OPTUNA_SCRIPT],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    assert "OPTUNA-OPTIONAL-OK" in proc.stdout


def test_require_optuna_ok_when_installed():
    """Con optuna instalado, el guard no estorba."""
    pytest.importorskip("optuna")
    from inversion.tuning import tune_hgb_model, tune_model

    tune_model._require_optuna()
    tune_hgb_model._require_optuna()
