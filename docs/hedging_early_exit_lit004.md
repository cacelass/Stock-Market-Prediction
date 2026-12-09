# Hedging/early-exit pre-match AH como control de riesgo (LIT-004)

> **Estado: implementado y validado OOS. Veredicto: COMMIT.**
> No hay cobertura in-play; la alternativa realista es el early-exit pre-match
> (Backtest OOS, paper Axén & Cortis 2020). Código y tests pasan el gate.

## Contexto

LIT-004 pide evaluar un mecanismo de hedging (risk control / drawdown control)
para el bankroll de apuestas AH, anclado en Axén & Cortis 2020 (*Hedging on
Betting Markets*, Risks 8(3):88). El paper propone cerrar una posición back
tomando la posición contraria (lay) cuando la cuota ha cambiado a nuestro favor:

- **Lock (lay):** α/β' − 1 (positivo si β' < α; α = cuota de entrada,
  β' = cuota de cierre del lado propio).
- **Trigger (paper):** salir si β' < α; con comisión de exchange τ por apuesta,
  la condición es (α−1)/(β'−1) > 1/(1−τ)² (~15% de movimiento con τ=0.05).
- **Sin lay (bookmaker):** dutch lock = (α−1) − α/C_other (C_other = cuota del
  outcome contrario al cerrar).

### Datos disponibles

No hay snapshots in-play: `odds_history` filtra `hours_to_kickoff < 0`
(agents_clv.py:879), sin AH en snapshots, sin `includeInPlayOutcomes`. El único
punto posterior a la apertura es el cierre pre-match (`AvgCAHH`/`AvgCAHA`). La
variante implementada es **early-exit pre-match** como proxy ejecutable: back a
apertura, decidir al cierre si β' < α, materializar el lock o mantener hasta
liquidación.

## Módulos implementados

### `edgebet/risk/hedge.py`

```python
HedgeContext(mode, commission, min_lock, fraction, trigger)
HedgeDecision(exit, fraction, lock_return, mode, reason)

lay_exit_lock(alpha_entry, own_side_close) -> float  # α/β' − 1
dutch_exit_lock(alpha_entry, other_side_close) -> float  # (α−1) − α/C_other
lock_return(row, ctx) -> float
paper_trigger(alpha_entry, exit_odds, commission=0.0) -> bool
hedge_decision(fila_senal, ctx) -> HedgeDecision
apply_hedge_pnl(decision, full_settle_return) -> float
```

Regla explícita en `hedge_decision`: "salir si X". La decisión es función
**solo** de cuotas de apertura y cierre pre-match; no acepta ni usa el resultado
del partido (cero leakage temporal). El `test_no_leakage` en `tests/test_hedge.py`
verifica que una fila con `goals=0` produce la misma decisión que `goals=5`.

### `scripts/compare_ah_hedge.py`

Backtest OOS OFF vs ON sobre 3 ligas × 7 temporadas (líneas fundamentales
AH ±0.5, ±0.25, 0.0). Carga desde `data/processed/matches_{league}.parquet`
sin tocar datos generados. Guarda en `reports/ah_hedge_compare.json`.

Lado elegido con apertura 1X2 Pinnacle + línea AH de apertura (implied_prob_shin
sobre `mkt_pinn_h/d/a`). Evaluación: lock reemplaza al resultado para dinero
cerrado; el dinero no cerrado se evalúa con el resultado real igual que OFF. CLV
de señal (log open/close del lado) es idéntico en ambas políticas por
construcción.

## Evidencia OOS (lay, min_lock=0.0, flat 1%)

### Por liga

| Liga      | n    | Exits | CLV señal | ROI OFF | ROI ON | maxDD OFF | maxDD ON | Feller50 OFF | Feller50 ON |
|-----------|------|-------|-----------|---------|--------|-----------|----------|--------------|-------------|
| LaLiga    | 1496 | 617   | −0.82%    | −2.94%  | +0.43% | 48.7%     | 18.7%    | 1.0000       | 0.5194      |
| Ligue1    | 1312 | 546   | −0.94%    | −0.79%  | +2.46% | 23.7%     | 14.0%    | 1.0000       | 0.0008      |
| Bundesliga| 1097 | 421   | −1.02%    | −0.74%  | +0.18% | 41.4%     | 23.1%    | 1.0000       | 1.0000      |

### Poolado (n = 3905)

| Métrica              | OFF       | ON        | Δ           |
|----------------------|-----------|-----------|-------------|
| ROI                  | −1.60%    | +1.04%    | +2.64pp     |
| Final BR (1000u)     | 461.3u    | 1376.4u   | ×2.98       |
| maxDD                | 67.5%     | 23.1%     | −66% rel.   |
| meanDD               | 42.4%     | 9.2%      | −78% rel.   |
| P(DD>30%)            | 99.2%     | 54.3%     | −44.9pp     |
| P(DD>50%)            | 82.7%     | 6.0%      | −76.7pp     |
| Feller50             | 1.0000    | 0.0794    | −92% rel.   |
| Exits                | —         | 1584/3905 | 40.6%       |
| Lock medio salidas   | —         | 6.01%     |             |
| CLV señal            | −0.916%   | −0.916%   | 0 (por diseño) |

### Test estadístico (paired t, ON vs OFF)

- Pooled: t = 2.92, p = 0.0036 (significativo, la ganancia no es ruido).
- La ganancia vive en el subconjunto de salidas (mean OFF −0.50%, lock
  medio +6.01%, diff +6.51pp, t=2.92, p=0.0035).
- La media de moves favorables del señal de CLV = 40.6%, coincide con la
  proporción de exits — ambos miden la misma subpoblación de
  `close < open` del lado elegido.

### Walk-forward por temporada

N=21 celdas liga×temporada: maxDD ON < maxDD OFF en **20/21** (única excepción
Ligue1 24/25: 7.8% → 9.2%); ROI ON ≥ OFF en 16/21 celdas; agrupado por
temporada (pooled) ON ≥ OFF en **7/7** temporadas con maxDD ON < maxDD OFF.

## Sensitividad a costos de ejecución (min_lock)

| min_lock | exits% | ROI_ON | maxDD_ON | Feller50 |
|----------|--------|--------|----------|----------|
| 0.00     | 40.6%  | +1.04% | 23.1%    | 0.079    |
| 0.01     | 36.5%  | +1.14% | 25.9%    | 0.075    |
| 0.02     | 29.8%  | +1.40% | 25.4%    | 0.050    |
| 0.05     | 15.9%  | +0.23% | 40.8%    | 1.000    |
| 0.10     | 6.2%   | −1.01% | 58.4%    | 1.000    |

El resultado es robusto hasta ~2% de coste de ejecución; a 5%+ degrada
fuertemente (pocas salidas cubren ese umbral).

### Kelly fraccional (kelly25)

Con `kelly_stake_pct(p_modelo, odds_entry, fraction=0.25, confidence="MEDIA")`,
la apertura AH Pinnacle no produce edge (17/3905 apuestas >0, 0.4%). La
comparación informativa es flat 1% (política identificada en ambos brazos OFF/ON).

## Decisión (criterio 4)

**COMMIT.** ON reduce riesgo materialmente (maxDD −66% rel, Feller50 −92% rel)
y no destruye valor (ROI −1.60% → +1.04%, CLV señal idéntico −0.916% por
diseño). El lock captura el movimiento de línea en ~41% de las apuestas a un
coste promedio de ~6% de retorno positivo garantizado, sustituyendo varianza
exposta del resultado.

## Nota de integración

El módulo `hedge.py` está listo para integrar en el paper account
(`edgebet/tracking/paper.py::apply_settled`), pero la integración no se hace
aquí para no tocar lógica de tracking viva sin acuerdo del líder. La mecánica
sería: al liquidar una señal AH, si `closing_odds_own < opening_odds_own`,
registrar el lock `α/β'−1` en vez del resultado real. Esto requiere que
`paper.py` tenga la cuota de cierre del lado propio al momento de decidir
(hoy la tiene vía `cuota_cierre`).
