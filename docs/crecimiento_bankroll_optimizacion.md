# Maximizar el crecimiento del bankroll: síntesis de literatura y práctica profesional

> Documento de soporte para el objetivo del usuario: **que un bankroll de 100 € crezca lo
> máximo posible a largo plazo**. Consolida la bibliografía descargada en `docs/papers/`
> y la práctica convergente de apostadores profesionales. La nota de conocimiento
> asociada está en `.vvault/05_INFORMACION/papers/crecimiento_bankroll_kelly.md`.

## 1. La teoría: el criterio de Kelly maximiza el crecimiento logarítmico

Para apuestas binarias con probabilidad estimada `p` y cuotas europeas `θ`, la fracción
de bankroll que maximiza la tasa de crecimiento esperado del logaritmo de la riqueza es

```
f* = (p·θ − 1) / (θ − 1) = edge / (θ − 1)
```

- **Kelly (1956)**, "A New Interpretation of Information Rate" — maximiza el crecimiento
  geométrico a largo plazo; es competitivamente óptimo.
- **Thorp (2007)**, "The Kelly Criterion in Blackjack, Sports Betting, and the Stock Market"
  — tabla de probabilidad de duplicar antes de mitad según la fracción.

## 2. Por qué la fracción óptima real es menor que Full Kelly

La literatura es unánime: **con edge pequeño (1-3%) y estimado con error, Full Kelly es
demasiado agresivo**. La fracción óptima real es **0.20-0.30 de Full Kelly**.

| Fuente | Hallazgo |
|---|---|
| MacLean, Thorp & Ziemba (2010) | Sub-apostar es cuadrático (suave); sobre-apostar es exponencial (ruina). A 2×Kelly el crecimiento esperado es **cero**; a 3× es negativo. Quarter-Kelly retiene ~44-50% del crecimiento con drawdown ~20% en vez de ~50%. |
| Baker & McHale (2013) | Kelly con *shrinkage* por varianza de `p`: el raw Kelly sobreestima la apuesta óptima con incertidumbre. |
| Chu, Wu & Swartz (2018) | Kelly Bayesiano (prior en `p`) da fracciones ~37-45% del Full Kelly para edge 2-3%. |
| Uhrín et al. (2021, arXiv 2107.08827) | Kelly fraccional **adaptativo** es la opción práctica más robusta; mejor staking supera a mejor modelo. |

## 3. Qué hacen los apostadores profesionales (convergencia)

- **Riesgan 1-3% del bankroll por apuesta** (rango 1-2% más citado), con Kelly fraccional
  (Half/Quarter), no Full Kelly.
- **El CLV contra el cierre de Pinnacle es la única métrica real de skill**: valida si el
  edge es genuino y sostenible. Solo el 2-3% logra CLV positivo sostenido; un CLV +2-3%
  → ROI positivo a largo plazo.
- **Disciplina**: límites de pérdida diaria/semanal, recálculo periódico (mensual) de la
  unidad, registro completo de cada apuesta, no perseguir pérdidas.
- **Línea de cierre de Pinnacle como gold standard** para comparar tus precios.

## 4. Implicación para edgebet

El sistema **ya está calibrado según la literatura**:

| Práctica | Estado en edgebet |
|---|---|
| Kelly fraccional 0.20-0.30 | ✅ Quarter Kelly (0.25) — dentro del rango óptimo |
| Kelly adaptativo por CLV | ✅ `adaptive_kelly_fraction` |
| Penalización por incertidumbre | ✅ `kl_stake_scale` (Vecer 2024: edge = D_KL modelo‖mercado) |
| Cap de stake 1-3% | ✅ `max_stake_pct=0.03` |
| Cap de exposición total | ✅ 15% |
| Validación por CLV | ⏳ PIPELINE-002 (pendiente) |
| Habilitar favoritos solo si el CLV confirma edge | ✅ GROWTH-001 (gate de CLV para zonas indicativas) |

**Conclusión operativa:** el cuello de botella para "hacer crecer los 100 €" **no es el
sizing** (ya óptimo) **sino la selección** (el último scan dio 0 señales viables). El
apalancamiento con mayor respaldo es **validar por CLV los edges genuinos** (PIPELINE-002)
y **habilitar de forma progresiva los favoritos en zonas no-significativas cuando el CLV
los confirme** (GROWTH-001 + BADZ-002).

## 5. GROWTH-003: Risk-Constrained Kelly (Boyd 2016) — Resultados

### Implementación

`kelly_risk_constrained()` en `edgebet/risk/kelly.py` implementa el marco de
Busseti, Ryu & Boyd (2016) para optimizar la fracción de Kelly con restricción
de riesgo. La función resuelve:

```
max_f  G(f) − λ · R(f)
```

donde:
- `G(f) = E[log(1 + f·X)]` es la tasa de crecimiento logarítmico
- `R(f)` es la medida de riesgo normalizada del drawdown del bankroll
- `λ` es el parámetro de aversión al riesgo (adimensional)

Normalización:
- `R_norm(f) = R(f) / R(f_kelly)`, donde `f_kelly` es la fracción de Kelly clásica
  de la secuencia observada. Así `R_norm(f_kelly) = 1.0`.
- `λ=0` recupera Kelly puro; `λ=1` equilibra crecimiento y riesgo; `λ>1` privilegia
  reducción de riesgo.

Medidas de riesgo disponibles:
- `max_drawdown` (default): drawdown máximo de la trayectoria del bankroll (determinista, rápido).
- `cvar_drawdown`: CVaR (Expected Shortfall) del drawdown por bootstrap (como en Boyd §4.1).

### Resultado de la evaluación comparativa

Comparación sobre `reports/audit_bets_history/*.csv` (1053 apuestas, 8 ligas).
Se evalúa solo λ>0 porque λ=0 equivale a Kelly puro (baseline ya conocido).

Conclusión: **NO_SUPERA**. Con el edge global observado (win_rate 45.4%, odds
media 2.67, Kelly full ≈ 0), el óptimo de Boyd colapsa al stake mínimo (0.5%):
todos los λ>0 dan f*=0.5% con growth negativo (-0.000082). El drawdown menor
(31.4% vs 85.5% del baseline) es simplemente el efecto de no apostar apenas,
no una gestión de riesgo superior: la restricción de Boyd no demuestra ventaja
sobre el Kelly fraccional 10% con cap 3% en estos datos.

| Métrica | Kelly Fraccional 10% (baseline) |
|---|---|
| Fracción media por apuesta | 1.18% |
| Growth rate por apuesta | -0.001232 |
| Max drawdown | 85.5% |
| Bankroll final (1000€) | 273€ |

La función `kelly_risk_constrained()` queda disponible como opción configurable
pero **NO se activa en producción**. Re-evaluar cuando haya más apuestas OOS con
edge positivo sostenido.

### Resultados por liga (generados con el script de evaluación)

Para obtener la tabla desglosada por liga de forma reproducible:

```bash
uv run python edgebet/risk/eval_risk_constrained.py --per-league
```

La salida se guarda automáticamente en `reports/growth_risk_constrained.json`
(bloque `per_league`). No se reportan resultados fijos aquí porque dependen del
estado actual de los CSVs en `reports/audit_bets_history/` y cambian cuando se
liquidan nuevas apuestas.

Los resultados detallados se guardan en `reports/growth_risk_constrained.json`.

## 6. Referencias descargadas (docs/papers/)

- `kelly_1956_original.pdf` — Kelly (1956)
- `thorp_kelly_2007.pdf` — Thorp (2007)
- `maclean_thorp_ziemba_good_bad_kelly.pdf` — MacLean, Thorp & Ziemba (2010)
- `chu_wu_swartz_2018_modified_kelly.pdf` — Chu, Wu & Swartz (2018)
- `uhrin_2021_sports_betting_strategies.pdf` — Uhrín et al. (2021)
- `busseti_boyd_2016_risk_constrained_kelly.pdf` — Busseti, Ryu & Boyd (2016)
- `jacot_mochkovitch_2023.pdf` — Jacot & Mochkovitch (2023)
