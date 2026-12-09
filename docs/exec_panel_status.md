# `make exec-panel-status` (EXEC-004)

Diagnóstico read-only del panel de ejecución. Lee
`reports/edge_config.json` → `_execution_params.books` y muestra:

- casas configuradas, confirmadas y **excluidas del EV**;
- comisión y `max_stake` por casa;
- la ruta y el campo exactos para confirmar cada casa pendiente.

No modifica la configuración ni usa red.

## Uso

```bash
make exec-panel-status
uv run python tasks.py exec-panel-status
```

## Reglas

- `account_confirmed` debe ser un **bool**; un string `"true"` se trata como
  `false` (fail-safe: no se inventan cuentas).
- Solo las casas confirmadas entran en `BookPanel.confirmed_panel()`, que es
  el panel que usan el scan y el techo.
- Sin panel configurado, el EV usa el máximo bruto de mercado (sin comisión
  ni filtro de casas reales); el comando lo avisa.

## Tests

`tests/test_exec_panel_status.py`:

- lista confirmadas/no confirmadas y comisiones;
- hints con ruta y campo exactos;
- no modifica el fichero;
- sin panel no revienta;
- registrado en `TASKS` y en el Makefile.
