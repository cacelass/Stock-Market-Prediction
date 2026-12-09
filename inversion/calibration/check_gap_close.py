"""Verificación del CIERRE DE GAP AH (evidencia MODEL-049).

Regenera las señales OOF del pipeline real y vuelve a calcular el EV teórico
APLICANDO la capa de calibración AH (`calibrate_ah_probability`), comparando el
EV teórico pre vs post frente al EV realizado, y verificando la garantía
anti-inflación señal a señal.

Salida: reports/ah_calibration_gap_close.json

Uso:
    uv run python -m edgebet.calibration.check_gap_close \
        --leagues laliga,laliga2,bundesliga,bundesliga2,premier,seriea,ligue1,championship
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from inversion.utils.paths import DATA_PROCESSED, REPORTS_DIR
from inversion.calibration.ah_calibration import (
    ANTI_INFLATION_TOL,
    load_models_from_disk,
)
from inversion.backtest.eval_ah_calibration import build_ah_signals

DEFAULT_LEAGUES = ["laliga", "laliga2", "bundesliga", "bundesliga2",
                   "premier", "seriea", "ligue1", "championship"]
EV_THRESHOLD = 0.15


def _ev_teo(p: float, odd: float) -> float:
    return p * odd - 1.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--leagues", default=",".join(DEFAULT_LEAGUES))
    args = ap.parse_args()
    leagues = [item for item in args.leagues.split(",") if item]

    models = load_models_from_disk()  # {league: AhCalibrationModel | None}

    rows = []
    for lg in leagues:
        oof = pd.read_parquet(REPORTS_DIR / f"oof_preds_{lg}.parquet")
        matches = pd.read_parquet(DATA_PROCESSED / f"matches_{lg}.parquet")
        signals = build_ah_signals(oof, matches, lg, ev_threshold=EV_THRESHOLD)
        model = models.get(lg)
        for s in signals:
            p_m = s["p_model"]
            p_cal = model.predict(np.array([p_m]))[0] if model is not None else p_m
            rows.append({
                "league": lg,
                "p_model": p_m,
                "odd": s["odd"],
                "ev_theo_raw": s["ev_theo"],
                "ev_real": s["ev_real"],
                "p_cal": p_cal,
                "ev_theo_cal": _ev_teo(p_cal, s["odd"]),
                "anti_inflation": p_cal <= p_m + ANTI_INFLATION_TOL,
            })

    df = pd.DataFrame(rows)
    pooled = {
        "n": int(len(df)),
        "ev_theo_raw_mean": float(df["ev_theo_raw"].mean()),
        "ev_real_mean": float(df["ev_real"].mean()),
        "ev_theo_cal_mean": float(df["ev_theo_cal"].mean()),
        "gap_raw_pp": float((df["ev_theo_raw"].mean() - df["ev_real"].mean()) * 100),
        "gap_cal_pp": float((df["ev_theo_cal"].mean() - df["ev_real"].mean()) * 100),
        "gap_reduction_pp": float(
            (df["ev_theo_raw"].mean() - df["ev_theo_cal"].mean()) * 100),
        "max_anti_inf_violation": float(np.max(df["p_cal"] - df["p_model"]))
        if len(df) else 0.0,
        "anti_inflation_ok": bool(np.all(df["anti_inflation"])) if len(df) else True,
        "n_with_model": int(np.sum(df["p_cal"] < df["p_model"] - 1e-9)),
    }
    by_league = (
        df.groupby("league")[["ev_theo_raw", "ev_theo_cal", "ev_real"]]
        .mean()
        .rename(columns={
            "ev_theo_raw": "ev_theo_raw_mean",
            "ev_theo_cal": "ev_theo_cal_mean",
            "ev_real": "ev_real_mean",
        })
    )
    by_league["gap_raw_pp"] = (by_league["ev_theo_raw_mean"]
                               - by_league["ev_real_mean"]) * 100
    by_league["gap_cal_pp"] = (by_league["ev_theo_cal_mean"]
                               - by_league["ev_real_mean"]) * 100
    out = {"pooled": pooled, "by_league": by_league.round(4).to_dict("index")}
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "ah_calibration_gap_close.json").write_text(
        json.dumps(out, indent=2))

    print(json.dumps(out["pooled"], indent=2))
    print("\nBY LEAGUE (gap_raw_pp -> gap_cal_pp):")
    for lg, rec in out["by_league"].items():
        print(f"  {lg:15s} {rec['gap_raw_pp']:+.2f} -> {rec['gap_cal_pp']:+.2f}")


if __name__ == "__main__":
    main()
