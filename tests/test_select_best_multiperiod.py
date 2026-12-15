"""Tests para selección multiperiodo/distribucional (PAPER-0489, arXiv 2309.00626v1).

Adaptación estrecha del paper: solo el protocolo de selección sobre múltiples
periodos de validación + reporte distribucional OOS. Sin DRL ni crypto.
"""

from __future__ import annotations

import inspect

import numpy as np
import pandas as pd
import pytest

from inversion.models.select_best import (
    select_best_from_walk_forward_results,
    select_best_model,
    select_best_model_multiperiod,
    summarize_per_period_scores,
)


def _walk_forward_frame(accuracies: list[float]) -> pd.DataFrame:
    """DataFrame con la estructura que devuelve walk_forward_validate."""
    n = len(accuracies)
    return pd.DataFrame(
        {
            "period": list(range(n)),
            "train_start": pd.date_range("2020-01-01", periods=n, freq="D"),
            "train_end": pd.date_range("2020-06-01", periods=n, freq="D"),
            "test_start": pd.date_range("2020-06-10", periods=n, freq="D"),
            "test_end": pd.date_range("2020-07-01", periods=n, freq="D"),
            "n_train": [200] * n,
            "n_test": [40] * n,
            "accuracy": accuracies,
            "position_changes": [3] * n,
            "cost": [0.001] * n,
        }
    )


def test_distribution_choice_differs_from_single_split_choice():
    """Un modelo brillante en el último periodo no debe ganar si es frágil."""
    scores = {
        # Último periodo excelente (lo que vería un único split), resto flojo.
        "spiky": [0.40, 0.40, 0.40, 0.99],
        "steady": [0.65, 0.65, 0.65, 0.65],
    }
    single_split_best = max(scores, key=lambda k: scores[k][-1])
    assert single_split_best == "spiky"

    result = select_best_model_multiperiod(scores)

    assert result["best_model_name"] == "steady"
    assert result["best_model_name"] != single_split_best
    assert result["ranking"] == ["steady", "spiky"]


def test_worst_fold_penalises_higher_mean_but_fragile_model():
    """Con quantile bajo, el peor periodo pesa: gana el modelo estable."""
    scores = {
        "fragile": [0.95] * 6 + [0.30, 0.30],  # media alta, dos periodos malos
        "steady": [0.70] * 8,
    }
    result = select_best_model_multiperiod(scores, quantile=0.10, mean_weight=0.5)

    summaries = result["summaries"]
    assert summaries["fragile"]["mean"] > summaries["steady"]["mean"]
    assert result["best_model_name"] == "steady"
    assert summaries["steady"]["composite_score"] == pytest.approx(0.70)
    assert summaries["fragile"]["composite_score"] < 0.70


def test_summary_reports_distribution_statistics():
    summaries = summarize_per_period_scores({"m": [0.6, 0.8, 1.0]}, quantile=0.25)
    s = summaries["m"]
    assert s["n_periods"] == 3
    assert s["n_valid"] == 3
    assert s["mean"] == pytest.approx(0.8)
    assert s["median"] == pytest.approx(0.8)
    assert s["min"] == pytest.approx(0.6)
    assert s["worst"] == pytest.approx(0.6)
    assert s["max"] == pytest.approx(1.0)
    assert s["quantile"] == pytest.approx(0.7)
    assert s["std"] == pytest.approx(0.2)


def test_accepts_walk_forward_result_frames():
    """Reutiliza la estructura per-period de walk_forward_validate."""
    results = {
        "rf_tech": _walk_forward_frame([0.55, 0.57, 0.56, 0.58]),
        "hgb": _walk_forward_frame([0.62, 0.61, 0.63, 0.62]),
    }
    result = select_best_from_walk_forward_results(results, metric="accuracy")
    assert result["best_model_name"] == "hgb"
    assert result["summaries"]["hgb"]["n_valid"] == 4

    # También vía la API general con metric="accuracy".
    direct = select_best_model_multiperiod(results, metric="accuracy")
    assert direct["best_model_name"] == "hgb"


def test_accepts_series_and_long_form_dataframe():
    series_scores = {
        "a": pd.Series([0.50, 0.52]),
        "b": pd.Series([0.80, 0.79]),
    }
    assert select_best_model_multiperiod(series_scores)["best_model_name"] == "b"

    long_df = pd.DataFrame(
        {
            "model": ["a", "a", "b", "b"],
            "period": [0, 1, 0, 1],
            "auc": [0.50, 0.52, 0.80, 0.79],
        }
    )
    result = select_best_model_multiperiod(long_df, metric="auc")
    assert result["best_model_name"] == "b"
    assert result["summaries"]["b"]["n_valid"] == 2


def test_empty_mapping_returns_no_best():
    result = select_best_model_multiperiod({})
    assert result["best_model_name"] is None
    assert result["best_score"] is None
    assert result["ranking"] == []
    assert result["summaries"] == {}


def test_empty_and_all_nan_models_are_excluded():
    scores = {"empty": [], "all_nan": [float("nan"), float("inf")], "ok": [0.6, 0.7]}
    result = select_best_model_multiperiod(scores)
    assert result["best_model_name"] == "ok"
    assert result["summaries"]["empty"]["n_valid"] == 0
    assert result["summaries"]["empty"]["mean"] is None
    assert result["summaries"]["all_nan"]["n_valid"] == 0

    none_result = select_best_model_multiperiod({"x": [float("nan")], "y": []})
    assert none_result["best_model_name"] is None
    assert none_result["ranking"] == []


def test_nan_inf_and_non_numeric_scores_are_dropped_per_period():
    result = select_best_model_multiperiod({"m": [0.8, float("nan"), float("inf"), 0.6, "bad"]})
    s = result["summaries"]["m"]
    assert s["n_valid"] == 2
    assert s["mean"] == pytest.approx(0.7)
    assert result["best_model_name"] == "m"


def test_min_periods_filters_models_with_too_few_periods():
    scores = {"one_shot": [0.99], "many": [0.60, 0.60, 0.60]}
    result = select_best_model_multiperiod(scores, min_periods=3)
    assert result["best_model_name"] == "many"
    assert result["summaries"]["one_shot"]["composite_score"] is None
    assert "one_shot" not in result["ranking"]


def test_invalid_parameters_raise_value_error():
    with pytest.raises(ValueError, match="quantile"):
        select_best_model_multiperiod({"m": [0.5]}, quantile=1.5)
    with pytest.raises(ValueError, match="mean_weight"):
        select_best_model_multiperiod({"m": [0.5]}, mean_weight=-0.1)
    with pytest.raises(ValueError, match="mean_weight"):
        select_best_model_multiperiod({"m": [0.5]}, mean_weight=1.1)
    with pytest.raises(ValueError, match="min_periods"):
        select_best_model_multiperiod({"m": [0.5]}, min_periods=0)


def test_dataframe_missing_metric_column_raises_value_error():
    frame = _walk_forward_frame([0.5, 0.6])  # tiene "accuracy", no "auc"
    with pytest.raises(ValueError, match="auc"):
        select_best_model_multiperiod({"m": frame}, metric="auc")


def test_tie_break_is_deterministic_regardless_of_input_order():
    forward = {"b_model": [0.7, 0.7], "a_model": [0.7, 0.7]}
    reversed_order = {"a_model": [0.7, 0.7], "b_model": [0.7, 0.7]}
    assert select_best_model_multiperiod(forward)["best_model_name"] == "a_model"
    assert select_best_model_multiperiod(reversed_order)["best_model_name"] == "a_model"


def test_selection_is_pure_and_does_not_mutate_input():
    """Periodic-retrain friendly: función pura, repetible y sin estado."""
    scores = {"a": [0.5, np.nan, 0.7], "b": [0.6, 0.6]}
    snapshot = {k: list(v) for k, v in scores.items()}
    first = select_best_model_multiperiod(scores)
    second = select_best_model_multiperiod(scores)
    assert first == second
    assert {k: list(v) for k, v in scores.items()} == snapshot


def test_select_best_model_signature_stays_backward_compatible():
    """La API legacy de un único split no cambia (PAPER-0489 es aditiva)."""
    params = list(inspect.signature(select_best_model).parameters)
    assert params == ["ticker", "csv_path", "random_state"]
    assert callable(select_best_model)
