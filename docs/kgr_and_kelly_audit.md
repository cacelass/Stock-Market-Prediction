# Auditoría KGR y Kelly (MASTER AUDIT §5)

Fecha: 2026-12-03.

## Estados de KGR

- UNAVAILABLE: sin stake (fraction_staked <= 0) → se muestra "KGR n/d".
- ZERO: stake > 0 pero crecimiento ≈ 0 → "KGR 0.0000 (cero)".
- POSITIVE / NEGATIVE: crecimiento con signo.

No se convierte null en 0 (corregido en scan_display + telegram).

## Kelly

- kelly = max(0, (pm_blend * b - (1-pm_blend)) / b) donde b = odd_eff - 1.
- Fracción de Kelly aplicada por liga/zona.
- Cap 3% bankroll.
- Robust Kelly con incertidumbre (p_uncertainty=0.05).

## Hallazgo

KGR inexistente (sin stake) se mostraba como 0.0 en JSON. Corregido con
kgr_status. El filtro de viabilidad interpreta correctamente cada estado.
