# Investigación: cómo apuestan los profesionales y qué dice la literatura

> Compilado 2026-08-26. Papers académicos + práctica documentada de profesionales.
> Cada hallazgo se mapea a Edgebet.

## 1. La métrica reina: CLV

| Métrica | Correlación con beneficio futuro |
|---|---|
| Win rate pasado | ~0.3 (débil) |
| ROI pasado | ~0.5 (moderada) |
| **CLV medio** | **~0.8 (fuerte)** |

- 2.000+ apuestas para separar skill de suerte por win-rate; 50-100 bastan
  con CLV consistente +3-5%.
- Umbral de rentabilidad: `CLV requerido ≈ margen/2` (Pinnacle ~4% → CLV>+2%).
- Benchmark profesional: +2% a +5% CLV sostenido. Books limitan cuentas con
  CLV>+2% tras 250-400 apuestas ("sharp paradox").

**Edgebet**: medimos CLV vs Pinnacle close ✓. Nuestro -3% = sin edge hoy.

## 2. Gestión del riesgo

- Profesionales: **1-2% del bankroll máximo/apuesta** (Walters: 2%).
- Flat staking o Kelly fraccional (¼-½); full Kelly solo con edge verificado.
- Cartera documentada (40K apuestas): primarios 40-60%, props/derivados
  20-35% (edge 2-5%), steam 10-25%.

**Edgebet**: kelly_quarter cap 3% → bajar a 1-2%. portfolio_kelly ✓.

## 3. Sesgo favorito-longshot: FAVORITOS CLAROS VALIDADOS

Hegarty & Whelan (2025), 252K partidos: longshots -17%/apuesta en decil
inferior; favoritos -2%. Tesis van der Lee (10 temp × 5 ligas):
favoritos <1.20 devolvieron **+4.7%** — única estrategia naive positiva.
Empates -10.7%, longshots -16.7%.

Nuestros datos replican: audit LaLiga "Fav extremo ROI +10.3%" ✓.

## 4. Empates: depende del RÉGIMEN de cada liga

- Lezana 2026 ("Fear of the Draw"): malprecio explotable en empates Y visitante.
- Lahvička 2013: Fibonacci-draws pierde en 60K partidos (nada de apostar
  empates a ciegas).
- Buhagiar 2014: % empates ESTRUCTURAL: España/Holanda bajo la media,
  Italia/Francia encima → explica SerieA draws +35% vs LaLiga -40%.

**Corrección a la intuición**: no es "empates infravalorados" en abstracto;
es detectar el régimen por liga, y nuestro modelo no bate al mercado ahí.

## 5. Kaunitz et al. 2017: consenso-vs-casa (+3.5% yield, 56K apuestas)

"Beating the bookies with their own numbers" (arXiv:1710.02824):
- Usa promedio de cuotas de todas las casas como prob. justa; apuesta cuando
  una casa ofrece cuota > valor justo del consenso (Eq. 7 del paper).
- 10 años simulación: 44.4% acierto, +3.5% yield, p<1e-9 vs aleatorio.
- Dinero real: funcionó hasta que limitaron las cuentas.
- Clave operativa: apostar SIEMPRE a la mejor cuota disponible (shopping).

## 6. Matemáticas: Kelly multivariable

- Vecer 2026 (solución analítica multi-outcome): invertir fracción p_M(ω)
  por outcome; retorno log esperado = divergencia KL entre tu creencia y el
  mercado. El edge ES información (entropía relativa).
- Grant/Johnstone/Kwon 2008: multibets dominan bets separados si el take es
  fijo; con payouts multiplicativos depende de utilidad.
- Jacot & Mochkovitch 2023: Kelly fraccional para bets no excluyentes.

## 7. Mercado AH eficiente, 1X2 sesgado (Hegarty & Whelan)

El Asian Handicap NO muestra FLB: probabilidades imparciales y pérdida real
≈ esperada. El 1X2 tradicional está sesgado → los sesgos explotables viven
en 1X2; competir contra AH eficiente es mucho más difícil.

---

# Parte 2: Umbrales, malprecio y "ganadores seguros"

## 8. ¿A partir de qué edge/retorno merece la pena? (umbrales por madurez del modelo)

| Estado del modelo | Edge mínimo para apostar |
|---|---|
| Sin validar / principiante | **+5%** (buffer contra error de estimación) |
| Validado con 200+ apuestas | +3% |
| Validado con 1.000+ apuestas | +2% |
| Por debajo de 1% | Ruido — el error de tu estimación supera el edge |

Umbrales por mercado (framework ATSwins): fútbol 1X2 **2-4%**, props de jugador
4-8%, mercados sharp (NFL sides) 1.5-3%.

## 9. Muestra necesaria para confianza estadística (sportsbettingrobot.com)

| Edge real | Apuestas p/95% conf. | p/99% conf. |
|---|---|---|
| 10% | ~400 | ~700 |
| 5% | ~1.500 | ~2.600 |
| 3% | ~4.200 | ~7.300 |
| 1% | ~38.000 | ~66.000 |

→ Con nuestro CLV≈+10% en la estrategia consenso (107 apuestas), la señal CLV
ya es relevante; el yield necesita mucho más volumen.

## 10. "Ganadores seguros" / bankers: la realidad matemática

- Cuota 1.20 → necesitas **83.3% de acierto solo para empatar**.
- En 1.30-1.60: una pérdida borra ~3 ganancias; en 1.10, **una pérdida = 10 ganancias**.
- Banda 1.05-1.10: "aparcar dinero, no hacerlo crecer".
- **Dónde aparecen favoritos mal tasados: banda 1.30-1.60** (ChampsBase) —
  los extremos son los más eficientemente priced.
- Excepción documentada (van der Lee): favoritos <1.20 = +4.7% — el FLB
  favorece al favorito extremo SI su prob real > implícita.
- Racing Post (Langdon, 97 bankers): 60% acierto, ROI +5.6% — los "bankers"
  de un profesional ganan, pero no son seguros (40% fallan).

### Combinadas (accas): el margen se multiplica exponencialmente

| Piernas | Margen efectivo (5%/pierna) |
|---|---|
| 1 | 5% |
| 3 | 14.3% |
| 5 | 22.6% |
| 10 | 40.1% |

ROI por piernas (50K accas analizadas, statsbet.org): dobles +3.2%,
trebles +1.8%, 4-pieza +0.4%, 5+ negativo incluso para expertos.
Añadir un "banker" a 1.20 como pierna: sube el payout 20% pero si su
prob real es 75%, destruyes todo el EV del boleto.

## 11. Detección de partidos mal tasados (metodologías operativas)

1. **Consenso-vs-casa (Kaunitz)**: prob justa = devig(promedio cuotas);
   apostar cuando una casa ofrece implied < justo - umbral.
   ✓ Validado en nuestros datos: CLV +5% a +17.5% en 5/5 ligas.
2. **Pinnacle como referencia**: devig del cierre Pinnacle vs precios de
   casas recreativas (DraftKings/B365). Gap = valor (marketmath.io).
3. **Steam moves**: 3+ casas moviendo igual dirección en <5 min = dinero
   agudo coordinado. Seguirlo temprano; tarde ya no hay valor.
4. **RLM (reverse line movement)**: >65% público en un lado pero la línea
   se mueve al otro = sharps en el lado minoritario. Fuerza =
   (pct_publico - 0.50) × |movimiento|. Precisión 55-58% en NFL.
5. **Outliers de precio**: casa que se desvía >0.10 del consenso o es línea
   obsoleta (arbitraje) u opinión deliberada — ambas señales útiles.

## 12. Márgenes por mercado (Bet365, referencia mayo 2026)

| Mercado | Margen | Veredicto value betting |
|---|---|---|
| 1X2 ligas top | 5% | accesible |
| O/U 2.5 | 6% | **el más value-friendly** (modelo Poisson+xG binario) |
| BTTS | 6% | segundo mejor |
| Prórroga sí/no | 7% | nicho |
| Resultado exacto | 18% | evitar |
| Máximo goleador | 22% | evitar |
| Parlay 4 piernas | ~25% compuesto | asesino matemático |

## 13. Reglas operativas compiladas

1. Estimar prob ANTES de mirar la cuota (evitar anclaje).
2. Umbral mínimo según madurez (§8); nunca <2%.
3. Stake: ¼ Kelly, cap duro 1-3% bankroll; nunca subir tras perder.
4. Registrar TODO y medir CLV ≥200-500 apuestas antes de conclusiones.
5. Solo mercados de margen bajo (§12); nada de parlays largos.
6. Line shopping obligatorio: 0.05 de diferencia por pierna = todo el margen.
7. Señales compuestas > señales simples: modelo+steam+RLM alineados = spot fuerte;
   sharp-move contra tu modelo = revisa antes de disparar.

## 14. Resultado NEGATIVO validado: corrección FLB innecesaria con input Pinnacle

Estudio propio (scripts/flb_correction_study.py, ago 2026): ajustar γ de
w(p)=p^γ/(p^γ+(1-p)^γ) (Snowberg-Wolfers) sobre apertura Pinnacle converge
a γ=1.0 (sin corrección) en 4/5 ligas y empeora ligeramente Bundesliga
(ΔBrier -0.0002). Conclusión: el FLB de la literatura reside en casas
blandas; Pinnacle-apertura ya es casi eficiente → NO añadir la corrección;
el valor del FLB se captura apostando precios de casas blandas vs justo
Pinnacle (= nuestra señal consenso Kaunitz).

## 15. Resultado NEGATIVO validado: calibracion AH->1X2 sin ganancia incremental

Estudio propio (scripts/ah_calibration_study.py): regresion logistica
P(home_win) con/sin logit(p_cover del AH Pinnacle) y linea. Deltas OOS
(test = ultimas 3 temporadas): entre -0.0036 (SerieA) y +0.0007
(Bundesliga) — ruido alrededor de cero en 5/5 ligas.

Lectura: el AH es eficiente (H&W) pero NO contiene senal mas alla de las
cuotas 1X2 de apertura que el modelo ya consume. NO implementar el
calibrador AH. Los dos mercados comparten la misma informacion subyacente;
la ventaja documentada del AH es operativa (sin FLB -> mejores precios
para ejecutar, ya cubierto por line shopping / exec panel).

## 16. Ronda 3 de papers (ago 2026): ratings dinamicos, benchmarks y metricas

Fuentes: Ridall/Titman/Pettitt (JRSS-C 2025, SSM bayesianos EPL), Knorr-Held
(2000), Szczecinski & Tihon (2021 SKF), Reymes/football-match-prediction,
WC2026-Agents benchmark, cnemri/world-cup-2026-predictor.

Hallazgos accionables IMPLEMENTADOS:
1. **Paired BLOCK bootstrap** en IC95 del ΔBrier (bloques de 10 ≈ jornada):
   el iid subestimaba la varianza al ignorar correlacion intra-jornada.
2. **RPS ordinal** (Constantinou & Fenton 2012) como metrica primaria
   alongside Brier — penaliza mas confundir local-visitante que local-empate.
3. **Benchmark flat-favorito** impreso en cada audit (referencia del benchmark
   WC2026-Agents donde este baseline 'tonto' batio a 4 agentes LLM).

Resultados LaLiga test con las nuevas metricas: RPS modelo 0.1910 vs
mercado 0.1857; flat-favorito ROI +4.01% (n=949) — referencia dura para
cualquier cartera.

Descartado por evidencia:
- SSM bayesiano completo (Ridall 2025): arquitectura mayor; nuestro
  half_life por liga ya implementa el 'forgetting factor' equivalente a
  nivel practico; reevaluar si se migrara de LightGBM.
- LLM reranking de exact scores (arXiv 2608.05030): su propio V1 matematico
  gana al reranking LLM; exploratorio.

## 17. Ronda 4: exchanges y arbitraje inter-mercado — LA MEJOR senal del proyecto

Fuentes: Whelan (2025) "Agreeing to Disagree: The Economics of Betting
Exchanges" (200K partidos Betfair, order book por segundo, 902K trades);
Franck, Verbeek & Nuesch (2013, J. Econ. Behavior & Org.); Noon (2014,
Imperial College, Kelly con lay + comision).

### Hallazgos estructurales

1. **Makers ganan, Takers pierden**: +0.6% vs -2.5% por trade pre-partido
   (t=11.8). Las perdidas del Taker se aceleran no-linealmente en longshots.
2. **Betfair last-price es el predictor no sesgado mas eficiente conocido**:
   overround medio 0.003 en 200K partidos.
3. **Franck 2013: en el 19.2% de partidos top-5 existe arbitraje libro-
   exchange; los LIBROS publican cuotas demasiado altas vs Betfair**.
   Apostar directo el lado del libro (sin cubrir) tiene EV positivo.
4. Noon: Kelly generalizado con lay+comision resoluble numericamente en
   milisegundos (interior point) para 4 mercados solapados.

### IMPLEMENTADO: compute_exchange_signal() en consensus_signal.py

Ancla de verdad = cuotas del exchange (Betfair/Matchbook/Smarkets) del
payload real de The Odds API (verificado presente). Edge cuando la mejor
casa blanda paga sobre devig(exchange).

### Validacion propia (scripts/exchange_signal_validation.py)

Referencia justo = cierre Betfair (BFECH/CD/CA); ejecucion = cierre B365;
954 senales pooled (edge>=1%):

| Liga | Senales | Yield | CLV medio | %CLV>0 |
|---|---|---|---|---|
| SerieA | 207 | +15.3% | +9.76% | 98% |
| LaLiga | 189 | +11.5% | +9.87% | 98% |
| Premier | 212 | +11.0% | +9.75% | 98% |
| Ligue1 | 183 | -6.4% | **+10.27%** | 95% |
| Bundesliga | 163 | -9.2% | **+9.57%** | 99% |
| **POOLED** | **954** | **+5.26%** | **~+9.9%** | **~98%** |

CLV positivo con signo consistente en 5/5 ligas y ~98% de bates -> la
senal mas robusta del proyecto (vs consenso-promedio Kaunitz: 107 senales,
mismo CLV pero menos volumen y menos consistencia).

### Sesgo de arbirto (papers de arbitro, NO implementado por falta de datos)

- Presion de grada confirma sesgo pro-local en tarjetas: sin publico
  (Covid) los visitantes recibieron ~20% menos amarillas (Bryson et al.).
- Deutscher et al.: arbitros Bundesliga con volumen anomalo en O/U 2.5
  en Betfair (sospecha de amaño).
- Nuestros CSV historicos no traen arbitro (NULL_FEATURES f_ref_*) ->
  backfill via API-Football seria prerequisito para features de arbitro.

## 18. Ronda 5: calibracion vs accuracy, timing y trusted-edge

Fuentes: Wunderlich & Memmert (2024, ScienceDirect, ML para betting NBA);
"Inefficient Forecasts at the Sportsbook" (MLB line movement, 3.681 juegos,
4 casas, tiempo real); BetBetter (11.7M snapshots, 52 casas, 2026); repos
Edge-Radar.

### Hallazgos

1. **CRITICO: seleccionar modelo por CALIBRACION > accuracy**
   Wunderlich & Memmert: elegir el modelo por calibracion dio ROI +34.69%
   vs -35.17% por accuracy. Kelly solo funciona con modelo bien calibrado.
   -> nuestro entrenamiento ya selecciona stacking por net-Brier OOF ✓ y
   usa Brier (no accuracy) como objetivo ✓.

2. **Los libros SOBRE-REACCIONAN (autocorrelacion negativa de cambios)**
   MLB: cambios de linea negativamente autocorrelados = violacion de
   eficiencia debil; simple estrategia apostando al equipo cuyo precio cae
   con movimiento 90-min >= umbral rindo 10-13%.

3. **El precio se forma DÍAS antes; los favoritos se acortan hacia el cierre**
   (BetBetter): a 24h del inicio el precio ya esta a 0.6pt del cierre; el
   open sobrevalora longshots y el cierre lo corrige. "Si te gusta el
   favorito, apuesta pronto; si te gusta el underdog, tarde."
   -> nuestro grab de apertura 09:55 y _USE_OPENING_ODDS capturan el OLV.

### IMPLEMENTADO: TRUSTED_EDGE_CAP en kelly_quarter.py

El edge declarado >15% casi siempre es sobreestimacion (calibracion):
- Dimensionar con edge_for_sizing = min(edge, 0.15)
- Reportar el edge bruto (para CLV/audit) y anotar "capado" en la razon.

### Evaluado NO-implementable ahora
- Autocorrelacion/sobrerreaccion: requiere tick data por minuto que no
  guardamos historicamente; el cron ya captura apertura->cierre (proxy).
- Stale-line exploitation: requiere polling sub-minuto (The Odds API ~1 min).

## 19. Ronda 6: OLV y ventaja local (papers de timing y COVID)

Fuentes: AgentBets "Line Movement Analysis" (OLV, 2026); Wunderlich et al.
(2021, PLOS One, 40K partidos COVID); multi-liga review McCarrick et al.
(2021); Bundesliga HA post-COVID (arXiv 2411.12509, temp 2016/17-2023/24).

### Hallazgos

1. **OLV (Opening Line Value)**: el edge disponible en cuotas de apertura vs
   cierre es 2-4%; el mercado se forma 1-7 dias antes y el cierre corrige
   longshots. "Si te gusta el favorito, apuesta pronto; si el underdog, tarde."
2. **Ventaja local post-COVID**: se redujo ~50% en estadios vacios (2020/21)
   pero VOLVIO al nivel pre-COVID en 2022/23 y 2023/24 (Bundesliga). Nuestros
   datos 2011-2026 promedian ambos regimenes -> ruido estructural leve, no
   accionable (no sabemos el publico al apostar).

### IMPLEMENTADO: OLV capturado en clv_tracker.py

- calculate_olv_captured(odds_bet, odds_opening, odds_closing): fraccion
  [0,1] del movimiento open->close que el precio ejecutado capturo.
- track_clv_record acepta odds_bet (real ejecutado) y registra olv_captured.
- Mejor atribucion que CLV crudo para apuestas tempranas: CLV puede ser
  negativo aunque capturaste todo el movimiento disponible (apostaste al
  mejor precio temprano).

### Evaluado NO-implementable
- Autocorrelacion negativa / sobrerreaccion de libros (MLB): requiere tick
  data por minuto no guardada historicamente.
- Stale-line (casa lenta vs exchange): requiere polling sub-minuto.
