# Data quality score por partido (DATA-007)

Módulo: `edgebet/quality/match_quality.py`

- `match_data_quality_score(record)` devuelve un score 0-1 a partir de nulos, rangos, cuotas y fechas.
- `quality_gate_warning(score)` devuelve un mensaje si el score está bajo el umbral (0.7 por defecto).
- `build_quality_report(records)` genera un reporte JSON con score por partido y resumen.
- `write_quality_report(path, report)` persiste el reporte.

El score es un gate de aviso: no bloquea la generación de señales, pero se reporta para auditoría.
