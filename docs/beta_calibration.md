---
type: referencia
status: active
created: 2026-11-18
tags:
  - edgebet
  - calibracion
  - beta
  - paper
---

# Beta calibration one-vs-rest (PAPER-050)

> [!warning] Resultado
> Beta calibration one-vs-rest **empeora** el Brier en 4/4 ligas frente al
> modelo ya calibrado. El paper es binario; trasladarlo a 1X2 con tres
> calibradores independientes y normalizar no funciona. No se conecta.

## Método

`experiments/beta_calibration.py`:

- Para cada clase (home/draw/away): `logit(q) = a·log(p) − b·log(1−p) + c`.
- Ajuste en la primera mitad temporal; evaluación en la segunda.
- Normalización de las tres probabilidades beta.
- Comparación con las probabilidades ya calibradas (OOF).

## Resultados

| Liga | Brier raw | Brier beta | Mejora |
|---|---:|---:|---:|
| LaLiga | 0,5755 | 0,5773 | **−0,0017** |
| LaLiga2 | 0,6263 | 0,6264 | **−0,0002** |
| Bundesliga | 0,5854 | 0,5892 | **−0,0038** |
| Premier | 0,5781 | 0,5797 | **−0,0016** |

## Lectura

1. **No mejora**: el signo es negativo en 4/4. La normalización de tres
   calibradores binarios introduce ruido.
2. **El paper es binario**; el caso 1X2 no es una extensión directa.
3. **Platt/isotónica ya cubren** la calibración en producción; beta no aporta.
4. **No se conecta**.

## Decisión

`PAPER-050`: probado, no aporta. Se documenta y se cierra como
**evaluado, no conectado**.

## Enlaces

- `experiments/beta_calibration.py` · `reports/beta_calibration.json`
- `docs/calibracion_comparativa_2026.md`
- `docs/papers/registry_102.json` (PAPER-050)
