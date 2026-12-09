# Bloqueo de benchmark BTTS (MASTER AUDIT §10)

Fecha: 2026-12-03.

## Situación

Los OOF parquets no contienen cuotas BTTS (yes/no). El benchmark BTTS
requiere cuotas de mercado para comparar el modelo.

## Consecuencia

No es posible calcular un benchmark OOS independiente para BTTS sin extender
el pipeline de entrenamiento para persistir cuotas BTTS en los OOF.

## Estado

BLOQUEADO POR DATOS. Mismo bloqueo que O/U (ver ou_btts_benchmark_blocker.md).
El modelo BTTS se deriva de la matriz DC (mu_total), pero sin cuotas de
mercado no se puede evaluar su valor predictivo vs mercado.
