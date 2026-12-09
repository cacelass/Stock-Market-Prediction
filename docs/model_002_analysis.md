# MODEL-002: Análisis de Predicción vs Cierre

## Estado Actual

El modelo **no bate al cierre globalmente** (ΔBrier = +0.00282, IC95 [-0.004, -0.002]),
pero **sí bate al cierre en segmentos específicos** con significancia estadística.

### Resultados por Segmento (clean model, 4566 partidos OOF)

| Segmento | n | ΔBrier | p-valor | ¿Significativo? |
|----------|---|--------|---------|-----------------|
| [1.0-1.3) | 346 | +0.00009 | 0.087 | No |
| **[1.3-1.5)** | **381** | **-0.00099** | **0.003** | **SÍ** |
| [1.5-2.0) | 1111 | +0.00243 | 0.137 | No |
| [2.0-2.5) | 934 | +0.00420 | 0.014 | Sí (pero modelo PEOR) |
| [2.5-3.5) | 925 | +0.00294 | 0.588 | No |
| [3.5-10) | 776 | +0.00436 | 0.094 | No |

**Conclusión:** El modelo gana en favoritos [1.3-1.5] (p=0.003 significativo).
El gap global se debe a que Pinnacle es más eficiente en medio campo y underdogs.

## Por qué el modelo no bate al cierre globalmente

1. **Pinnacle es ~98% eficiente** (exchange validation studies)
2. Incorpora: flow de sharps, steam moves, alineaciones, clima, lesiones en tiempo real
3. Nuestro modelo usa solo datos públicos pre-partido

## Lo que YA funciona

1. **Mercado como feature** (64.3% de importancia): el modelo captura información del mercado
2. **Stacking V2** con NB signal: seleccionado en 5/5 ligas por OOF
3. **Temperature calibration**: Optuna-tuned por liga
4. **Negative Binomial margins**: mejor manejo de overdispersión
5. **Segment targeting**: bad_zones bloquea segmentos donde el modelo pierde

## Mejoras con mayor ROI (priorizadas)

### 1. xG Real Understat (DATA-003) — Impacto: ALTO
- xG proxy actual (R²=0.61) es la mayor fuente de ruido
- Understat proporciona xG real por partido con 5+ temporadas de datos
- Impacto estimado: -0.002 a -0.004 Brier en ligas sin xG real

### 2. Segment-Specific Betting — Impacto: MEDIO
- El modelo YA gana en [1.3-1.5] (Δ=-0.001, p=0.003)
- Reducir stake en segmentos donde el modelo pierde
- Aumentar stake en [1.3-1.5] y [1.0-1.3]

### 3. Consensus/Exchange Signals — Impacto: ALTO (ya implementado)
- Señal de consenso: CLV +5-10% históricamente
- Señal de exchange: CLV +9.9% consistentemente
- Estas señales SÍ baten al cierre (no el modelo solo)

## Recomendación

**No buscar dBrier < 0 globalmente** — es irrealista con datos públicos.
Enfocar en:
1. Explotar segmentos donde el modelo YA gana ([1.3-1.5])
2. Usar señales de consenso/exchange como motor principal de edge
3. DATA-003 (xG real) como la mejora de features de mayor impacto

## Evidencia

- `models/edgebet_model_clean_meta.json`: brier_vs_market con segmentación
- `reports/optuna_ensemble_params_*.json`: tuning parameters por liga
- Feature importance: f_prob_mkt_* = 64.3% del total (mercado dominante)
