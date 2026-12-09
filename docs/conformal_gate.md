# Conformal gate (MODEL-048)

Estado y evidencia del gate de Conformal Prediction en el sistema desplegado:
`reports/edge_config.json._betting_params.use_conformal_gate`.

> **AVISO DE DESACTUALIZACION (2026-10-11, DOCS-001):** los numeros de las
> secciones "Evidencia" y "Decision" reflejan el backtest OOS del 2026-09-07.
> Tras la regeneracion de octubre de `reports/audit_bets_history/*.csv`, los
> agregados actuales NO reproducen esas cifras: n=1171 (125 filas sin cierre),
> yield total −6.57%, conformal_ok=True n=211 (0 con odds>3.5). La decision de
> activar el gate se mantiene vigente; cualquier lectura nueva debe recalcular
> baseline/gated con `scripts/pooled_conformal_clv.py`.

## Qué hace el gate

Cuando está **activo**, el scan excluye señales cuya predicción conformal no
aísla la clase apostada como singleton:

```python
# edgebet/cli/scan.py (task_scan, bloque "Conformal gate"; predicado
# extraído a _conformal_gate_passes)
_conformal_gate_ok = _conformal_gate_passes(
    ctx.use_conformal_gate_scan,
    pred.get("conformal_set_size"),
    pred.get("conformal_singleton_class"),
    {"Local": "home", "Empate": "draw", "Visitante": "away"}[outcome],
)
```

- Con `set_size == 1` (el ConformalCalibrator aísla una única clase con
  cobertura garantizada) y la clase aislada == outcome → la señal pasa.
- Con `set_size > 1` (no hay clase aislada) o singleton distinto del outcome
  → la señal se excluye de `viable`.
- Con el flag apagado, sin conformal en el modelo (`set_size is None`) o sin
  singleton, no se filtra por este criterio (comportamiento histórico).

La misma lectura del flag alimenta el mercado 1X2 del backtest/audit vía
`edgebet/betting/ev_calculator.py::use_conformal_gate()`
(`_build_market`, `_conformal_ok = conformal_ok or not use_conformal_gate()`).

El modelo conformal (`ConformalCalibrator`, split-conformal sobre un holdout
temporal del proxy con garantía de cobertura) se entrena en `train_clean` y se
guarda como `models/{modelo}_conformal.joblib`; el scan lo carga a través de
`model_dict["conformal"]`.

## Estado verificado (2026-09-07)

- Flag en la config desplegada: `reports/edge_config.json:56`
  (`_betting_params.use_conformal_gate`).
- Valor ANTES de MODEL-048: `false`.
- Dónde se lee:
  - `edgebet/cli/scan_part2.py:560-562` → `ctx.use_conformal_gate_scan`
    (default `False` si falta el campo).
  - `edgebet/betting/ev_zones.py::use_conformal_gate()` (antes en
    `ev_calculator.py`; la fachada lo re-exporta;
    re-exportada por la fachada `ev_calculator`).
- Modelos de las ligas desplegadas (cron: `laliga,laliga2`):
  - `laliga` → `edgebet_model_clean` (`has_conformal: true`).
  - `laliga2` → fallback multi-liga
    `edgebet_model_bundesliga_laliga_laliga2_ligue1_premier_seriea`
    (`has_conformal: true`).

El gate puede operar en producción: los dos modelos que cargan las ligas del
cron tienen conformal entrenado.

## Evidencia (pooled OOS, 8 ligas)

Comparación honesta sobre el backtest OOS ya persistido en
`reports/audit_bets_history/*.csv` (columna `conformal_ok`, generada por el
propio audit con ConformalCalibrator por liga; ver `scripts/pooled_conformal_clv.py`):

```
uv run python scripts/pooled_conformal_clv.py
```

| Métrica | Baseline (sin gate) | Gated (singleton) | Δ |
|---|---|---|---|
| n apuestas | 1053 | 214 (20%) | −80% volumen |
| Yield realizado | +1.46% | +1.75% | +0.29pp |
| CLV medio | −3.29% | −2.14% | +1.15pp |
| Win rate | 45.4% | 57.5% | +12.1pp |
| Staked | 19194.4 | 4273.9 | |

Por liga desplegada:
- `laliga`: baseline −2.63% (n=161) → gated −1.98% (n=73) — mejora +0.65pp.
- `laliga2`: baseline −2.15% (n=64) → gated n=2 (<30, no reportable solo).

## Decisión: ACTIVAR (2026-09-07)

La evidencia NO degrada; mejora la calibración de la selección:

1. CLV pasa de −3.29% a −2.14% (+1.15pp) con n=214 gateada (≥30, fiable).
2. Yield +1.46% → +1.75% y win rate +45.4% → +57.5%.
3. El gate excluye exactamente las señales no-singleton (no cubiertas por el
   conformal), que es el propósito del filtro.
4. laliga (liga principal desplegada) también mejora (+0.65pp) con n=73.

Por tanto se **activa** `_betting_params.use_conformal_gate: true` en
`reports/edge_config.json`. El cambio es config-only: el scan ya leía el flag
en cada ejecución, y el flujo está cubierto por
`tests/test_conformal_gate.py` (predicado + carga de config + modelos con
conformal + `_dc_probs_calibrated` no rompe con gate activo).

Nota de interpretación: el CLV sigue siendo negativo incluso gateado (−2.14%);
el gate mejora la calibración relativa de lo que se apuesta, no convierte el
sistema en CLV positivo. Mantener el seguimiento en el próximo pooled CLV antes
de cualquier relajación de los otros filtros.

## Re-evaluación con tune-500 (RISK-007, 2026-09-16)

El `make audit LEAGUES=laliga,premier` se re-ejecutó el 2026-09-16 16:29 con
los modelos y params del tune-500 (el audit lee `optuna_ensemble` vía
`load_ensemble_params`, misma config que producción) y regeneró
`reports/audit_bets_history/{laliga,premier}.csv`. El audit NO toca
`_betting_params.use_conformal_gate` (config intacta durante la corrida).

Foco del ticket: backtest **gated vs ungated con probs tune-500**, solo
**laliga+premier test 2526** (n=50, gated=20, ungated=30).

| Métrica (2526, laliga+premier) | Baseline (n=50) | Gated (n=20) | Ungated (n=30) |
|---|---|---|---|
| CLV medio (CI95 bootstrap) | +1.04% [−0.11%, +2.44%] | **+2.15%** [+0.80%, +3.66%] | +0.30% [−1.37%, +2.13%] |
| Yield | −35.6% | **−1.9%** | −58.0% |
| P(ΔCLV gated−ungated > 0) | — | 95.1% | — |
| ΔYield gated−ungated (CI95) | — | **+56.5pp** [+17.9, +95.8] | — |

Por liga desplegada en 2526: `laliga` baseline +0.27% → gated +1.29% (n=10);
`premier` +1.74% → gated +3.01% (n=10).

## Decisión: MANTENER gate ON (2026-09-16, RISK-007)

1. El gate sigue siendo **neto positivo** con tune-500: P(ΔCLV>0)=95.1% y el
   subconjunto gateado es el único con CLV significativamente positivo en el
   test 2526 (CI excluye 0). El yield gateado (−1.9%) es órdenes de magnitud
   mejor que el ungated (−58%).
2. El gate filtra exactamente las señales no-singleton (faltas de cobertura
   conformal) que concentran la mala selección: 30 de 50 picks en 2526 eran
   no-singleton y arrastran yield −58%.
3. Umbral óptimo: se mantiene `set_size == 1` y singleton == outcome
   (predicado `_conformal_gate_passes`); es el criterio con cobertura
   garantizada y el analizado en todos los pooled CLV previos (n=214 → 43 →
   20 en 2526). No hay evidencia para relajarlo a `set_size <= 2`.
4. Sin cambio de config: `use_conformal_gate: true` se mantiene. Las señales
   que ahora no pasan el gate son consistentemente peores que las que pasan;
   aflojar el gate maximizaría volumen con peor calidad de selección.

Pequeño tamaño de muestra (n=50 en el test 2526): el CLV positivo del gateado
y la P(Δ>0) son una señal pero no una apuesta firme; se re-evaluará de nuevo en
el próximo pooled CLV con más jornadas de la temporada 2526.
