"""test_pooled_rrqr_wiring.py — RRQR en el path pooled (train-fit only).

Contrato: include_rrqr=True es el default (aprobado por el usuario: mejora
solo en AUC, el neto no mejora — ver docs/research/promotion_decisions.md);
con False el comportamiento es byte-idéntico al previo. Con True se añaden
rrqr_factor_{j}/rrqr_common/rrqr_residual (brazo RRQR del A/B de paneles)
con loadings ajustados SOLO sobre el primer bloque cronológico (80% de
fechas completas) — envenenar el futuro no cambia las features de las filas
de train. Paneles incompletos degradan con gracia (status en attrs), filas
preservadas.
"""

from __future__ import annotations

import inspect
import json

import numpy as np
import pandas as pd

from inversion.models import pooled
from inversion.utils import paths as paths_mod

TICKERS = ["AAPL", "MSFT", "NVDA"]
N_DATES = 60


def _write_panel2(interim_dir, *, n_dates=N_DATES, tickers=TICKERS, seed=7, poison_from=None, missing=None):
    """Panel sintético 1-factor: return_i = beta_i * f_t + ruido chico.

    missing=(ticker, date_idx) descarta una fila; poison_from=k envenena los
    retornos de las filas k: en adelante.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-02", periods=n_dates)
    factor = rng.normal(size=n_dates)
    betas = {"AAPL": 1.0, "MSFT": 0.8, "NVDA": 1.3}
    for ticker in tickers:
        returns = betas.get(ticker, 1.0) * factor + rng.normal(scale=0.02, size=n_dates)
        target = (factor > 0).astype(int)
        if poison_from is not None:
            returns = returns.copy()
            returns[poison_from:] = returns[poison_from:] * 5.0 + 0.3
        df = pd.DataFrame(
            {
                "timestamp": dates.strftime("%Y-%m-%d"),
                "target": target,
                "return": returns,
                "rsi": np.linspace(40.0, 60.0, n_dates),
            }
        )
        if missing is not None and missing[0] == ticker:
            df = df.drop(index=missing[1])
        df.to_csv(interim_dir / f"features_{ticker.lower()}_ml_ready.csv", index=False)
    return dates


def _rrqr_cols(df):
    return [c for c in df.columns if c.startswith("rrqr_")]


def test_signatures_default_include_rrqr_true():
    assert inspect.signature(pooled.load_pooled).parameters["include_rrqr"].default is True
    assert inspect.signature(pooled.train_and_save).parameters["include_rrqr"].default is True


def test_explicit_off_no_rrqr_cols_and_frame_identical(patch_paths, monkeypatch):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"])

    explicit_off = pooled.load_pooled(include_rrqr=False, neutralize=False)

    assert _rrqr_cols(explicit_off) == []
    assert "rrqr_status" not in explicit_off.attrs

    # El path off no ejecuta el ajuste RRQR: forzarlo a fallar no cambia nada.
    def _fail(*_args, **_kwargs):
        raise AssertionError("_add_rrqr_features no debe ejecutarse con include_rrqr=False")

    monkeypatch.setattr(pooled, "_add_rrqr_features", _fail)
    again = pooled.load_pooled(include_rrqr=False, neutralize=False)
    pd.testing.assert_frame_equal(explicit_off, again)


def test_default_on_adds_rrqr_cols_when_data_allows(patch_paths):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"])

    out = pooled.load_pooled()

    factor_cols = [c for c in out.columns if c.startswith("rrqr_factor_")]
    assert factor_cols and "rrqr_common" in out.columns and "rrqr_residual" in out.columns
    assert out.attrs["rrqr_status"] == "included"
    assert out.attrs["rrqr_rank"] >= 1
    # El default es exactamente el brazo ON explícito.
    pd.testing.assert_frame_equal(out, pooled.load_pooled(include_rrqr=True))


def test_default_on_graceful_skip_on_degenerate_data(patch_paths):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"], n_dates=3)

    out = pooled.load_pooled()
    off = pooled.load_pooled(include_rrqr=False)

    assert _rrqr_cols(out) == []
    assert out.attrs["rrqr_status"] == "skipped:too_few_train_rows"
    assert len(out) == 3 * len(TICKERS)
    # Sin features que añadir, el default coincide con el path off.
    pd.testing.assert_frame_equal(out, off)


def test_include_rrqr_adds_factor_common_residual_finite(patch_paths):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"])

    out = pooled.load_pooled(include_rrqr=True)

    factor_cols = [c for c in out.columns if c.startswith("rrqr_factor_")]
    assert len(factor_cols) >= 1
    assert "rrqr_common" in out.columns and "rrqr_residual" in out.columns
    # Entran solas en global_feature_cols, como las *_neut.
    assert set([*factor_cols, "rrqr_common", "rrqr_residual"]) <= set(pooled.global_feature_cols(out))
    # Panel completo -> todo finito.
    assert np.isfinite(out[[*factor_cols, "rrqr_common", "rrqr_residual"]].to_numpy()).all()
    assert out.attrs["rrqr_status"] == "included"
    assert out.attrs["rrqr_rank"] >= 1


def test_rrqr_fit_is_train_only_future_poisoning_does_not_change_train_rows(patch_paths):
    """Loadings congelados del train: envenenar el futuro no toca el train."""
    interim = patch_paths["INTERIM_DATA_DIR"]
    dates = _write_panel2(interim)
    clean = pooled.load_pooled(include_rrqr=True)

    # Mismo panel, returns post-train (desde la fecha 49: tras el 80% de 60) envenenados.
    for csv in interim.glob("*.csv"):
        csv.unlink()
    _write_panel2(interim, poison_from=48)
    poisoned = pooled.load_pooled(include_rrqr=True)

    rrqr = [c for c in clean.columns if c.startswith("rrqr_")]
    train_cutoff = pd.Timestamp(clean.attrs["rrqr_train_cutoff"])
    # Primer 80% de las 60 fechas completas = 48 fechas (índices 0..47).
    assert train_cutoff == dates[47]
    assert pd.Timestamp(poisoned.attrs["rrqr_train_cutoff"]) == train_cutoff
    mask_clean = clean["timestamp"] <= train_cutoff
    mask_poisoned = poisoned["timestamp"] <= train_cutoff
    assert mask_clean.sum() > 0 and (mask_clean.values == mask_poisoned.values).all()
    pd.testing.assert_frame_equal(
        clean.loc[mask_clean, rrqr].reset_index(drop=True),
        poisoned.loc[mask_poisoned, rrqr].reset_index(drop=True),
    )
    # Y el futuro envenenado sí cambia (el test no es vacuo).
    future_clean = clean.loc[~mask_clean, rrqr].reset_index(drop=True)
    future_poisoned = poisoned.loc[~mask_poisoned, rrqr].reset_index(drop=True)
    assert not np.allclose(future_clean.to_numpy(), future_poisoned.to_numpy())


def test_missing_timestamp_for_a_ticker_preserves_rows_and_yields_nan_there(patch_paths):
    interim = patch_paths["INTERIM_DATA_DIR"]
    dates = _write_panel2(interim, missing=("NVDA", 10))

    baseline = pooled.load_pooled(include_rrqr=False)
    out = pooled.load_pooled(include_rrqr=True)

    assert len(out) == len(baseline) == len(TICKERS) * N_DATES - 1
    missing_date = dates[10]
    on_missing = out[out["timestamp"] == missing_date]
    assert len(on_missing) == 2  # AAPL y MSFT quedan; NVDA no tiene fila
    assert on_missing["rrqr_common"].isna().all()
    assert on_missing["rrqr_residual"].isna().all()
    # Fechas completas: valores finitos.
    assert out[out["timestamp"] == dates[0]]["rrqr_common"].notna().all()


def test_single_ticker_graceful_skip(patch_paths):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"], tickers=["AAPL"])

    out = pooled.load_pooled(include_rrqr=True)

    assert _rrqr_cols(out) == []
    assert out.attrs["rrqr_status"] == "skipped:single_ticker"
    assert len(out) == N_DATES


def test_too_few_train_rows_graceful_skip(patch_paths):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"], n_dates=3)

    out = pooled.load_pooled(include_rrqr=True)

    assert _rrqr_cols(out) == []
    assert out.attrs["rrqr_status"] == "skipped:too_few_train_rows"
    assert len(out) == 3 * len(TICKERS)


def test_train_and_save_propagates_include_rrqr(patch_paths, monkeypatch, tmp_path):
    _write_panel2(patch_paths["INTERIM_DATA_DIR"])
    reports = tmp_path / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(paths_mod, "REPORTS_DIR", reports)
    pd.DataFrame({"ticker": TICKERS, "wf_auc_media": [0.6, 0.6, 0.6]}).to_csv(
        reports / "walk_forward.csv", index=False
    )
    pd.DataFrame({"ticker": TICKERS, "wf_auc": [0.55, 0.55, 0.55], "ind_auc": [0.6, 0.6, 0.6]}).to_csv(
        reports / "pooled_vs_individual.csv", index=False
    )

    result = pooled.train_and_save()  # default ON (aprobado por el usuario)

    assert result["rrqr_status"] == "included"
    feats = json.loads(pooled._artifact_paths()["features"].read_text(encoding="utf-8"))["features"]
    assert "rrqr_common" in feats and "rrqr_residual" in feats
    assert any(c.startswith("rrqr_factor_") for c in feats)

    # El brazo off sigue disponible y no añade nada.
    result_off = pooled.train_and_save(include_rrqr=False)
    assert result_off["rrqr_status"] == "not_requested"
    feats_off = json.loads(pooled._artifact_paths()["features"].read_text(encoding="utf-8"))["features"]
    assert not any(c.startswith("rrqr_") for c in feats_off)
