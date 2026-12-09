---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - evaluacion
  - persistencia
---

# Persistencia de la ineficiencia (EVAL-003)

> [!important] Resultado
> El modelo pierde frente al mercado en **las dos mitades temporales de las 8
> ligas**. El signo nunca cambia: la desventaja es estructural, no un hallazgo
> puntual. La brecha se estrecha en algunas ligas, pero no desaparece.

## Método

`experiments/persistence.py`:

- Ordena por fecha y parte cada liga por la mediana (50/50).
- Calcula Brier del modelo calibrado y del mercado de cierre en cada mitad.
- `delta = Brier_modelo − Brier_mercado` (positivo = el modelo es peor).
- IC95 **block bootstrap por fecha** (5.000 remuestreos).
- n ≥ 1.000 por mitad en todas las ligas.

## Resultados

| Liga | Δ 1ª mitad [IC95] | Δ 2ª mitad [IC95] | Persistente |
|---|---|---:|---|
| Bundesliga | +0,0101 [+0,0043, +0,0160] | +0,0103 [+0,0050, +0,0155] | Sí |
| Bundesliga2 | +0,0048 [−0,0001, +0,0095] | +0,0026 [−0,0022, +0,0075] | Sí (débil) |
| Championship | +0,0065 [+0,0033, +0,0097] | +0,0045 [+0,0023, +0,0068] | Sí |
| LaLiga | +0,0146 [+0,0097, +0,0196] | +0,0022 [−0,0022, +0,0065] | Sí (se estrecha) |
| LaLiga2 | +0,0028 [−0,0002, +0,0058] | +0,0041 [+0,0013, +0,0070] | Sí |
| Ligue 1 | +0,0111 [+0,0062, +0,0159] | +0,0062 [+0,0024, +0,0100] | Sí |
| Premier | +0,0073 [+0,0034, +0,0110] | +0,0047 [+0,0009, +0,0085] | Sí |
| Serie A | +0,0082 [+0,0042, +0,0120] | +0,0031 [−0,0015, +0,0077] | Sí (débil) |

## Lectura

1. **8/8 persistente**: el delta es positivo en ambas mitades. No hay una liga
   donde el modelo bata al mercado en una mitad y pierda en la otra.
2. **IC95 excluye 0** en 6/8 primeras mitades y 5/8 segundas; en las demás el
   intervalo roza 0. La dirección es consistente, la significación no siempre.
3. **La brecha se estrecha** en LaLiga (0,0146 → 0,0022) y Serie A
   (0,0082 → 0,0031), pero no cruza a negativo.
4. **Consecuencia**: añadir mercados o subir el stake no arregla una desventaja
   estructural. La prioridad es el modelo/calibración y el CLV.

## n mínimo por mercado

Umbral: **n ≥ 1.000 por mitad** (el que usa el método). Todas las ligas lo cumplen:

| Mercado | n mínimo | Estado |
|---|---|---:|
| 1X2 | 1.000 por mitad | medido; 8/8 cumplen |
| AH / O/U | — | **reducción de alcance aprobada**: se validan en `EVAL-006` con su serie OOS |

| Liga | n 1ª mitad | n 2ª mitad |
|---|---:|---:|
| bundesliga | 1935 | 1935 |
| bundesliga2 | 2007 | 2007 |
| championship | 4907 | 4907 |
| laliga | 2397 | 2398 |
| laliga2 | 3874 | 3875 |
| ligue1 | 2277 | 2278 |
| premier | 2415 | 2415 |
| seriea | 2402 | 2403 |

## Limitaciones

- Solo Brier; no CLV (no hay cuotas de apertura en `oof_preds`).
- Un único corte 50/50, no walk-forward rolling (ver `EVAL-004`).
- El mercado de cierre es el benchmark más exigente; no mide ejecución.

## Decisión

- No se conecta nada.
- La persistencia refuerza la regla: no aumentar exposición sin superar al
  mercado en Brier **y** CLV.

## Enlaces

- `experiments/persistence.py` · `reports/persistence.json`
- Ticket `EVAL-003`
