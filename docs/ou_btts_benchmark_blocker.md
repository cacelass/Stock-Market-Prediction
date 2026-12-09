# Bloqueo de benchmark O/U y BTTS (MASTER AUDIT §10)

Fecha: 2026-12-03.

## Situación

Los OOF parquets (reports/oof_preds_*.parquet) solo contienen:
- Probabilidades 1X2 (raw + calibradas).
- Outcomes reales (y_home_win, y_draw, y_away_win).
- Cuotas de cierre 1X2 (mkt_close_h/d/a).
- fold_id.

No incluyen:
- λ (lambda home/away) → necesario para O/U y BTTS.
- Cuotas O/U (over/under 2.5).
- Cuotas BTTS (yes/no).

## Consecuencia

No es posible calcular un benchmark OOS independiente para O/U ni BTTS
sin extender el pipeline de entrenamiento (audit_and_redesign + export_oof_predictions)
para persistir λ y cuotas O/U/BTTS.

## Requisito para desbloquear

1. Modificar export_oof_predictions para aceptar lambda_h, lambda_a y odds_ou/btts.
2. Modificar train_clean para pasarlos.
3. Reentrenar las 8 ligas.
4. Crear benchmark O/U/BTTS (Poisson desde λ, no-vig de cuotas O/U).

## Riesgo

Cambio en pipeline de entrenamiento → requiere validación completa y re-run
de todos los modelos. No se hace sin evidencia de que aporta valor (regla
fundamental del audit).

## Estado

BLOQUEADO POR DATOS. No se declara ventaja en O/U/BTTS.
