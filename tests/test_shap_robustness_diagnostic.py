"""Tests del diagnóstico de robustez a la especificación de SHAP.

Cubre ``shap_specification_robustness`` (función pura sobre matrices ya
calculadas) y, si ``shap`` está instalado, su wrapper modelo+datos. Es un
diagnóstico de estabilidad de atribuciones: sin afirmaciones causales y sin
uso para trading sin validación walk-forward posterior.
"""

import numpy as np
import pandas as pd
import pytest

from inversion.models.explain_shap import (
    shap_specification_robustness,
    shap_specification_robustness_from_models,
)

NAMES = ["f0", "f1", "f2", "f3"]


def _matrix(mean_abs: list[float]) -> np.ndarray:
    """Matriz (3, n_features) cuyo mean|SHAP| por columna es ``mean_abs``."""
    row = np.array(mean_abs, dtype=float)
    return np.vstack([row, -row, row])


def test_identical_specs_are_fully_stable():
    base = _matrix([0.4, 0.1, 0.3, 0.2])
    # Mismo mean|SHAP| con signos por fila distintos: debe dar estabilidad 1.
    flipped = _matrix([0.4, 0.1, 0.3, 0.2]) * np.array([[-1.0], [1.0], [1.0]])
    result = shap_specification_robustness({"a": base, "b": flipped}, feature_names=NAMES, top_k=2)

    assert result["rankings"] == {"a": ["f0", "f2", "f3", "f1"], "b": ["f0", "f2", "f3", "f1"]}
    assert result["spearman"] == pytest.approx({"a|b": 1.0}, abs=1e-12)
    assert result["top_k_overlap"] == pytest.approx({"a|b": 1.0}, abs=1e-12)
    assert result["mean_spearman"] == pytest.approx(1.0, abs=1e-12)
    assert result["min_spearman"] == pytest.approx(1.0, abs=1e-12)
    assert result["stability_score"] == pytest.approx(1.0, abs=1e-12)
    assert result["mean_abs_shap"]["a"] == pytest.approx([0.4, 0.1, 0.3, 0.2])
    assert "no causal claims" in result["note"]


def test_reversed_ranking_gives_minus_one_and_zero_stability():
    # base: f0>f1>f2>f3; permutada: ranking exactamente inverso.
    result = shap_specification_robustness(
        {"base": _matrix([4, 3, 2, 1]), "permuted": _matrix([1, 2, 3, 4])},
        feature_names=NAMES,
        top_k=2,
    )

    assert result["rankings"]["permuted"] == ["f3", "f2", "f1", "f0"]
    assert result["spearman"]["base|permuted"] == pytest.approx(-1.0, abs=1e-12)
    assert result["top_k_overlap"]["base|permuted"] == pytest.approx(0.0, abs=1e-12)
    assert result["stability_score"] == pytest.approx(0.0, abs=1e-12)


def test_hand_checked_spearman_overlap_and_stability():
    # Rangos ascendentes: base [4,3,2,1], otra [4,2,3,1] (medias 2.5).
    # Pearson sobre rangos: (2.25-0.25-0.25+2.25) / (sqrt(5)*sqrt(5)) = 4/5 = 0.8.
    # top-2: base {f0,f1}, otra {f0,f2} -> solape 1/2 = 0.5.
    # stability = 0.5*((0.8+1)/2) + 0.5*0.5 = 0.45 + 0.25 = 0.7.
    result = shap_specification_robustness(
        {"base": _matrix([4, 3, 2, 1]), "alt": _matrix([4, 2, 3, 1])},
        feature_names=NAMES,
        top_k=2,
    )

    assert result["spearman"]["base|alt"] == pytest.approx(0.8, abs=1e-12)
    assert result["top_k_overlap"]["base|alt"] == pytest.approx(0.5, abs=1e-12)
    assert result["mean_spearman"] == pytest.approx(0.8, abs=1e-12)
    assert result["stability_score"] == pytest.approx(0.7, abs=1e-12)


def test_single_spec_is_vacuously_stable():
    result = shap_specification_robustness({"only": _matrix([4, 3, 2, 1])}, feature_names=NAMES, top_k=2)

    assert result["n_specs"] == 1
    assert result["spearman"] == {}
    assert result["top_k_overlap"] == {}
    assert result["mean_spearman"] == pytest.approx(1.0)
    assert result["min_spearman"] == pytest.approx(1.0)
    assert result["mean_top_k_overlap"] == pytest.approx(1.0)
    assert result["stability_score"] == pytest.approx(1.0)


def test_sequence_input_gets_generated_spec_names_and_is_deterministic():
    matrices = [_matrix([4, 3, 2, 1]), _matrix([4, 3, 2, 1])]
    first = shap_specification_robustness(matrices, feature_names=NAMES)
    second = shap_specification_robustness(matrices, feature_names=NAMES)

    assert first["spec_names"] == ["spec_0", "spec_1"]
    assert first == second
    assert first["top_k"] == 4  # top_k=5 por defecto, recortado a n_features


def test_constant_mean_abs_edge_cases():
    constant = _matrix([2, 2, 2, 2])
    varied = _matrix([4, 3, 2, 1])

    both = shap_specification_robustness({"a": constant, "b": _matrix([1, 1, 1, 1])}, feature_names=NAMES)
    one = shap_specification_robustness({"a": constant, "b": varied}, feature_names=NAMES)

    assert both["spearman"]["a|b"] == pytest.approx(1.0, abs=1e-12)
    assert one["spearman"]["a|b"] == pytest.approx(0.0, abs=1e-12)


def test_dataframe_columns_used_as_feature_names():
    df_a = pd.DataFrame(_matrix([4, 3, 2, 1]), columns=NAMES)
    df_b = pd.DataFrame(_matrix([4, 3, 2, 1]), columns=NAMES)
    result = shap_specification_robustness({"a": df_a, "b": df_b})

    assert result["feature_names"] == NAMES
    assert result["stability_score"] == pytest.approx(1.0, abs=1e-12)


def test_empty_and_mismatched_inputs_raise_value_error():
    with pytest.raises(ValueError, match="al menos una especificación"):
        shap_specification_robustness({})
    with pytest.raises(ValueError, match="al menos una especificación"):
        shap_specification_robustness([])
    with pytest.raises(ValueError, match="2D"):
        shap_specification_robustness({"a": np.array([1.0, 2.0])})
    with pytest.raises(ValueError, match="vacía"):
        shap_specification_robustness({"a": np.empty((0, 4))})
    with pytest.raises(ValueError, match="no finitos"):
        shap_specification_robustness({"a": _matrix([1, np.nan, 2, 3])})
    with pytest.raises(ValueError, match="discordante"):
        shap_specification_robustness({"a": _matrix([4, 3, 2, 1]), "b": _matrix([4, 3, 2])})
    with pytest.raises(ValueError, match="discordante"):
        shap_specification_robustness({"a": _matrix([4, 3, 2, 1]), "b": np.vstack([_matrix([4, 3, 2, 1]), _matrix([4, 3, 2, 1])])})
    with pytest.raises(ValueError, match="nombres"):
        shap_specification_robustness({"a": _matrix([4, 3, 2, 1])}, feature_names=["solo", "dos"])
    with pytest.raises(ValueError, match="duplicados"):
        shap_specification_robustness({"a": _matrix([4, 3, 2, 1])}, feature_names=["f0", "f0", "f2", "f3"])
    with pytest.raises(ValueError, match="top_k"):
        shap_specification_robustness({"a": _matrix([4, 3, 2, 1])}, top_k=0)


def test_from_models_empty_raises_before_importing_shap():
    with pytest.raises(ValueError, match="al menos un modelo"):
        shap_specification_robustness_from_models({}, pd.DataFrame({"f0": [1.0]}))


def test_from_models_wrapper_with_real_forests():
    pytest.importorskip("shap")
    from sklearn.ensemble import RandomForestClassifier

    rng = np.random.default_rng(42)
    X = pd.DataFrame(rng.normal(size=(60, 4)), columns=NAMES)
    y = (X["f0"] + 0.5 * X["f2"] > 0).astype(int)
    models = {
        "deep": RandomForestClassifier(n_estimators=20, max_depth=3, random_state=42).fit(X, y),
        "shallow": RandomForestClassifier(n_estimators=20, max_depth=2, random_state=42).fit(X, y),
    }

    result = shap_specification_robustness_from_models(models, X, top_k=2)

    assert result["feature_names"] == NAMES
    assert result["spec_names"] == ["deep", "shallow"]
    assert set(result["rankings"]) == {"deep", "shallow"}
    assert 0.0 <= result["stability_score"] <= 1.0
    assert "deep|shallow" in result["spearman"]
