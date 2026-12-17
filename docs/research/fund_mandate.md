# Mandato de fondo (FUND-001): universo, horizonte, benchmark y límites de riesgo

Fecha: 2026-12-15 (D1–D11 aprobadas 2026-12-17)
Estado: **APROBADO por el usuario** (2026-12-17): la sección 7 recoge D1–D11
en vigor. Los valores siguen siendo revisables con una nueva decisión
explícita del usuario.
Ticket: `FUND-001` en `harness/featureslist.json` («Documento de mandato con
benchmark y limites cuantitativos»; «criterio de promocion/no-promocion
definido»; «alineado con reportes OOS existentes»).
Base documental: `docs/research/orientacion_fondos_inversion.md` (borrador
2026-12-11) y `docs/research/model_improvement_report.md` (evidencia OOS,
passes 1–3, 2026-12-11). Toda cifra de rendimiento citada procede de esos
informes o de los informes que ellos citan; no se ha inventado ninguna.

> **Estado actual en una frase: el sistema NO cumple los criterios de
> promoción de la sección 4 y no los cumplía con la evidencia disponible al
> redactar este mandato.** El detalle está en la sección 5. Esto se dice sin
> ambigüedad porque de ello dependen capital, sizing y comunicación externa.

---

## 1. Mandato

### 1.1 Rol del sistema

- **Research / soporte a la decisión y risk analytics. NO ejecución
  automática y NO claim de alpha.** Es la orientación ya fijada en
  `docs/research/orientacion_fondos_inversion.md` («no vender “alpha” ni
  señales de ejecución automática», línea 8) y se mantiene hasta superar la
  puerta de la sección 4.
- Lenguaje obligatorio hacia terceros: «research/educativo, no
  asesoramiento» (misma fuente, línea 20). Ningún backtest in-sample puede
  usarse como claim (el in-sample de `reports/backtest/backtest_report.md`
  fue invalidado como overfit por `VIABILIDAD.md`, según
  `model_improvement_report.md` línea 28).

### 1.2 Universo

Los 7 tickers del catálogo `config/tickers.yaml`, que son los mismos 7 de
todos los informes OOS citados:

| Ticker | Inicio test OOS (rerun pass 1) |
|---|---|
| AAPL | 2020-12-03 |
| MSFT | 2020-12-03 |
| GOOGL | 2020-12-03 |
| AMZN | 2020-09-09 |
| META | 2022-07-18 |
| TSLA | 2021-12-20 |
| NVDA | 2020-12-03 |

Fuente: tabla de rerun en `docs/research/model_improvement_report.md`
línea 63 (y detalle por ticker, líneas 56–62).

Hecho de concentración que el mandato debe reconocer: los 7 son mega-cap
tecnológicos de EE. UU. El universo es, por construcción, una apuesta
temática concentrada, no una cartera diversificada por sectores. Ampliar el
él es decisión del usuario (sección 7, D9); este mandato no lo hace.

### 1.3 Horizonte y señal

- Target del modelo: binario, «sube >2% en 5 días hábiles»
  (`inversion/data/make_dataset.py` líneas 16–18:
  `TARGET_HORIZON_DAYS = 5`, `TARGET_THRESHOLD = 0.02`).
- La señal es por tanto una probabilidad de que el precio suba más de un 2%
  en los siguientes 5 días hábiles, comparada con un umbral por ticker
  calibrado en train (en el rerun pass 1 los umbrales oscilaron entre 0.51
  y 0.61; `model_improvement_report.md` líneas 56–62).
- Advertencia de estabilidad (relevante para el mandato): con el mismo
  código sin cambios funcionales, los umbrales se movieron entre la baseline
  almacenada y el rerun (p. ej. AMZN 0.68 → 0.52, AAPL 0.58 → 0.54;
  `model_improvement_report.md` línea 80). Todo umbral usado en paper o en
  producción debe quedar fijado y versionado antes de la ventana evaluada
  (sección 6); recalibrar a mitad de ventana invalida la ventana.

### 1.4 Benchmark

Benchmark primario, único válido para promoción:

1. **Cartera buy & hold equal-weight de los mismos 7 tickers**, en la misma
   ventana temporal, con la misma convención de costes nula para el
   benchmark (es buy & hold: no rota). Rebalanceo: **ninguno tras la compra
   inicial** (buy & hold puro) salvo decisión contraria del usuario
   (sección 7, D8).
2. **Buy & hold por ticker**, para el criterio 4/7 de la sección 4.

Referencia numérica vigente (rerun pass 1, `model_improvement_report.md`
líneas 56–63): cartera buy & hold **281,23 %** frente a **60,79 %** de la
estrategia; por ticker, NVDA buy & hold 1.237,65 %, META
258,52 %, GOOGL 222,02 %, AAPL 111,28 %, MSFT 80,90 %, AMZN 29,54 %,
TSLA 28,66 %. La baseline almacenada anterior daba 281,70 % vs 77,50 %
(línea 21): el signo de la brecha es el mismo en ambas mediciones.

La ventana de cada ticker difiere (META y TSLA empiezan más tarde; tabla de
1.2). Comparar contra una ventana distinta de la evaluada está prohibido por
este mandato; de ahí el requisito de ventana/dataset fijados de la
sección 6.

### 1.5 Costes de referencia

La medición OOS vigente usa 0,1 % de comisión + 0,05 % de slippage por lado
(`model_improvement_report.md` línea 10), es decir **0,15 % por lado,
0,30 % por round-trip** en el peor caso de entrada+salida. Todo criterio de
promoción de este mandato se evalúa **neto** de al menos esos costes. Si los
costes reales de ejecución fueran mayores, se usan los reales (decisión D7).

---

## 2. Límites cuantitativos de riesgo (PROPUESTOS)

Todos los números de esta sección son **PROPUESTOS pendientes de aprobación**
(sección 7). Se proponen anclados, cuando existe, en constantes ya presentes
en el repo, y se justifica cada uno frente a la evidencia OOS. Que la
estrategia actual incumple varios es precisamente el diagnóstico: los
límites describen el mandato, no el comportamiento histórico.

### 2.1 Sizing

| Límite | Valor PROPUESTO | Justificación / ancla |
|---|---|---|
| Riesgo por operación | ≤ 2 % del NAV arriesgado por posición | Constante ya existente: `risk_per_trade = 0.02` en `inversion/trading/risk.py` línea 11. |
| Kelly | ≤ 0,25 × Kelly completo **y** posición resultante ≤ 10 % del NAV a la entrada; el menor de ambos manda. Si la calibración no cumple la sección 4 (slope fuera de [0,7; 1,3]), **Kelly = 0**: prohibido dimensionar desde probabilidades no calibradas. | La calibración actual es slope 0,162 (IC −0,009 a 0,329; `model_improvement_report.md` línea 26): las probabilidades están mal calibradas de forma significativa, así que hoy cualquier Kelly derivado de `p` carece de base. El cap 0,25× es la mitigación estándar mientras la calibración no sea fiable. |
| Vol-target de cartera | Volatilidad ex-ante objetivo 10 % anualizada; desriesgo lineal por encima del objetivo; sin entradas nuevas si la vol realizada 20d supera 15 % anualizada | PROPUESTO sin ancla en los informes: ningún informe OOS cita una vol-target histórica. Requiere aprobación y método de cálculo (decisiones D2/D10). |

### 2.2 Exposición

| Límite | Valor PROPUESTO | Justificación / ancla |
|---|---|---|
| Exposición bruta | ≤ 100 % del NAV, solo largo, sin apalancamiento ni cortos | El flujo actual de backtest/paper es 100 % long/cash (`orientacion_fondos_inversion.md` línea 23). El mandato lo congela hasta nueva aprobación. |
| Por ticker | ≤ 15 % del NAV a la entrada; recorte obligatorio si la deriva pasiva supera el 20 % | El benchmark equal-weight da 1/7 ≈ 14,29 % por ticker; el cap 15 % admite esa paridad con tolerancia mínima. Sin cap, una sola posición (p. ej. la única ganadora a B&H, NVDA +1.237,65 % en la ventana) dominaría la cartera y contaminaría la comparación con el benchmark. |
| Sectorial | Sin límite adicional, con reconocimiento explícito de concentración: el universo es 100 % mega-cap tecnológico | No existe diversificación sectorial posible dentro del universo de 1.2. Fingir un límite sectorial sería cosmético; la decisión es del usuario (D9). |
| Correlación | Reportar semanalmente la correlación media móvil 60d entre posiciones abiertas; sin límite duro en esta propuesta | PROPUESTO: medir primero, limitar después con datos. Decisión D10. |

### 2.3 Drawdown

| Límite | Valor PROPUESTO | Justificación / ancla |
|---|---|---|
| Drawdown de cartera (mandato) | **−15 %** desde máximo histórico: halt (ver 2.5) | Constante ya existente: `MAX_DRAWDOWN_PCT = 0.15` en `inversion/monitoring/kill_switches.py` línea 32. |
| Alerta temprana | −10 % desde máximo: estado WARNING, sin entradas nuevas salvo excepción documentada | PROPUESTO, intermedio entre operación normal y el halt de −15 %. |
| Drawdown por ticker (observación) | Reporte obligatorio por ticker; sin límite duro propio en esta propuesta | Los MaxDD por ticker observados llegan a −61,14 % (TSLA, baseline) y −51,46 % (META) (`model_improvement_report.md` líneas 14–21): un límite por ticker útil tendría que decidirse con el usuario (D1). |

Contraste incómodo pero necesario: la cartera OOS registró MaxDD de
−37,66 % (baseline almacenada) y −41,24 % (rerun pass 1) (líneas 21 y 63).
**Bajo el mandato propuesto, la estrategia histórica habría saltado el halt
de −15 % más de dos veces.** El límite de −15 % es menor que el DD histórico
porque es una elección de riesgo del usuario, no una descripción del pasado;
si el usuario prefiere tolerar DD del orden histórico, debe decirlo (D1) y
el límite se reescribe antes de cualquier promoción.

### 2.4 Turnover y liquidez

| Límite | Valor PROPUESTO | Justificación / ancla |
|---|---|---|
| Coste por lado asumido | 0,15 % (0,1 % comisión + 0,05 % slippage) como suelo de medición | Método vigente de `viabilidad` (`model_improvement_report.md` línea 10). |
| Participación en liquidez | Ninguna orden > 1 % del volumen medio 20d (ADV20) del ticker ese día | PROPUESTO. Los 7 son valores muy líquidos a tamaño de paper, pero el límite hace el mandato escalable por NAV y auditable; el NAV destino es decisión D4. |
| Turnover diario | Volumen negociado ≤ 20 % del NAV en un día (unilateral) | PROPUESTO, coherente con un horizonte de señal de 5d: más rotación que eso contradice el horizonte. |
| Tenencia mínima | Horizonte de evaluación 5 días hábiles por señal; salida anticipada solo por kill-switch o límite de riesgo | PROPUESTO. Sale del propio target (`make_dataset.py` líneas 16–18). |

Como referencia de orden de magnitud, el rerun pass 1 ejecutó 151 trades de
cartera en ~5,5 años (línea 63): el turnover histórico no es el problema; el
problema es el retorno neto frente al benchmark, no el volumen.

### 2.5 Kill-switches (halt = sin entradas nuevas; las posiciones siguen el plan de salida documentado)

Anclados en las constantes ya implementadas en
`inversion/monitoring/kill_switches.py` (fail-safe: ante excepción en un
chequeo, halt por defecto; líneas 3–6 y 32–38):

| Disparador | Umbral PROPUESTO | Ancla |
|---|---|---|
| Drawdown de cartera | Halt a −15 % desde máximo; WARNING a −10 % | `MAX_DRAWDOWN_PCT = 0.15` (línea 32); el −10 % es propuesto. |
| Racha de pérdidas | WARNING a 5 pérdidas consecutivas; HALT a 10 | `CONSECUTIVE_LOSSES_WARN = 5`, `CONSECUTIVE_LOSSES_HALT = 10` (líneas 33–34). |
| Dato obsoleto | Halt si el dato para decidir tiene > 6 h de antigüedad a la hora de decisión | `STALE_DATA_HOURS = 6` (línea 36). Para barras diarias: si la última barra completada no está disponible en el deadline pre-cierre, halt (deadline exacto: decisión D6). |
| Modelo obsoleto | Alerta y reentrenamiento a > 7 días; HALT a > 14 días | `MODEL_STALE_DAYS = 7`, `MODEL_STALE_HALT_DAYS = 14` (líneas 37–38). |
| Deriva de calibración | HALT de sizing por probabilidad si el slope OOS rodante sale de [0,7; 1,3]; prohibido Kelly (2.1) en ese estado | PROPUESTO. Hoy el slope es 0,162 con IC −0,009 a 0,329 (`model_improvement_report.md` línea 26): el sistema nace en este estado. |
| Deriva predictiva | HALT de promoción si cualquier AUC walk-forward medio por ticker cae < 0,55 en la ventana evaluada | PROPUESTO. Hoy NVDA está en 0,501±0,036 y AAPL en 0,520±0,050 (línea 24). |
| Integridad | Cualquier excepción en monitorización o chequeo → HALT (fail-safe) | Diseño ya implementado (`kill_switches.py` líneas 3–6). |
| Levantar un HALT | Solo con evidencia de recuperación completa (frescura, integridad, modelo válido, sin errores críticos, validaciones OK) registrada en el ledger | `recovery_evidence` en `kill_switches.py` líneas 47–53. |

---

## 3. Criterios de no-promoción (cualquiera bloquea)

El sistema **no** podrá declararse «production candidate» si ocurre cualquiera
de estas cosas, aunque el resto de métricas sea favorable:

1. Retorno neto OOS ≤ benchmark equal-weight en la misma ventana (sección 4.1).
2. Sharpe neto por debajo del benchmark o por debajo del suelo absoluto de 4.2.
3. MaxDD de cartera fuera del mandato (−15 % propuesto) en OOS o en paper.
4. Calibración fuera de [0,7; 1,3] en la evaluación OOS/paper vigente.
5. Menos de 4/7 tickers batiendo su buy & hold neto.
6. Paper trading incompleto (< 12 semanas o < 100 señales resueltas, lo último
   que se cumpla; ver 4.5) o con cualquier señal no firmada pre-cierre.
7. Cualquier kill-switch en HALT sin evidencia de recuperación registrada.
8. Ventana, dataset, umbrales o costes modificados a mitad de la evaluación
   sin reiniciar el contador (la inestabilidad de umbrales entre baseline y
   rerun, línea 80 del informe, es exactamente el fallo que esto previene).
9. Claim externo de rentabilidad que no reproduzca la salida literal del
   comando de medición (regla «evidencia, no afirmaciones» de `AGENTS.md`).

---

## 4. Criterios de promoción a «production candidate» (PROPUESTOS)

Promoción exige cumplir **todos** los criterios 4.1–4.6 en la misma ventana
fijada y versionada. Son los criterios que `orientacion_fondos_inversion.md`
línea 37 dejó enunciados («OOS neto > benchmark ajustado por riesgo en
walk-forward y en paper-trading >= N semanas, con DD dentro de mandato y
calibración aceptable»), con N y los umbrales concretados aquí como
PROPUESTA.

### 4.1 Walk-forward OOS neto

- ≥ 5 folds walk-forward (el número ya usado en `reports/walk_forward.csv`,
  según `model_improvement_report.md` línea 24), con embargo entre train y
  test coherente con el horizonte de 5d (el gap de embargo exacto es
  decisión técnica D10).
- Retorno **neto** de costes (≥ 0,15 % por lado, sección 1.5) **> retorno del
  benchmark de 1.4 en la misma ventana y mismos folds**.

### 4.2 Ajuste por riesgo

- Sharpe neto de cartera ≥ Sharpe neto del benchmark + 0,10 **y** ≥ 0,80 en
  valor absoluto. (PROPUESTO. Hoy la cartera está en 0,48 tanto en la
  baseline como en el rerun, líneas 21 y 63; el Sharpe del benchmark no
  figura en los informes citados y deberá calcularse en la propia
  evaluación, no asumirse.)
- Sortino y Calmar reportados; sin suelo propio en esta propuesta (medir
  primero, D10).

### 4.3 Drawdown dentro de mandato

- MaxDD de cartera ≥ −15 % (no peor que el límite de 2.3) en cada fold
  agregado y en el conjunto de la ventana OOS.

### 4.4 Calidad predictiva y calibración

- AUC walk-forward medio ≥ 0,60 por ticker para promocionar ese ticker; ≥ 4/7
  tickers promocionales y ninguno < 0,55. (PROPUESTO. Hoy, de
  `reports/walk_forward.csv` según línea 24 del informe: solo GOOGL
  (0,626±0,055) llega a 0,60; NVDA 0,501 y AAPL 0,520 quedan por debajo de
  0,55.)
- Slope de calibración OOS dentro de [0,7; 1,3] con IC que no excluya el 1 de
  forma significativa, sobre ≥ 500 predicciones resueltas. (PROPUESTO. Hoy:
  0,162, IC −0,009 a 0,329, slope≠1 significativo; línea 26.)
- Al menos 4/7 tickers batiendo su buy & hold neto en la ventana.

### 4.5 Paper trading forward

- **≥ 12 semanas consecutivas** de paper trading con señales firmadas
  pre-cierre (sección 6), y **≥ 100 señales/entry ejecutadas en paper con
  su desenlace a 5d resuelto**; si a las 12 semanas no se llega a 100, se
  extiende hasta 26 semanas y, si aun así no se llega, no hay promoción.
  (PROPUESTO: concretiza el «>= N semanas» de la orientación, línea 37.)
- En esa ventana paper: retorno neto > benchmark de 1.4, Sharpe relativo
  según 4.2, MaxDD ≥ −15 %, calibración dentro de [0,7; 1,3] cuando haya
  ≥ 200 desenlaces resueltos (si no, calibración queda como criterio solo
  OOS, 4.4, y el paper sigue contando para el resto).
- Cero señales retroactivas, cero ajustes de umbral a mitad de ventana.

### 4.6 Gobernanza de la promoción

- La promoción la declara el usuario tras revisión del reviewer, con la
  salida literal de los comandos de medición pegada (nunca un resumen).
- Promocionar a «production candidate» autoriza como máximo una etapa de
  capital real reducido definida por el usuario (decisión D4); nunca
  ejecución automática sin los kill-switches de 2.5 cableados en el flujo
  real (brecha ya reconocida en la orientación, línea 23).

---

## 5. Estado actual frente al mandato: NO PROMOCIONADO

Veredicto con la evidencia de `docs/research/model_improvement_report.md`
(rerun pass 1, líneas 54–63, y baseline almacenada, líneas 12–21):

| Criterio (sección 4) | Umbral PROPUESTO | Evidencia actual | ¿Cumple? |
|---|---|---|---|
| Retorno OOS neto vs benchmark | > buy & hold EW (281,23 %) | 60,79 % (baseline: 77,50 % vs 281,70 %) | **NO** |
| Tickers que baten su B&H | ≥ 4/7 | 2/7 (baseline: 3/7) | **NO** |
| Sharpe absoluto | ≥ 0,80 y ≥ benchmark + 0,10 | 0,48 (idéntico en baseline y rerun) | **NO** |
| MaxDD cartera | ≥ −15 % | −41,24 % (baseline: −37,66 %) | **NO** |
| AUC medio por ticker | ≥ 0,60; ninguno < 0,55 | 0,501–0,626 (NVDA 0,501; solo GOOGL ≥ 0,60) | **NO** |
| Calibración (slope) | [0,7; 1,3] | 0,162 (IC −0,009 a 0,329) | **NO** |
| Paper forward firmado | ≥ 12 sem. y ≥ 100 señales | No evidenciado en los informes; figura como brecha (orientación líneas 23–27; será FUND-002) | **NO** |

Conclusión que se mantiene de los passes 1–3: sin edge OOS demostrado, sin
mejora atribuible a los cambios recientes (líneas 87–92, 125–127, 165–170) y
con calibración inutilizable para sizing. **Rol permitido hoy: research /
soporte a la decisión en paper. Capital real: 0 % bajo este mandato.**

Las vías realistas mientras tanto son las de la orientación (líneas 39–47):
tooling/research o track-record público auditado, nunca promesa de retorno.

---

## 6. Reporting, cadencia y auditabilidad (PROPUESTOS)

### 6.1 Señales firmadas pre-cierre

Cada señal de paper (y, si algún día, de producción) se registra **antes del
cierre** del día de decisión, en un ledger append-only con hash por registro:

- ticker, timestamp y zona horaria de decisión (la convención TZ/calendario
  es decisión D6; la orientación la deja en FUND-005, línea 34);
- probabilidad del modelo, umbral vigente versionado, decisión
  (entrar/no entrar) y sizing teórico según sección 2;
- versión de modelo, snapshot de datos (hash), commit de código y run-id;
- costes asumidos (≥ 0,15 %/lado) y precio de referencia observable.

Modificar o borrar un registro está prohibido; las correcciones se añaden
como registro nuevo que referencia al anterior.

### 6.2 Cadencia de reporting

| Frecuencia | Contenido mínimo |
|---|---|
| Diaria (automática) | Señales firmadas, estado de kill-switches (2.5), frescura de datos, incidencias. |
| Semanal | Informe paper: retorno neto vs benchmark EW de la semana, exposición por ticker vs caps, turnover, rachas, estado WARNING/HALT. |
| Mensual | «Investment memo» estilo fondo (orientación línea 27): retorno neto, exceso vs benchmark, Sharpe/Sortino/Calmar, MaxDD, hit-rate, nº de trades, costes totales, calibración (slope e IC), AUC walk-forward vigente, atribución por régimen y por ticker, capacidad (% ADV20 usado máx.). |
| Trimestral | Revisión de promoción/no-promoción contra la sección 4 con la evidencia literal de los comandos; decisión de continuar, ajustar límites (solo vía aprobación del usuario) o retirar. |

### 6.3 Atribución y reproducibilidad

- Atribución por régimen: los regímenes usados deben ser los que el sistema
  de calibración por régimen ya explora (`reports/calibration_by_regime.csv`,
  citado en línea 26 del informe), con la taxonomía exacta por decidir (D10).
- Toda cifra externa debe ser reproducible con un comando pegado en el
  informe que la cita, con commit, dataset y parámetros fijados. La lección
  del rerun pass 1 es que dataset/ventana/umbrales se mueven si no se fijan
  (líneas 78–83): por eso la fijación es requisito de mandato y no detalle
  técnico.

---

## 7. Decisiones del usuario (D1–D11) — **APROBADAS** (2026-12-17)

El usuario delegó («haz lo que creas más óptimo») y después **aprobó las
recomendaciones** (D1–D11) registradas en
`docs/research/promotion_decisions.md`. Los valores de abajo son ahora
DECISIONES EN VIGOR; cualquier número puede sustituirse con una nueva
decisión explícita del usuario.

- **D1 (APROBADA):** drawdown de estrategia −15 % (halt, constante de
  `kill_switches.py`), aviso −10 %. Es límite de la *estrategia*, no de
  B&H (cuyo worst-fold histórico es −0,23/−0,28). Límite por ticker:
  separado y más amplio (MaxDD por ticker observados hasta −61 % TSLA).
- **D2 (APROBADA):** vol-target 10 % anualizada solo como **tope de
  riesgo** en despliegue de capital; halt de entradas a 15 % realizada
  20d. Evidencia (`regime_overlay_ab_report.md`): mejora Sharpe y cola,
  no la media.
- **D3 (APROBADA):** cap 0,25×Kelly con techo 10 % NAV; **Kelly=0
  mientras la calibración esté fuera de [0,7; 1,3]** (slope actual 0,16 →
  prohibición activa).
- **D4 (APROBADA):** capital real = **0 %** hasta superar la puerta;
  paper trading con NAV ficticio (tamaño inicial a definir en la primera
  sesión de paper); primera etapa de capital real, si algún día se
  promociona, ≤ 10 % del patrimonio disponible.
- **D5 (APROBADA):** puerta de promoción sin cambios: WF ≥ 5 folds con
  neto > benchmark; Sharpe ≥ benchmark + 0,10 y ≥ 0,80; AUC ≥ 0,60 en
  ≥ 4/7; slope ∈ [0,7; 1,3] con ≥ 500 desenlaces; ≥ 12 semanas / 100
  señales paper.
- **D6 (APROBADA):** cierre 16:00 ET; aproximación BDay aceptada de
  momento, con calendario de festivos NYSE **antes** de arrancar
  colección forward.
- **D7 (APROBADA):** costes de referencia **15 bps/lado** (0,1 %
  comisión + 0,05 % slippage); si el broker real excede, rigen los
  reales.
- **D8 (APROBADA):** benchmark primario = B&H EW de los mismos 7,
  **rebalanceado diario compuesto** (0,0940 en 39 folds); sin
  rebalanceo (0,0951) como secundario.
- **D9 (APROBADA):** se acepta el universo 100 % mega-cap tech de momento;
  el riesgo queda documentado y el cap sectorial se revisará al ampliar
  universo.
- **D10 (APROBADA):** embargo walk-forward = 5 (igual al horizonte),
  vol realizada 20d como método de vol, fases de régimen por percentil de
  volatilidad; taxonomía de regímenes y suelo Sortino/Calmar quedan como
  detalles revisables.
- **D11 (APROBADA):** vía de monetización primaria = **tooling/research
  B2B con track-record forward auditado**; sin claims de retorno hasta
  pasar D5.

- **D1. Tolerancia a drawdown.** ¿Se aprueba el −15 % de cartera de 2.3
  (constante ya existente en `kill_switches.py`), o se prefiere otro suelo?
  Recuérdese que el histórico OOS es −37,66 %/−41,24 %: aprobar −15 % exige
  aceptar que la estrategia actual habría sido detenida.
- **D2. Vol-target.** ¿Se aprueba el objetivo de vol ex-ante del 10 %
  anualizada y el halt de entradas a 15 % realizada 20d (2.1), o se prefiere
  otro objetivo/método?
- **D3. Sizing Kelly.** ¿Se aprueba el cap 0,25×Kelly con techo 10 % NAV y
  Kelly=0 mientras la calibración esté fuera de [0,7; 1,3] (2.1)?
- **D4. Capital y etapa.** ¿Se confirma capital real = 0 % hasta promoción
  (sección 4.6), papel con NAV ficticio de qué tamaño, y —si algún día se
  promociona— qué fracción máxima del capital real entra en la primera
  etapa?
- **D5. Puerta de promoción.** ¿Se aprueban 12 semanas / 100 señales paper,
  Sharpe ≥ 0,80 y ≥ benchmark + 0,10, AUC ≥ 0,60, calibración [0,7; 1,3] y
  ≥ 4/7 tickers (sección 4), o se endurecen/relajan estos umbrales?
- **D6. Deadline y calendario.** Zona horaria de decisión, hora límite
  pre-cierre para firmar señales y calendario de mercado aplicable
  (conecta con FUND-005 de la orientación).
- **D7. Costes reales.** ¿Los costes de ejecución reales (broker, spread,
  slippage) son ≥ 0,15 %/lado? Si son mayores, rigen los reales.
- **D8. Benchmark.** ¿Buy & hold EW sin rebalanceo (1.4) o EW rebalanceado
  periódicamente? Cambia el benchmark y, con él, la puerta de 4.1.
- **D9. Concentración.** ¿Se acepta un universo 100 % mega-cap tecnológico
  (1.2) sin límite sectorial, o se amplía el universo antes de hablar de
  «fondo»?
- **D10. Detalles técnicos pendientes.** Método de vol ex-ante, embargo
  walk-forward, suelo de Sortino/Calmar, límite de correlación (2.2),
  taxonomía de regímenes para atribución (6.3) y tratamiento de la
  calibración paper con < 200 desenlaces (4.5).
- **D11. Vía de monetización.** ¿Tooling/research B2B, track-record público
  o soporte interno a decisión (orientación líneas 39–47)? Cada vía exige
  un nivel distinto de disclaimers y de exigencia probatoria.

---

## 8. Trazabilidad a los criterios de FUND-001

| Criterio de aceptación (`harness/featureslist.json`) | Dónde se cumple aquí |
|---|---|
| Documento de mandato con benchmark y límites cuantitativos | Secciones 1.2–1.5 (universo, horizonte, benchmark) y 2.1–2.5 (sizing, exposición, DD, turnover, kill-switches), con números concretos marcados PROPUESTO. |
| Criterio de promoción/no-promoción definido | Sección 4 (promoción, umbrales numéricos) y sección 3 (no-promoción). |
| Alineado con reportes OOS existentes | Secciones 1, 2 y 5 citan por línea `model_improvement_report.md` (60,79 % vs 281,23 %; Sharpe 0,48; MaxDD −41,24 %/−37,66 %; AUC 0,501–0,626; slope 0,162) y `orientacion_fondos_inversion.md`; ningún rendimiento nuevo se ha calculado para este documento. |
