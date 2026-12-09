"""La evaluación de skills debe detectar acciones sin documentar."""

from __future__ import annotations

from agents.evals.runner import _skills


def test_skills_documentan_todas_las_acciones_registradas():
    results = _skills()

    assert results
    assert all(result["success"] for result in results), results
