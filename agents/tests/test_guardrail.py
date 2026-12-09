"""Tests del guardrail estático importando el script real de la raíz."""

from __future__ import annotations

import importlib.util
from pathlib import Path


_SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "guardrail.py"
_SPEC = importlib.util.spec_from_file_location("guardrail", _SCRIPT)
assert _SPEC and _SPEC.loader
guardrail = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(guardrail)


def test_guardrail_no_reporta_pandas_eval_del_proyecto():
    assert not any("inversion/features/advanced_features.py" in violation for violation in _violations())


def test_guardrail_permite_excepcion_documentada(tmp_path, monkeypatch):
    target = tmp_path / "inversion"
    target.mkdir()
    (target / "allowed.py").write_text("exec('pass')  # guardrail: allow\n", encoding="utf-8")
    monkeypatch.setattr(guardrail, "ROOT", tmp_path)
    monkeypatch.setattr(guardrail, "SCAN_DIRS", ("inversion",))
    assert guardrail.main() == 0


def test_guardrail_bloquea_eval_directo(tmp_path, monkeypatch):
    target = tmp_path / "inversion"
    target.mkdir()
    (target / "unsafe.py").write_text("eval('1 + 1')\n", encoding="utf-8")
    monkeypatch.setattr(guardrail, "ROOT", tmp_path)
    monkeypatch.setattr(guardrail, "SCAN_DIRS", ("inversion",))

    assert guardrail.main() == 1


def _violations() -> list[str]:
    """Ejecuta el script sobre el árbol actual y captura sus violaciones."""
    from contextlib import redirect_stdout
    from io import StringIO

    output = StringIO()
    with redirect_stdout(output):
        status = guardrail.main()
    assert status == 0, output.getvalue()
    return [line for line in output.getvalue().splitlines() if line.startswith("  x ")]
