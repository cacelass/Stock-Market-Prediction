---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - calibracion
  - cuotas
---

# Cuotas mal calibradas por bin (CAL-008)

> [!warning] Resultado
> El modelo se desvía >2 SE en **33 bins** de probabilidad de mercado (28 con n≥10); el
> mercado se desvía en muchos menos. El patrón no es uniforme: el modelo
> sobreestima longshots y subestima favoritos. La calibración global (Platt)
> no corrige esto; no se conecta ninguna señal.

## Método

`experiments/mispriced_odds.py`:

- `p_mercado` = probabilidad implícita devigada por partido/resultado.
- Bins de 0,05–0,10.
- `residual = media(p) − frecuencia observada`; SE binomial; flag si |residual| > 2 SE.
- 8 ligas, 1X2, cuotas de cierre.

## Ejemplos de bins marcados

| Liga | Bin | n | Residual modelo | Residual mercado |
|---|---|---:|---:|---:|
| LaLiga | 0,05–0,10 | 524 | **+2,9 pp** | +1,0 pp |
| LaLiga | 0,70–0,80 | 382 | **−6,2 pp** | −4,2 pp |
| Premier | 0,80–0,90 | 219 | **−7,1 pp** | −1,7 pp |
| Serie A | 0,80–0,90 | 144 | **−9,6 pp** | −4,3 pp |
| Ligue 1 | 0,05–0,10 | 311 | **+4,9 pp** | +1,5 pp |

(Los bins con n<10 se ignoran en la lectura; aparecen en el JSON. Con n≥10 quedan 28.)

## Lectura

1. **El modelo exagera los extremos**: sobreestima longshots (residual positivo
   en bins bajos) y subestima favoritos (residual negativo en bins altos).
2. **El mercado está mejor calibrado** en casi todos los bins; sus residuales
   son más pequeños, aunque no cero.
3. **Platt global no basta**: la corrección debe ser por bin o con cota
   inferior, no un único mapa monótono.
4. **No es una señal de value**: un residual de calibración no dice que la
   cuota esté mal; dice que el modelo está mal.

## Decisión

- No se conecta.
- Refuerza `CAL-007` y `SIZING-005`: la cola necesita tratamiento específico.
- Antes de usar una cuota como “mispriced”, exigir CLV OOS positivo.

## Enlaces

- `experiments/mispriced_odds.py` · `reports/mispriced_odds.json`
- `docs/combinadas_2026.md` · `docs/ah_oof_audit.md`
- Ticket `CAL-008`
