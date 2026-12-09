# MODEL-056 — Reducir ΔBrier vs mercado: features candidatas

- **Ticket GEAS:** `e5e01fb5-0eb2-4cda-98fd-783d561cdd4c`
- **Fecha:** 2026-11-23
- **Reproducible:** `uv run python experiments/model_056_residual_features.py`
  → `reports/model_056_residual_features.json`
- **Alcance:** diagnóstico; no conecta nada.

## Hipótesis

Tres features de las de mayor importancia y relacionadas con el gap de
resolución de PAPER-044 —`f_domain_xg_diff_trend`, `f_oa_rolling_xga_home` y
`f_attack_strength_away`— aportan información incremental sobre las
probabilidades del mercado y reducen el ΔBrier OOS.

**Refutación:** si el Brier/log-loss del mercado + features no baja, las
features no aportan y no se conectan.

## Datos y método

- 5.759 partidos de LaLiga con features y `f_prob_mkt_*`.
- Walk-forward por fechas (3 folds expansivos).
- Baseline: `f_prob_mkt_home/draw/away`.
- Test: baseline + las 3 candidatas en regresión logística multinomial con
  imputación y escalado.

## Resultados OOS

| Métrica | Mercado | Mercado + 3 features | Δ (test − mercado) |
|---|---:|---:|---:|
| Brier 1X2/3 | **0,570997** | 0,571681 | **+0,000684** |
| Log-loss | **0,961611** | 0,962840 | **+0,001228** |

El ΔBrier es positivo en 2 de 3 folds y el Δlog-loss positivo en 2 de 3: las
features **empeoran** las scoring rules propias. El fold 3 mejora ligeramente,
pero no compensa la media.

## Decisión

**No se conecta.** Las tres candidatas no aportan información incremental
sobre el mercado; el ΔBrier/log-loss OOS empeora. **Impacto: no aplica / no
medible** — resultado negativo documentado.

## Enlaces

- `experiments/model_056_residual_features.py`
- `reports/model_056_residual_features.json`
- `tests/test_model_056.py`
- `docs/papers/PAPER-044.md` · `reports/paper044_brier_decomposition.json`
