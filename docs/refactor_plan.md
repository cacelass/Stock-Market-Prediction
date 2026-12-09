# Plan de refactor (REFACTOR-001..005)

## Regla

Un refactor **no cambia comportamiento**. Se hace en una sesión dedicada, con
la suite completa en verde antes y después, y un commit por módulo extraído.
No se aborda a mitad de una campaña de tickets: romper imports en `scan` o
`train` cuesta más que la deuda que elimina.

## Orden y cortes propuestos

| Ticket | Fichero | Corte |
|---|---|---|
| REFACTOR-001 | `models/audit_and_redesign.py` (3.347) | `training/dc_fit` (nuevo), `training/calibration` (nuevo), `training/stacking` (nuevo), `training/diagnostics` (nuevo); `audit_and_redesign.py` queda como fachada y re-exporta |
| REFACTOR-002 | `cli/scan.py` (2.531) | paquete `cli/scan/` con `fetch`, `loaders`, `signals`, `risk`, `reporting`; `scan.py` como entrypoint |
| REFACTOR-003 | `cli/agents.py` (2.225) | separar comandos de maintenance, data, audit y utilidades |
| REFACTOR-004 | `betting/ev_calculator.py` (2.032) | `betting/devig_methods` (nuevo), `betting/ev` (nuevo), `betting/staking` (nuevo), `betting/zones` (nuevo) |
| REFACTOR-005 | `data/make_dataset.py` (1.959) | `data/sources/football_data` (nuevo), `understat` (nuevo), `apifootball` (nuevo), `odds` (nuevo); orquestador aparte |

## Protocolo por ticket

1. Rama/worktree propia; baseline `./init.sh` en verde.
2. Extraer **sin cambiar firmas públicas**; re-exportar desde el módulo viejo.
3. Ejecutar tests del módulo + `tests/test_docs_counts.py` + `./init.sh`.
4. Medir CRAP/mutación del módulo extraído (`mutation crap_report`).
5. Commit atómico; si algo falla, rollback completo del corte.
6. Al final, actualizar `docs/deuda_tecnica.md` y el vault.

## Por qué no ahora

- Cada corte toca imports usados por decenas de tests y por el cron.
- La campaña actual ya dejó 700+ tickets de papers/RD y el pipeline estable.
- Un refactor a medias es peor que la deuda: mezcla cambios funcionales con
  movimientos y hace imposible el rollback selectivo.

Los cinco tickets quedan **bloqueados** con esta referencia hasta que se abra
una sesión de refactor con presupuesto propio.
