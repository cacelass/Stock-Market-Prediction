# Eficiencia comparada: 1X2, O/U 2.5 y AH (MARKET-011)

> [!warning] Resultado parcial
> **Ningún mercado muestra ineficiencia explotable con la evidencia actual.**
> Por **coste estructural** (overround), el menos gravado es **AH** (2,93 %
> con Bet365; 1,17 % con la mejor cuota), seguido de O/U 2.5 (5,13 %) y 1X2
> (5,60 %). Por **evidencia del modelo**, AH tenía el único CLV positivo en
> el snapshot MARKET-011 (+0,12 %, 5.899 apuestas-línea), pero el CLV de
> **precio actual es −2,44 %** y **0/17 líneas positivas** tras BH-FDR. 1X2 y
> O/U están dominados por el mercado. **Coste bajo no es ineficiencia**: el DM/RC entre mercados
> queda resuelto en `MARKET-012`: con un panel evento×mercado (22.623
> partidos, fuente B365) y una regla fija local AH vs local 1X2, el Reality
> Check sí rechaza H0 (p=0,0020) para esa regla; pero la ventaja cambia de
> signo con la fuente de precio (B365 +2,81 pp, máxima −0,79 pp), son
> apuestas distintas (hándicap vs 1X2) y el MCS de Brier AH solo retiene al
> mercado. No se conecta nada.

## Overround

| Mercado | Bet365 | Mejor cuota | n |
|---|---:|---:|---:|
| 1X2 | 5,60 % | — | 5.759 |
| O/U 2.5 | 5,13 % | 1,58 % | 2.719 |
| AH | **2,93 %** (n=2.708) | **1,17 %** (n=2.719) | 2.719 |

AH paga aproximadamente la mitad de impuesto que 1X2. Eso no crea edge por sí
solo: es una condición necesaria, no suficiente. El ranking por overround es
un ranking de **coste**, no de ineficiencia.

## Modelo vs mercado dentro de cada mercado

| Mercado | Evidencia | Resultado |
|---|---|---|
| **1X2** | 8 ligas, dos mitades de muestra (EVAL-003) | Modelo peor en **8/8**; IC95 > 0 en 6/8 (primera) y 5/8 (segunda) |
| **O/U 2.5** | `validate_series` (EVAL-006), 1.012 apuestas | Brier 0,2482 vs **0,2324**; CLV **−7,34 %**; DM p=1,2e−5; **MCS excluye el modelo**; PBO 0,4714 |
| **AH** | `ah_efficiency_compare`, 5.899 apuestas-línea, 70 líneas n≥30 | Snapshot MARKET-011: CLV +0,12 %; **actual −2,44 %** y **0/17 positivas** tras BH-FDR; MCS Brier AH solo mercado |

> [!note] Snapshot
> El CLV +0,12 % de la fila AH es del snapshot de MARKET-011. Con los datos
> actuales (DATA-014), el CLV de **precio** es −2,44 % y 0/17 líneas
> positivas tras BH-FDR; MARKET-012 usa el dato actual.

## DM y Reality Check

- **1X2 y O/U** tienen DM/MCS dentro del mercado (modelo vs mercado): en O/U
  el MCS excluye el modelo; en 1X2 la persistencia del ΔBrier es la prueba
  equivalente.
- **AH**: MARKET-012 midió el Brier per-bet (MCS: solo mercado) y el panel
  evento×mercado con una regla fija; no hay panel evento×mercado de las
  señales del modelo, así que el contraste entre mercados no es
  like-for-like y queda como candidato, no como edge.
- **MARKET-012** construyó el panel **evento×mercado** (22.623 partidos,
  B365) con una regla fija local/over/local AH y pérdida común (retorno
  unitario negativo), y aplicó DM diario con Newey-West + block bootstrap,
  Reality Check de White centrado y MCS. Resultado: la regla fija "local AH"
  supera a "local 1X2" (DM diario p=0,008, RC p=0,0020), pero la ventaja
  cambia de signo al usar la máxima cuota (B365 +2,81 pp, máxima −0,79 pp),
  son apuestas distintas y no es la selección del modelo. El FDR de ΔBrier
  AH deja 0/17 líneas donde el modelo sea mejor y 11 donde es peor; el MCS
  de Brier AH solo retiene al mercado. No se conecta. Detalle en
  `docs/market_dm_rc_mcs.md`.

## Lectura

1. **1X2**: mercado eficiente y gravado; el modelo pierde Brier en 8/8.
2. **O/U**: pierde Brier, CLV y MCS; PBO 0,47. No hay evidencia de edge.
3. **AH**: el menor overround, pero el CLV de precio actual es **−2,44 %**
   (0/17 líneas positivas) y el MCS de Brier solo retiene al mercado. Es la
   hipótesis con mejor relación coste/información, no un edge demostrado.
4. **Ningún mercado muestra ineficiencia explotable** con la evidencia
   actual. El ranking de overround (AH < O/U < 1X2) es de coste; MARKET-012
   encuentra una ventaja de retorno de la regla fija AH vs 1X2 en B365, pero
   no es robusta a la fuente, no es like-for-like ni la selección del modelo:
   candidato a validación OOS, no edge conectable.

## Decisión

- No conectar ningún mercado nuevo.
- Si se prioriza investigación: **AH** (modelo de ratings/hándicap, datos
  ClosingLine, MCS propio) antes que O/U o 1X2, por coste y por el menor
  overround, no por CLV (el actual es negativo); sin declarar edge.
- Mantener 1X2 como mercado principal solo por liquidez/ejecución, no por
  edge demostrado.
- `MARKET-012`: medido; DM/RC entre mercados, MCS 1X2/AH y BH-FDR; sin
  evidencia OOS y sin robustez de fuente, no se conecta
  (`docs/market_dm_rc_mcs.md`). Pendiente de cierre.

## Enlaces

- `experiments/market_efficiency.py` · `reports/market_efficiency.json`
- `reports/overround_by_market.json` · `reports/ou25_validation.json`
- `reports/ah_efficiency_compare.json` · `reports/persistence.json`
- `docs/persistence.md` · `docs/validation_protocol.md`
- Ticket `MARKET-011`
