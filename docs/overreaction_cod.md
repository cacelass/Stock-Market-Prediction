---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - overreaction
  - cod
  - paper
---

# Overreaction a rachas (PAPER-006)

> [!warning] Resultado
> La dirección del paper se reproduce: los equipos con **COD bajo** (rinden
> por debajo de lo que el mercado esperaba) tienen mejor ROI y CLV que los de
> COD alto. Pero los IC95 del ROI **incluyen 0** con n=226–316. Es un
> candidato, no una estrategia conectable.

## Método

`experiments/overreaction_cod.py`:

- COD = media de `puntos reales − puntos esperados por las cuotas` en los
  últimos 10 partidos (esperado = 3·p_win + p_draw del devig de apertura).
- Señal: apostar al equipo con COD más bajo si la diferencia supera un umbral
  (0, 1, 2 puntos).
- Cuota de apertura; CLV apertura→cierre; sin look-ahead.
- Control: apostar al equipo con COD más alto.

## Resultados (umbral 1,0)

| Liga | n | ROI bajo COD | IC95 ROI | CLV | ROI alto COD (control) |
|---|---:|---:|---|---:|---:|
| LaLiga | 226 | +11,19 % | [−12,46, +38,01] | +1,32 % | −19,39 % |
| LaLiga2 | 316 | +1,69 % | [−17,05, +21,75] | +2,61 % | −9,66 % |
| Bundesliga | 226 | +12,83 % | [−9,60, +36,26] | +3,40 % | −2,20 % |
| Premier | 255 | +3,55 % | [−20,45, +30,20] | +0,94 % | +0,06 % |

Umbral 0 (siempre al COD bajo): ROI −2,62 %, −0,87 %, −3,32 %, +0,97 %.
Umbral 2: casi no hay señales.

## Lectura

1. **La dirección se reproduce**: COD bajo → mejor ROI y CLV; COD alto →
   peor. El control confirma el signo.
2. **No es significativo**: los IC95 bootstrap por fecha incluyen 0 en las 4
   ligas; n pequeño y win rate 32–39 % (apuestas de cuota alta).
3. **El CLV es positivo pero pequeño** (0,9–3,4 %); no compensa por sí solo.
4. **El paper usa 20 ligas × 12 temporadas**; aquí hay 4 ligas y un COD
   simplificado. La réplica no es exacta.

## Decisión

- **No se conecta**: candidato prometedor, pero falta potencia y replicación.
- Siguiente experimento: 8 ligas × todas las temporadas, COD exacto del paper,
  FDR por liga, PBO y block bootstrap; si el IC95 excluye 0 en ≥3 ligas, se
  propone shadow.

## Enlaces

- `experiments/overreaction_cod.py` · `reports/overreaction_cod.json`
- `docs/papers/registry_102.json` (PAPER-006; PAPER-016 duplicado)
- `docs/papers/plan_88.md`
