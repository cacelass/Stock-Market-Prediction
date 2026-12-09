# Decisión: recalibración tail-only (MODEL-042)

> **Estado: NO activar en producción.** El mecanismo queda implementado pero
> desactivado por defecto (`tail_calibration_enabled=false` en
> `reports/edge_config.json` para cada liga). La evidencia OOF (periodo completo
> y tramo reciente 2024-2026) no muestra ninguna mejora significativa con IC95;
> en varios segmentos la recalibración empeora el Brier.

## Contexto

El modelo pierde sistemáticamente frente al mercado en el segmento underdog del
local: en `reports/edge_config.json` el audit mide ΔBrier>0 (peor que el
mercado) en laliga [2.5-3.5) (+0.0077) y [3.5-99) (+0.0091). La isotónica
GLOBAL (CAL-002) empeora el Brier OOF (+1.2 miliBrier en LaLiga) y está
desactivada en producción (`iso_h=iso_a=None`). La hipótesis de MODEL-042 era
calibrar SOLO la cola (home_odds ≥ 2.5) dejando el resto del simplex intacto,
para corregir el sesgo underdog sin arrastrar el daño de la calibración global.

## Mecanismo implementado

- `TailOnlyCalibrator` en `edgebet/calibration/calibrate.py`: ajusta una
  isotónica SOLO con las muestras `home_odds >= lo` (default 2.5) y en `predict`
  transforma únicamente esas filas; fuera de la cola devuelve `p_raw` intacto.
  Sin `odds_h` (partido sin cuota de mercado) o sin suficientes muestras en la
  cola (`min_samples>30`), `predict` es la identidad.
- `_dc_probs_calibrated` (edgebet/models/dixon_coles.py) acepta
  `tail_calibrator` opt-in; el flujo posterior (renormalización del simplex,
  cap de empate 0.45, draw model, stacking, temperature) es idéntico.
- `resolve_tail_calibrator` (calibrate.py): devuelve el calibrador SOLO si
  `edge_config[liga].tail_calibration_enabled=true` Y el modelo guardado expone
  `iso_tail_home` ajustado. En cualquier otro caso devuelve `None` → el scan
  produce exactamente las probs raw actuales (regresión garantizada).
- `train_clean` acepta `tail_calibration_enabled` (default false) y persiste
  `iso_tail_home` en el modelo (`save_clean_model`/`load_clean_model`).
- El audit conserva el valor previo de `tail_calibration_enabled` por liga; por
  defecto nunca lo activa.

## Evidencia (OOF, cross-fit 5 folds temporal, sin shuffle)

Metodología: `reports/oof_preds_{liga}.parquet` (14 columnas, mismo holdout que
el audit), probs de mercado con normalización Shin, isotónica cross-fit solo
con filas `home_odds>=2.5`, renormalización del simplex con cap de empate 0.45,
IC95 por bootstrap de bloques (block=10, 1000 iteraciones). ΔBrier = Brier(raw)
− Brier(mercado); valores negativos = el modelo gana al mercado.

### Periodo completo (2014-2026)

| Liga | Segmento | n | ΔBrier raw | ΔBrier tail | IC95 tail | Veredicto |
|---|---|---|---|---|---|---|
| laliga | [2.5-3.5) | 4566 | +0.0055 | −0.00028 | [−0.0038, +0.0031] | mejora no significativa |
| laliga | [3.5-99) | 4566 | +0.00314 | +0.00309 | — | sin cambio |
| laliga2 | [2.5-3.5) | 6171 | +0.00469 | +0.00203 | [+0.0001, +0.0041] | mejora, sigue perdiendo |
| laliga2 | [3.5-99) | 6171 | +0.00126 | +0.00088 | — | mejora marginal |
| premier | [2.5-3.5) | 4580 | +0.00477 | +0.00366 | — | mejora marginal |
| premier | [3.5-99) | 4580 | +0.00245 | +0.00295 | — | empeora |
| bundesliga | global | 3668 | Brier3 0.19738 | 0.19744 | — | empeora |

### Tramo reciente (2024-2026) — lo que importa para hoy

| Liga | Segmento | n | ΔBrier raw | ΔBrier tail | IC95 tail | Veredicto |
|---|---|---|---|---|---|---|
| laliga | [2.5-3.5) | 768 | −0.00093 | +0.00016 | — | EMpeora |
| laliga | [3.5-99) | 768 | −0.00051 | +0.00192 | — | empeora (−0.00243) |
| laliga2 | [2.5-3.5) | 891 | +0.00584 | +0.00400 | [−0.0041, +0.0123] | mejora no significativa |
| laliga2 | [3.5-99) | 891 | +0.00541 | +0.00824 | — | empeora |
| premier | [2.5-3.5) | 774 | −0.00174 | +0.00016 | — | empeora |
| premier | [3.5-99) | 774 | −0.00069 | −0.00283 | [−0.0116, +0.0068] | mejora, IC ancho |

## Lectura de la evidencia

1. **Ninguna liga/segmento gana al mercado con IC95 tras la recalibración tail.**
   El único segmento con IC95 que no cruza cero (laliga2 [2.5-3.5) periodo
   completo) mejora pero sigue perdiendo (+0.00203) y en el tramo reciente su
   IC es ancho [−0.0041, +0.0123].
2. **El tramo reciente contradice la señal del periodo completo**: en laliga el
   modelo ya NO pierde en la cola (ΔBrier raw −0.00093) y la tail la empeora
   (+0.00016). No hay un sesgo underdog sistemático que corregir hoy.
3. **Discrepancia con `edge_config.json`**: el audit mide laliga [2.5-3.5)
   +0.0077, pero la medición sobre las últimas 3 temporadas da −0.00093; el
   segmento ganador del enunciado (laliga2 [2.5-3.5), −0.00355) da +0.00469 en
   periodo completo y +0.00584 en reciente. La definición de holdout del audit
   difiere de la usada aquí → el flag de `edge_config.json` no debe usarse para
   activar nada sin re-medir con la misma definición.

## Decisión

**NO activar** `tail_calibration_enabled`. Mantener la palanca implementada y
documentada para poder re-evaluarla si el sesgo underdog reaparece
(monitorizando ΔBrier por segmento en el audit). Cualquier futura activación
requiere: (1) re-medir con el mismo holdout del audit, (2) ΔBrier tail con IC95
estrictamente < 0 en el tramo reciente, y (3) gate MODEL-001.

## Referencias

- CAL-002: `docs/calibracion_isotonica_decision.md` — isotónica global empeora
  Brier OOF y está desactivada en producción.
- MODEL-041 / Mar-Co: mismo patrón de palanca opt-in con default off
  (`mar_co_enabled`, `docs/mar_co_produccion.md`).
- Evidencia numérica adicional en `harness/progress/` (informes del explorer) y
  en los ficheros `reports/oof_preds_{liga}.parquet`.