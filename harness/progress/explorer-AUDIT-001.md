# explorer · AUDIT-001

- **Fecha:** 2026-12-08
- **Veredicto:** ok

## Respuesta
Hay piezas parciales reutilizables: JSONL en append mode, timestamps UTC, hashing SHA-256 y redacción de texto. Ninguna implementa el contrato completo: no encontré eventos tipados/versionados, IDs de correlación/causación, secuencia monotónica, cadena de hashes, validación de integridad ni protección contra sobrescritura/borrado.

## Dónde está
- agents/audit.py:42-47,50-111: mejor patrón de JSONL append y lectura; timestamp UTC en :77, append en :90. Campos actuales son de ejecución de agente, no un esquema de dominio.
- agents/gstack/stack.py:232-248,286-295: log de pasos JSONL con timestamp e índice local, pero dicts ad hoc sin versión, causalidad ni secuencia persistente.
- agents/redaction.py:54-100 y agents/tests/test_redaction.py:95-128: redacción reutilizable de texto y prueba de redacción del audit log; agents/core/base_agent.py:167-172 la aplica antes de audit.record.
- agents/tools/cache_tool.py:34 serializa JSON con sort_keys=True (usa MD5 para cache); SHA-256 solo aparece en usos ajenos a auditoría: agents/tools/code_analysis_tool.py:57 e inversion/sentiment/newsapi/fetcher.py:25.
- inversion/trading/paper.py:30-42,51-65,110-129 y tests/test_paper.py:35-53,76-78: operaciones tipadas como dataclass y acumuladas en memoria; no se persisten.

## Riesgos y sorpresas
 audit.record traga errores de escritura (agents/audit.py:64,90-94) y read_entries omite JSON corrupto (:96-111): comportamientos contrarios al rechazo requerido. Append mode no impide edición/borrado. redactar recibe strings; el módulo declara que no toca AgentResult.data (agents/redaction.py:29-31), así que un evento estructurado necesita redacción de sus valores antes de serializar. Los archivos de inversión encontrados son principalmente reportes/datasets sobrescribibles, no un almacén de eventos (inversion/monitoring/drift.py:97-99).

## Sin verificar
Búsquedas acotadas a inversion/, tests/ y agents/; no ejecuté tests ni inspeccioné sistemas externos de persistencia. No encontré usos de secuencia/correlation/causation ni canonicalización/hash-chain en esas rutas.
