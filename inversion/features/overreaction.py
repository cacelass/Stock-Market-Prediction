# DEPRECATED: Sports-specific feature. Use inversion.features.market_features instead.

"""Overreaction del mercado a la forma reciente (odds vs form).

Referencia de la campaña literaria LIT-013:
  - JQAS-2019-0009 "Profiting from overreaction in soccer betting odds"
    (10.1515/jqas-2019-0009)
  - ECON-70008 / arXiv 2211.06052 (corroboración: las cuotas blandas
    sobre-reaccionan a rachas de forma reciente).

Concepto:
  Las cuotas de apertura de casas blandas (B365) tienden a sobre-reaccionar
  a la forma reciente: un equipo con 4 victorias seguidas se acorta más de
  lo que su forma justifica, y uno con 4 derrotas se alarga más de lo
  justo. El residuo

      resid = p_market_devigged - p_forma_logistica

  mide cuánto se desvía la probabilidad implícita del mercado (abriendo la
  cuota y eliminando el overround) de la que asigna un modelo logístico de
  forma reciente ajustado SOLO con partidos anteriores de la temporada
  actual/anteriores (walk-forward anti-leakage).

  Si el mercado sobre-reacciona, apostar CONTRA ambos extremos del residuo
  es rentable fuera de muestra: fadear el lado sobrevalorado (>0) y tomar
  el lado infravalorado (<0).

Este módulo es STANDALONE: no se engancha al contrato de features del
pipeline (245 columnas de build_features). Sirve de diagnóstico y de base
para una futura señal si el residuo demuestra poder predictivo.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# ── Parámetros por defecto ────────────────────────────────────────────────────
DEFAULT_WINDOW   = 5      # partidos de forma reciente
DEFAULT_MIN_TRAIN = 300   # mínimo de partidos históricos para ajustar el logit
DEFAULT_SPLIT_DRAW = 0.25 # probabilidad de empate fija para construir cuotas
                          # sintéticas en tests (NO se usa en producción)
ODDS_HOME = "mkt_bk_b365_h"
ODDS_DRAW = "mkt_bk_b365_d"
ODDS_AWAY = "mkt_bk_b365_a"

_REFERENCE = (
    "JQAS-2019-0009 (Profiting from overreaction in soccer betting odds); "
    "ECON-70008; arXiv 2211.06052"
)


# ── 1. Forma reciente (puntos en últimos N partidos, anti-leakage) ────────────

def form_points_recent(df: pd.DataFrame, window: int = DEFAULT_WINDOW) -> pd.DataFrame:
    """Añade f_form_pts_home, f_form_pts_away y f_form_pts_diff.

    Puntos sumados en los últimos ``window`` partidos de cada equipo ANTES
    del partido actual. Anti-leakage estricto: shift(1) antes del rolling —
    el partido actual nunca se incluye y tampoco partidos futuros.

    Mismo patrón que ``edgebet.features.momentum._add_form_points``.
    """
    out = df.copy().sort_values("date").reset_index(drop=True)
    gh = out["goals_home"].values.astype(float)
    ga = out["goals_away"].values.astype(float)
    pts_h = np.where(gh > ga, 3.0, np.where(gh == ga, 1.0, 0.0))
    pts_a = np.where(ga > gh, 3.0, np.where(gh == ga, 1.0, 0.0))

    out["_pts_home_tmp"] = pts_h
    out["_pts_away_tmp"] = pts_a
    for side, col in [("home", "_pts_home_tmp"), ("away", "_pts_away_tmp")]:
        team_col = f"{side}_team"
        out[f"f_form_pts_{side}"] = (
            out.groupby(team_col)[col]
            .transform(lambda s: s.shift(1).rolling(window, min_periods=2).sum())
            .round(2)
        )
    out["f_form_pts_diff"] = (out["f_form_pts_home"] - out["f_form_pts_away"]).round(2)
    out.drop(columns=["_pts_home_tmp", "_pts_away_tmp"], inplace=True)
    return out


# ── 2. Probabilidad implícita del mercado (devig simple normalizado) ─────────

def devigged_market_probs(
    df: pd.DataFrame,
    odds_home: str = ODDS_HOME,
    odds_draw: str = ODDS_DRAW,
    odds_away: str = ODDS_AWAY,
) -> pd.DataFrame:
    """p_i = (1/o_i) / Σ_j(1/o_j), normalizada a sumar 1.

    Elimina el overround de la forma más simple y reproducible (Hegarty &
    Whelan 2024, misma fórmula que monitoring/flb.normalized_probs).
    Si alguna cuota falta o es <= 1, la fila queda NaN.
    """
    out = df.copy()
    o_h = out[odds_home].astype(float) if odds_home in out.columns else pd.Series(np.nan, index=out.index)
    o_d = out[odds_draw].astype(float) if odds_draw in out.columns else pd.Series(np.nan, index=out.index)
    o_a = out[odds_away].astype(float) if odds_away in out.columns else pd.Series(np.nan, index=out.index)

    valid = o_h.notna() & o_d.notna() & o_a.notna() & (o_h > 1) & (o_d > 1) & (o_a > 1)
    inv_h = np.where(valid, 1.0 / o_h, 0.0)
    inv_d = np.where(valid, 1.0 / o_d, 0.0)
    inv_a = np.where(valid, 1.0 / o_a, 0.0)
    total = np.maximum(inv_h + inv_d + inv_a, 1e-12)

    out["p_mkt_home"] = np.where(valid, inv_h / total, np.nan)
    out["p_mkt_draw"] = np.where(valid, inv_d / total, np.nan)
    out["p_mkt_away"] = np.where(valid, inv_a / total, np.nan)
    return out


# ── 3. Modelo logístico de forma (IRLS, walk-forward por temporada) ──────────

def _logit_invlink(z: np.ndarray) -> np.ndarray:
    return cast(np.ndarray, 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0))))


def fit_logit_irls(x: np.ndarray, y: np.ndarray, max_iter: int = 30) -> np.ndarray:
    """Regresión logística bivariante (b0, b1) por IRLS con numpy.

    x: (n, 2) con una columna de unos y la variable predictora.
    y: (n,) 0/1.
    Sin regularización: para un modelo de 2 parámetros es estable.
    """
    beta = np.zeros(2)
    for _ in range(max_iter):
        p = _logit_invlink(x @ beta)
        w = np.clip(p * (1.0 - p), 1e-6, None)
        z_lin = x @ beta + (y - p) / np.clip(w, 1e-6, None)
        xw = x * w[:, None]
        try:
            xtwx_inv = np.linalg.inv(x.T @ xw)
        except np.linalg.LinAlgError:
            break
        beta_new = xtwx_inv @ (x.T @ (w * z_lin))
        if np.allclose(beta_new, beta, atol=1e-7):
            beta = beta_new
            break
        beta = beta_new
    return beta


def form_logit_predictor(
    df: pd.DataFrame,
    min_train: int = DEFAULT_MIN_TRAIN,
) -> pd.DataFrame:
    """Probabilidad de victoria local por logit de forma (walk-forward).

    Para cada temporada: ajusta ``P(home_win) = sigmoid(b0 + b1*form_diff)``
    usando SOLO los partidos de temporadas anteriores (train acumulado) y
    predice la temporada actual. b0 captura la ventaja local, b1 la
    pendiente de la forma reciente.

    Necesita columnas: season, goals_home, goals_away, f_form_pts_diff
    (la aporta ``form_points_recent``). Devuelve el DataFrame con
    ``p_form_home`` (NaN sin train suficiente o sin forma disponible).
    """
    out = df.copy()
    if "season" not in out.columns:
        out["season"] = "0000"
    out["season"] = out["season"].astype(str)

    n = len(out)
    p_form = np.full(n, np.nan)
    x_all = np.column_stack([np.ones(n), out["f_form_pts_diff"].values.astype(float)])
    y_all = (out["goals_home"].values > out["goals_away"].values).astype(float)

    seasons = sorted(out["season"].unique())
    for i, season in enumerate(seasons):
        train_mask = out["season"] < season
        test_mask = out["season"] == season
        n_train = int(train_mask.sum())
        if n_train < min_train or not test_mask.any():
            continue
        x_tr = x_all[train_mask.values]
        y_tr = y_all[train_mask.values]
        ok_tr = np.isfinite(x_tr[:, 1]) & np.isfinite(y_tr)
        if ok_tr.sum() < min_train:
            continue
        beta = fit_logit_irls(x_tr[ok_tr], y_tr[ok_tr])
        test_idx = np.where(test_mask.values)[0]
        x_te = x_all[test_idx]
        ok_te = np.isfinite(x_te[:, 1])
        p_form[test_idx[ok_te]] = _logit_invlink(x_te[ok_te] @ beta)

    out["p_form_home"] = p_form
    return out


# ── 4. Residuos de sobre-reacción ─────────────────────────────────────────────

def overreaction_residuals(df: pd.DataFrame) -> pd.DataFrame:
    """resid_home = p_mkt_home - p_form_home ; resid_away = p_mkt_away - (1-p_form_home)."""
    out = df.copy()
    out["resid_home"] = (out["p_mkt_home"] - out["p_form_home"]).clip(-1.0, 1.0)
    out["resid_away"] = (out["p_mkt_away"] - (1.0 - out["p_form_home"])).clip(-1.0, 1.0)
    return out


# ── 5. Informe de sobre-reacción ──────────────────────────────────────────────

def _roi_fade(row: pd.Series) -> float:
    """Apuesta plana de 1u a 'no home' repartida draw/away proporcional.

    stake_d + stake_a = 1. Retorno = stake_d*odds_d si draw, stake_a*odds_a
    si away, 0 si gana el local; menos la unidad apostada.
    """
    pd_ = float(row["p_mkt_draw"])
    pa_ = float(row["p_mkt_away"])
    s = pd_ + pa_
    if s <= 1e-12:
        return -1.0
    stake_d = pd_ / s
    stake_a = pa_ / s
    ret = 0.0
    if float(row["home_win"]) == 1:
        ret = 0.0
    elif float(row["draw_win"]) == 1:
        ret = stake_d * float(row["odds_draw_bet"])
    else:
        ret = stake_a * float(row["odds_away_bet"])
    return ret - 1.0


def run_overreaction_report(
    df: pd.DataFrame,
    league: str = "laliga",
    window: int = DEFAULT_WINDOW,
    min_train: int = DEFAULT_MIN_TRAIN,
    odds_home: str = ODDS_HOME,
    odds_draw: str = ODDS_DRAW,
    odds_away: str = ODDS_AWAY,
) -> dict[str, Any]:
    """Informe completo de sobre-reacción del mercado a la forma reciente."""
    out = df.copy()
    out = form_points_recent(out, window=window)
    out = devigged_market_probs(out, odds_home, odds_draw, odds_away)
    out = form_logit_predictor(out, min_train=min_train)
    out["resid_home"] = (out["p_mkt_home"] - out["p_form_home"]).clip(-1.0, 1.0)
    out["home_win"] = (out["goals_home"].values > out["goals_away"].values).astype(int)
    out["draw_win"] = (out["goals_home"].values == out["goals_away"].values).astype(int)
    have_odds = all(col in out.columns for col in (odds_home, odds_draw, odds_away))
    if have_odds:
        out["odds_home_bet"] = out[odds_home].astype(float)
        out["odds_draw_bet"] = out[odds_draw].astype(float)
        out["odds_away_bet"] = out[odds_away].astype(float)
    else:
        for col in ("odds_home_bet", "odds_draw_bet", "odds_away_bet"):
            out[col] = np.nan

    valid = out.dropna(subset=["resid_home", "p_mkt_home", "p_mkt_draw", "p_mkt_away"])
    n = len(valid)
    if n == 0:
        return {
            "meta": {"league": league, "n": 0, "window": window,
                     "min_train": min_train, "odds_source": odds_home,
                     "reference": _REFERENCE},
            "verdict": {"overreaction": False, "detalle": "sin datos validos"},
            "deciles": [],
            "corr": {"pearson": None, "spearman": None},
        }

    valid = valid.copy()
    valid["roi_home"] = valid["odds_home_bet"] * valid["home_win"] - 1.0
    valid["roi_fade"] = valid.apply(_roi_fade, axis=1)

    # Correlaciones informativas (NO son el criterio de veredicto)
    def _corr_or_none(a: pd.Series, b: pd.Series, method: str = "pearson") -> float | None:
        v = a.corr(b, method=method)
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        return float(v)

    corr_p = _corr_or_none(valid["resid_home"], valid["home_win"], method="pearson")
    corr_s = _corr_or_none(valid["resid_home"], valid["home_win"], method="spearman")

    # Deciles por residuo
    try:
        bins = pd.qcut(valid["resid_home"], 10, duplicates="drop")
    except ValueError:
        bins = pd.Series(["todos"] * n, index=valid.index)
    def _bin_key(b: Any) -> float:
        mid = getattr(b, "mid", None)
        if mid is not None:
            return float(mid)
        return 0.0

    grouped = valid.groupby(bins, observed=True)
    deciles: list[dict[str, Any]] = []
    order = sorted(grouped.groups.keys(), key=_bin_key)
    for b in order:
        g = grouped.get_group(b)
        deciles.append({
            "bin": str(b),
            "n": int(len(g)),
            "resid_mean": float(g["resid_home"].mean()),
            "p_mkt_home_mean": float(g["p_mkt_home"].mean()),
            "home_win_rate": float(g["home_win"].mean()),
            "roi_home": float(g["roi_home"].mean()),
            "roi_fade": float(g["roi_fade"].mean()),
        })

    roi_fade_top = deciles[-1]["roi_fade"] if deciles else 0.0
    roi_home_bottom = deciles[0]["roi_home"] if deciles else 0.0
    # Detección: ambos extremos del residuo rentables con margen > 5%.
    # (el residuo alto = mercado sobrevalorando el lado local → fadear;
    #  residuo bajo = mercado infravalorando → tomar el local)
    overreaction = bool(n >= 500 and (roi_fade_top + roi_home_bottom) > 0.05)
    detalle = (
        f"n={n}; roi_fade decil superior={roi_fade_top:.4f}; "
        f"roi_home decil inferior={roi_home_bottom:.4f}"
    )

    return {
        "meta": {
            "league": league,
            "n": int(n),
            "window": int(window),
            "min_train": int(min_train),
            "odds_source": odds_home,
            "reference": _REFERENCE,
        },
        "verdict": {"overreaction": overreaction, "detalle": detalle},
        "corr": {"pearson": corr_p, "spearman": corr_s},
        "deciles": deciles,
    }


# ── CLI ───────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diag overreaction cuota-vs-forma")
    parser.add_argument("--league", default="laliga")
    parser.add_argument("--window", type=int, default=DEFAULT_WINDOW)
    parser.add_argument("--min-train", type=int, default=DEFAULT_MIN_TRAIN)
    parser.add_argument("--out", default=None, help="ruta JSON de salida")
    args = parser.parse_args(argv)

    path = Path("data/processed") / f"matches_{args.league}.parquet"
    if not path.exists():
        logger.error("No existe %s", path)
        return 2
    df = pd.read_parquet(path)
    report = run_overreaction_report(
        df, league=args.league, window=args.window, min_train=args.min_train,
    )
    out = Path(args.out) if args.out else Path("reports") / f"overreaction_{args.league}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    v = report["verdict"]
    p = report["corr"]["pearson"]
    s = report["corr"]["spearman"]
    p_str = "NA" if p is None else f"{p:.4f}"
    s_str = "NA" if s is None else f"{s:.4f}"
    print(f"overreaction({args.league}): n={report['meta']['n']} "
          f"| pearson={p_str} spearman={s_str}")
    print(f"  verdict: overreaction={v['overreaction']} — {v['detalle']}")
    t = report["deciles"][-1] if report["deciles"] else None
    b = report["deciles"][0] if report["deciles"] else None
    if t:
        print(f"  decil max resid: n={t['n']} roi_fade={t['roi_fade']:.4f}")
    if b:
        print(f"  decil min resid: n={b['n']} roi_home={b['roi_home']:.4f}")
    print(f"  guardado: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
