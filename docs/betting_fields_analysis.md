# Análisis de campos de apuestas Bet365: ponderación por certeza del modelo

Fecha: 2026-08-29.
Fuente: `edgebet/data/betting_markets.json` (plantilla genérica) + `betting_markets_alaves_villarreal.json` (ejemplo concreto).
Base académica: papers descargados en `docs/papers/`.

---

## 1. Estructura de `betting_markets.json`

El archivo contiene **29 secciones** de mercados de apuestas de Bet365, cada una con sus opciones marcables. Ejemplo con Alavés vs Villarreal:

```json
{
  "match": "Alavés vs Villarreal",
  "date": "2026-05-03",
  "Doble oportunidad": { "Alavés o Empate": "-", ... },
  "Goles - Más/Menos de": { "2.5 Más": "-", "2.5 Menos": "-" },
  ...
}
```

Las secciones se agrupan en **6 familias** según complejidad y predictibilidad:

| Familia | Secciones | Complejidad | Predictibilidad |
|---|---|---|---|
| **1X2 / Doble oportunidad** | Doble oportunidad, Resultado/Ambos | Baja | Alta |
| **Goles (totales)** | Más/Menos, Otras opciones, Encuentro-Intervalo | Media | Media |
| **Ambos anotarán** | BTTS Sí/No, Resultado-BTTS | Baja | Media-Alta |
| **Hándicap** | AH 2 opciones, AH 1ª mitad, Resultado con hándicap | Alta | Media |
| **Córners / Tarjetas** | Córners, Tarjetas, Faltas | Muy alta | Baja |
| **Props menores** | Marcador correcto, Descanso/Final, etc. | Extrema | Baja |

---

## 2. Marco teórico: decidir cuándo apostar por campo

### 2.1 El problema de la certeza

Como demuestran **Uluhr et al. (2021)** — *Optimal sports betting strategies in practice* — el factor más determinante del éxito no es el modelo en sí sino **cómo se gestiona la incertidumbre de las probabilidades**. Un modelo ligeramente peor con mejor gestión de riesgo supera a un modelo excelente con Kelly full.

La clave es distinguir tres niveles de certeza:

```
┌──────────────────────────────────────────────────────────┐
│  NIVEL 1 — Alta certeza  (ECE < 0.05, intervalo estrecho) │
│  → Kelly fraccional 25-33%, stake 2-4% bankroll          │
│  → Campos donde el modelo BATE al cierre consistentemente │
├──────────────────────────────────────────────────────────┤
│  NIVEL 2 — Certeza media (ECE 0.05-0.10, CI moderado)     │
│  → Kelly fraccional 10-15%, stake 0.5-1.5%               │
│  → Campos con edge plausible pero ruido significativo     │
├──────────────────────────────────────────────────────────┤
│  NIVEL 3 — Baja certeza  (ECE > 0.10, CI ancho)           │
│  → Sin stake o flat 0.25%, solo si edge > 15%            │
│  → Props de baja frecuencia, corners, tarjetas            │
├──────────────────────────────────────────────────────────┤
│  NO APOSTAR   (intervalo de confianza cruza break-even)   │
│  → Rechazar la predicción, registrar como no-apuesta      │
└──────────────────────────────────────────────────────────┘
```

Este marco se basa en:
- **DataField.Dev (2026)** — El calibrado isotonico mejora ROI de -1.2% a +2.8% porque Kelly amplifica errores de probabilidad
- **SportSignals (2026)** — La matriz precio-probabilidad separa la calidad del forecast del payoff; si el rango plausible cruza el break-even, no se apuesta
- **Gecko Edge (2026)** — Stake proporcional al ancho del intervalo de confianza: intervalo estrecho → mayor stake
- **Montrucchio et al. (2026)** — *Uncertainty-Aware ML for NBA* — Uncertainty sampling que reduce apuestas perdedoras
- **Liu et al. (2019)** — *Deep Gamblers* — Red neuronal que aprende a abstenerse (rechazar predicción) con teoría de portafolio

### 2.2 El mercado ya absorbe la mayoría de señales

**Hegarty & Whelan (2025)** — *Forecasting soccer matches with betting odds: A tale of two markets* — demuestran que:
- El mercado 1X2 tradicional tiene **favourite-longshot bias** ineficiente
- El **Asian Handicap** es notablemente más eficiente
- El modelo estructural de Dixon-Coles obtiene **weight pooling = 0.00** contra el precio de cierre desvigado (Vega et al., 2026) — el mercado ya precifica toda la información disponible

Esto implica: **solo los campos donde el modelo tiene información privada o el mercado es menos eficiente generan edge**.

---

## 3. Ponderación de los 29 campos por certeza del modelo

### 3.1 Familia 1: 1X2 / Doble oportunidad (ALTA certeza)

| Campo | Peso modelo | Razón | Evidencia |
|---|---|---|---|
| **Doble oportunidad** | ⭐⭐⭐⭐⭐ | 2 de 3 resultados, el modelo tiene mejor Brier en 1X2 | Hegarty & Whelan (2025): mercado 1X2 es menos eficiente que AH |
| **Resultado / Ambos** | ⭐⭐⭐⭐ | BTTS es un 2-outcome más simple | Constantinou (2021): BTTS tiene patrones predecibles |

**Ejemplo Alaves-Villarreal:**
- Si el modelo da `p_home=0.45, p_draw=0.28, p_away=0.27` y el mercado implica `0.38/0.28/0.34` → edge en local → Doble oportunidad "Alavés o Empate" es la apuesta más segura
- **Stake recomendado**: 2-3% bankroll (Kelly fraccional 25%)
- **Regla**: Solo si el modelo BATE al cierre en LaLiga (CAL-001) y el edge > 5%

### 3.2 Familia 2: Totales de goles (CERTeza MEDIA)

| Campo | Peso modelo | Razón | Evidencia |
|---|---|---|---|
| **Goles - Más/Menos de 2.5** | ⭐⭐⭐⭐ | El más predecible después de 1X2 | Conformal prediction: intervalos estrechos para totales |
| **Total de goles - Otras opciones** | ⭐⭐⭐ | 1.5/3.5/4.5 son razonablemente predecibles | La Liga promedia ~2.5 goles/match |
| **Encuentro - Intervalo (2-4)** | ⭐⭐ | Más ruidoso, depende de ritmo | Paper de Football Proof AI: Brier ~0.19 para 1X2, peor para totales |

**Ejemplo Alaves-Villarreal:**
- Si `mu=2.4` (modelo) y mercado implica Over 2.5 a 1.95 → edge calculable
- **Stake recomendado**: 1-2% bankroll
- **Regla**: Solo si el intervalo de confianza del modelo NO cruza 2.5 (DataField.Dev: si la incertidumbre cruza break-even, no se apuesta)

### 3.3 Familia 3: Ambos equipos anotarán (CERTeza MEDIA-ALTA)

| Campo | Peso modelo | Razón | Evidencia |
|---|---|---|---|
| **Ambos anotarán Sí/No** | ⭐⭐⭐⭐ | Binary, alta precisión histórica | ~45-55% de los partidos de LaLiga son BTTS |
| **Resultado / Ambos** | ⭐⭐⭐ | Combo menos eficiente del mercado | Hegarty & Whelan: mercado 1X2 tiene ineficiencias |

**Ejemplo Alaves-Villarreal:**
- Si el modelo predice `p_btts=0.55` y mercado precia `0.52` → edge del 3%
- **Stake recomendado**: 1-2% bankroll
- **Regla**: Requiere que ambos equipos tengan p_goals_for > 1.0 y p_goals_against > 0.8

### 3.4 Familia 4: Hándicap asiático (CERTeZA MEDIA, más eficiente)

| Campo | Peso modelo | Razón | Evidencia |
|---|---|---|---|
| **Hándicap - 2 opciones** | ⭐⭐⭐ | AH es más eficiente que 1X2 (Hegarty & Whelan 2025) | Pero ofrece menos margin → edge más difícil |
| **Hándicap - 1ª mitad** | ⭐⭐ | Más ruidoso, menos datos | Constantinou (2021): AH tiene menor ROI que 1X2 |
| **Resultado con hándicap** | ⭐⭐ | Complejo, múltiples opciones | Hegarty & Whelan (2024): diferencias de pérdida predecibles |

**Ejemplo Alaves-Villarreal:**
- AH: Alavés +0.5 @1.85, Villarreal -0.5 @1.95
- Si modelo da `p_home_win=0.40` → implica AH home win ~0.50 → edge sobre AH home
- **Stake recomendado**: 1-1.5% bankroll (AH es más eficiente, requiere edge mayor)
- **Regla de oro**: Solo si el modelo BATE al cierre EN EL MERCADO AH específico (no solo en 1X2). AH-001 necesita CLV_AH > -1%

**⚠️ Atención**: Hegarty & Whelan (2024) muestran que el mercado AH es más eficiente que 1X2, lo que significa que el edge es más difícil de encontrar pero también más duradero cuando existe.

### 3.5 Familia 5: Córners y tarjetas (BAJA certeza)

| Campo | Peso modelo | Razón | Evidencia |
|---|---|---|---|
| **Córners** | ⭐⭐ | Alta varianza, low sample | Modelo corners (LightGBM Poisson) solo si beats_naive > 60% |
| **Tarjetas / Faltas** | ⭐ | Muy ruidoso, arbitrario | Datos de tarjeta son subjetivos |
| **Córners - Adicionales** | ⭐ | Props exóticas, mercado eficiente | Sin evidencia de edge |

**Ejemplo Alaves-Villarreal:**
- Si el modelo de corners predice `lambda_total=9.5` y mercado implica Over 8.5 @1.90 → posible edge
- **Stake recomendado**: 0.5% o pasar (conformal prediction con coverage 90%)
- **Regla**: Solo si el modelo corners tiene beats_naive > 60% validado OOS

### 3.6 Familia 6: Props menores (MUY BAJA certeza)

| Campo | Peso modelo | Razón | Evidencia |
|---|---|---|---|
| **Marcador correcto** | ⭐ | 25+ opciones, muy disperso | Brier ~0.667 para uniforme, modelo ~0.22 |
| **Descanso/Final** | ⭐⭐ | 9 opciones, requiere modelo temporal | Sin features temporales sólidos |
| **Cualquiera anotará/asistirá** | ⭐ | Props de jugador, datos escasos | Low signal-to-noise |
| **Resultado sin empate / con hándicap adicional** | ⭐⭐ | Derivados, alta comisión implícita | Overround alto |

**Ejemplo Alaves-Villarreal:**
- MC: 0-0 @15.0 → implica probabilidad ~6.3% → si modelo dice 8%, edge del 1.7%
- **Stake recomendado**: 0.25% o pasar
- **Regla**: Conformal prediction — solo si el intervalo de predicción no incluye el mercado implícito

---

## 4. Matriz de decisión general (adaptable a cualquier partido)

```python
# Pseudocódigo: decidir si apostar por un campo
def should_bet(model_prob, market_implied_prob, confidence_interval, costs=0.045):
    """
    model_prob: probabilidad del modelo para el campo
    market_implied_prob: probabilidad implícita del mercado (desvigada)
    confidence_interval: (lower, upper) del modelo
    costs: comisión/vig del libro (default 4.5%)
    """
    fair_prob = market_implied_prob / (1 + costs)  # desvigado
    edge = model_prob - fair_prob
    
    # Break-even: el rango plausible cruza el punto de equilibrio?
    if confidence_interval[0] < fair_prob < confidence_interval[1]:
        return "NO_APOSTAR", "incertidumbre_cruza_break_even", 0.0
    
    # Nivel de certeza
    ece = get_expected_calibration_error()  # del modelo calibrado
    
    if ece < 0.05:
        tier = "ALTA"
        kelly_fraction = 0.25  # quarter-Kelly
    elif ece < 0.10:
        tier = "MEDIA"
        kelly_fraction = 0.15
    else:
        tier = "BAJA"
        kelly_fraction = 0.05
    
    # Kelly con fracción
    kelly_stake = kelly_fraction * edge / (market_implied_prob * (1/costs))
    
    # Floor: mínimo de edge para considerar
    if abs(edge) < 0.03:  # 3% mínimo
        return "NO_APOSTAR", "edge_demasiado_pequeño", 0.0
    
    # Cap máximo
    max_stake = 0.04 * bankroll  # 4% máximo por apuesta
    
    if tier == "ALTA" and edge > 0.05:
        stake = min(kelly_stake * bankroll, max_stake)
        return "APOSTAR", f"tier={tier}, edge={edge:.1%}, stake={stake:.1%}", stake
    elif tier == "MEDIA" and edge > 0.07:
        stake = min(kelly_stake * bankroll, max_stake * 0.6)
        return "APOSTAR", f"tier={tier}, edge={edge:.1%}, stake={stake:.1%}", stake
    elif tier == "BAJA" and edge > 0.12:
        stake = min(kelly_stake * bankroll, max_stake * 0.25)
        return "APOSTAR", f"tier={tier}, edge={edge:.1%}, stake={stake:.1%}", stake
    else:
        return "RECHAZAR", f"edge={edge:.1%} insuficiente para tier={tier}", 0.0
```

### 4.1 Tabla resumen: apuesta por campo

| Campo | Edge mínimo para apostar | Stake máximo | ECE objetivo | Prioridad |
|---|---|---|---|---|
| Doble oportunidad | 3% | 3% B/R | < 0.05 | 🟢 Alta |
| 1X2 (directo) | 4% | 2.5% B/R | < 0.05 | 🟢 Alta |
| Más/Menos 2.5 | 5% | 2% B/R | < 0.08 | 🟡 Media |
| Ambos anotarán | 4% | 2% B/R | < 0.08 | 🟡 Media-Alta |
| Hándicap AH | 6% | 1.5% B/R | < 0.05 | 🟡 Media |
| Córners | 10% | 0.5% B/R | < 0.10 | 🔴 Baja |
| Marcador correcto | 15% | 0.25% B/R | < 0.12 | 🔴 Muy baja |
| Descanso/Final | 12% | 0.5% B/R | < 0.12 | 🔴 Baja |
| Props de jugador | 15% | 0.25% B/R | < 0.15 | 🔴 Muy baja |

---

## 5. Evidencia académica clave

### 5.1 Kelly Criterion y gestión de bankroll

| Paper | Hallazgo principal | Aplicación a edgebet |
|---|---|---|
| **Uluhr et al. (2021)** — *Optimal sports betting strategies* | Fractional Kelly con adaptive ω es el mejor approach práctico | Cuarter Kelly (ω=0.25) ya implementado en `kelly_quarter.py` |
| **Thorp (1962/2008)** — *The Kelly Criterion in Sports Betting* | Kelly con modelos imperfectos → ruin si no se frena | Los 2129 tests pasan, pero ECE > 0.05 → usar fracción |
| **Wehner et al. (2023)** — *Staking plans under unknown probabilities* | 'Unit impact' fit mejor con Kelly que unit loss/win | Implementar stake proporcional al impacto, no solo al edge |
| **Velez Jimenez et al. (2023)** — *Utility + Deep Learning + Kelly* | Restricted strategies > complete; f=17% óptimo | Restricción de 1-2 apuestas por día ya aplicada (BET-002) |

### 5.2 Eficiencia de mercados

| Paper | Hallazgo principal | Aplicación a edgebet |
|---|---|---|
| **Hegarty & Whelan (2025)** — *Tale of two markets* | AH es eficiente, 1X2 tiene favorite-longshot bias | El 1X2 sigue siendo el mejor mercado para edge |
| **Hegarty & Whelan (2024)** — *Returns on complex bets* | Diferencias de pérdida en AH son predecibles | En AH, elegir integer handicap (refund) > half-goal |
| **Angelini & De Angelis (2019)** — *Efficiency of online football betting* | 3 de 11 ligas tienen ineficiencias explotables | LaLiga es una de las más eficientes → menos edge |
| **Vega et al. (2026)** — *Does a structural model add anything?* | Modelo Dixon-Coles weight=0 contra market → cerrar ya lo tiene todo | El edge debe venir de features/precios, no del modelo |

### 5.3 Incertidumbre y reject option

| Paper | Hallazgo principal | Aplicación a edgebet |
|---|---|---|
| **DataField.Dev (2026)** — *Calibration case study* | Isotonic calibration cambia ROI de -1.2% a +2.8% | CAL-002: desactivar calibración isotonica perjudicial |
| **SportSignals (2026)** — *Price-Probability Matrix* | Si rango plausible cruza break-even → no apuestas | Implementar `should_bet()` con CI |
| **Gecko Edge (2026)** — *Confidence intervals for sizing* | Stake proporcional a 1/ancho(intervalo) | Cuanto más ancho el CI, menor el stake |
| **Liu et al. (2019)** — *Deep Gamblers* | Red que aprende a abstenerse con theory of portfolio | Implementar reject option en `scan.py` |
| **Montrucchio et al. (2026)** — *Uncertainty-Aware NBA* | Uncertainty sampling reduce apuestas perdedoras | `make scan` debería filtrar low-confidence picks |

### 5.4 Calibración y Brier score

| Paper | Hallazgo principal | Aplicación a edgebet |
|---|---|---|
| **Football Proof AI (2026)** — *1X2 Benchmark* | Closing market Brier=0.189; modelo debe < 0.18 para tener edge | Monitorizar Brier OOS por liga |
| **DataField.Dev (2026)** — *Calibration Analysis* | Raw model overconfident → Kelly over-bets → losses | Recalibración isotonica solo si mejora Brier OOS |
| **Zhuk & Chertov (2023)** — *Conformal prediction for match-fixing* | CP proporciona garantías de coverage finitas | Implementar CP para intervalos de predicción |

---

## 6. Implementación: adaptación a general

### 6.1 Nueva estructura genérica de `betting_markets.json`

El archivo `betting_markets_alaves_villarreal.json` tiene nombres específicos ("Alavés", "Villarreal"). Para adaptarlo a general:

```json
{
  "match": "{HOME} vs {AWAY}",
  "date": "{DATE}",
  "Doble oportunidad": {
    "{HOME} o Empate": "-",
    "Empate o {AWAY}": "-",
    "{HOME} o {AWAY}": "-"
  },
  ...
}
```

**Ya está implementado** — la plantilla genérica en `betting_markets.json` usa `{HOME}`/`{AWAY}` placeholders.

### 6.2 Campos ponderados con certeza del modelo

Para que `scan.py` genere automáticamente la ponderación:

1. Cada señal en `scan_log.json` debe tener un campo `confidence_tier` (ALTA/MEDIA/BAJA)
2. Cada campo de `betting_markets.json` debe tener un `weight` y `min_edge`
3. `notify_bet365_fields` debería priorizar los campos con mayor edge/confianza

### 6.3 Flujo actualizado del crontab

```
09:00 → make data              # Descarga resultados
09:55 → make scan-all          # Genera señales con confidence_tier
13:25 → make grab-closing      # Captura cierre Pinnacle
16:00 → make grab-odds-history # Serie temporal AH
20:25 → make grab-closing      # Cierre noche
23:30 → make clv-auto          # Liquida señales
         → NOTIFY telegram: campos ordenados por edge×confianza
```

---

## 7. Conclusión

De los 29 campos de Bet365, solo **4-5 merecen stake real** para un modelo calibrado con edge demostrado:

1. **Doble oportunidad** — el más seguro, stake 2-3%
2. **1X2 directo** — el más probado, stake 2-2.5%
3. **Más/Menos 2.5** — el más predecible de totales, stake 1-2%
4. **Ambos anotarán** — binary y fiable, stake 1-2%
5. **Hándicap AH** — si el modelo BATE en AH específico, stake 1-1.5%

Los demás (Córners, Marcador correcto, Descanso/Final, Props de jugador) son props de baja frecuencia donde el modelo tiene baja certeza y el overround es alto. Solo deben jugarse si el edge supera el 10-15% Y el modelo tiene ECE < 0.10 en ese mercado específico.

La evidencia académica es clara: **un modelo calibrado con Kelly fraccional en 4-5 campos principales supera a cualquier estrategia que disperse el bankroll en 20+ mercados**. El edge es raro; la disciplina de tamaño lo hace rentable.

---

## References

1. Uluhr, M., Šourek, G., Hubáček, O., Železný, F. (2021). *Optimal sports betting strategies in practice: an experimental review*. IMA Journal of Management Mathematics. https://doi.org/10.1093/imaman/dpaa029
2. Thorp, E.O. (2008). *The Kelly Criterion in Blackjack, Sports Betting, and the Stock Market*. In: Handbook of Asset and Liability Management.
3. Wehner, M., et al. (2023). *Staking plans in sports betting under unknown true probabilities*. MPRA Paper 92196.
4. Hegarty, T., Whelan, K. (2025). *Forecasting soccer matches with betting odds: A tale of two markets*. International Journal of Forecasting, 41(2), 803-820.
5. Hegarty, T., Whelan, K. (2024). *Returns on complex bets: evidence from Asian Handicap betting on soccer*. Review of Behavioral Finance.
6. Constantinou, A.C. (2021). *Investigating the efficiency of the Asian handicap football betting market with ratings and Bayesian networks*. Journal of Sports Analytics, 8(3), 171-193.
7. Velez Jimenez, R.A., et al. (2023). *Optimal betting strategies with deep neural networks and expected utility*. arXiv:2307.13807.
8. Vega, A., et al. (2026). *Does a Structural Model Add Anything to the Closing Price?* arXiv:2608.11505.
9. Montrucchio, M., et al. (2026). *Uncertainty-Aware Machine Learning for NBA Forecasting*. Information, 17(1), 0056.
10. Liu, Z., et al. (2019). *Deep Gamblers: Learning to Abstain with Portfolio Theory*. NeurIPS 2019.
11. DataField.Dev (2026). *Case Study 2: Calibration Analysis and Backtesting*. https://datafield.dev/
12. SportSignals (2026). *Bet Sizing with Probability Uncertainty*. https://www.sportsignals.com/
13. Gecko Edge (2026). *Bankroll Management for the Data Era*. https://geckoedge.ai/
14. Football Proof AI (2026). *Football 1X2 Scoring Benchmark*. https://footballproofai.com/
15. Angelini, G., De Angelis, L. (2019). *Efficiency of online football betting markets*. International Journal of Forecasting, 35(2), 712-721.
16. Zhuk, I.T., Chertov, O. (2023). *Framework based on conformal predictors and power martingales for detection of fixed football matches*. https://doi.org/10.15587/1729-4061.2023.276977
