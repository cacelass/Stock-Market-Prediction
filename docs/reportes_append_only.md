# Informes de producción append-only (ISSUE-032)

Los informes que produce el pipeline son evidencia de auditoría. A partir de
esta feature cada entrada nueva de `reports/signals_log.jsonl` y
`reports/drift_history*.json` queda sellada y el historial no se puede destruir
por una lectura o una escritura defectuosa.

## Formato de una entrada

```json
{
  "timestamp": "2026-11-17T20:00:00+00:00",
  "brier_new": 0.205,
  "schema_version": 1,
  "checksum": "da015f83...43e771"
}
```

- `schema_version`: versión del esquema de esa entrada. Hoy vale `1` para
  `signals_log` y para `drift_history` (constantes
  `SIGNALS_LOG_SCHEMA_VERSION` y `DRIFT_HISTORY_SCHEMA_VERSION` en
  `edgebet/monitoring/drift.py`).
- `checksum`: SHA256 del JSON canónico de la entrada **sin** el propio campo
  `checksum`. Canónico significa claves ordenadas y separadores compactos, así
  que el orden de inserción de las claves no altera el hash.

El helper reutilizable vive en `edgebet/utils/report_integrity.py`
(`seal_entry`, `verify_entry`, `append_jsonl`, `read_jsonl`,
`read_json_history`, `write_json_history`). Cualquier informe nuevo que deba
ser auditable puede usarlo con su propio `schema_version`.

## Garantías

| Garantía | Comportamiento |
|----------|----------------|
| Esquema versionado | Toda entrada nueva lleva `schema_version`; las viejas sin metadatos se aceptan como legacy y no se invalidan. |
| Checksum por ejecución | El checksum se calcula al sellar. Al leer, una entrada con checksum que no cuadra se considera corrupta y se ignora. |
| Append-only (JSONL) | `signals_log.jsonl` solo se abre en modo append. Nunca se reescribe ni se trunca. |
| Append-only (historial JSON) | Las entradas existentes de `drift_history*.json` nunca se modifican ni se descartan: el array se republica entero de forma atómica para añadir la nueva. |
| Recuperación (JSONL) | Una línea ilegible o con checksum inválido se salta; el resto se sigue leyendo. Si el fichero termina a mitad de línea, se añade el `\n` que falta antes de la siguiente entrada. |
| Recuperación (historial JSON) | Un fichero ilegible se renombra a `<nombre>.corrupt-<timestamp>` y el historial se reinicia vacío. Las entradas corruptas de un fichero legible se respaldan y se saltan, pero las válidas permanecen. |
| Escritura atómica | `drift_history*.json` se publica con `tmp + os.replace`; un corte no deja un JSON a medias en la ruta activa. |

Nada de esto borra historial válido: la recuperación siempre conserva una copia
del original corrupto junto al fichero activo.

## Comprobar un informe

```python
from edgebet.utils.report_integrity import read_jsonl, read_json_history

entradas = read_jsonl("reports/signals_log.jsonl")       # solo válidas
historial = read_json_history("reports/drift_history_laliga.json")
```

Ambas funciones registran un `warning` con la línea o el fichero corrupto y
siguen devolviendo lo que sí es válido.

## Tests

- `tests/test_report_integrity.py`: sellado, checksum canónico, append-only y
  recuperación de JSONL/historial JSON corruptos.
- `tests/test_drift.py::TestProductionReportIntegrity`: integración con
  `DriftMonitor.check()` — las entradas que escribe llevan esquema y checksum,
  el log crece solo al final y un historial corrupto se respalda y reinicia.
