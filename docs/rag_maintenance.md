# Mantenimiento del RAG (OPS-011)

> [!info] Regla
> Buscar sobre un índice viejo no da error: da la respuesta de ayer en
> silencio. La puerta (`harness gate`) avisa si el índice está desfasado;
> después de un commit que toque documentación, se reindexa con
> `make index-rag` (incremental).

## Qué se comprueba

`RagTool.status(root)` compara las huellas de los ficheros en disco con las
grabadas en los metadatos de la colección:

| Campo | Significado |
|---|---|
| `stale_files` | fichero indexado cuya huella cambió |
| `new_files` | fichero con contenido que no está en el índice |
| `deleted_files` | fuente indexada que ya no existe en disco |
| `up_to_date` | `True` si los tres están vacíos |

Los ficheros sin contenido (0/1 byte) se ignoran: no producen chunks y no
deben contar como "nuevos" (RAG-001).

## En la puerta

`harness gate` añade un check `rag` **informativo** (no bloquea):

- Si `RagTool.available()` es falso (sin chromadb), no se ejecuta.
- Si el índice está al día, no se añade ninguna entrada `rag`: el gate queda
  como estaba.
- Si está desfasado: `{"status": "warn", "check": "rag"}` con el número de
  ficheros y el comando para corregirlo.

Un `warn` no tumba la puerta: el RAG es una ayuda de contexto, no una
dependencia de producción. Pero el aviso queda en la salida de cada
`harness gate`/`harness finish` para que no se olvide.

## Después de un commit de docs

```bash
make index-rag                     # incremental: sustituye lo que cambió
uv run python -m agents --json run rag status   # up_to_date=True
```

`rag status` no reindexa nada; solo mide. El reindexado es incremental y
**sustituye** las entradas cambiadas, así que el índice no acumula versiones
viejas.

## Tests

`tests/test_harness_gate3.py` cubre el aviso: con un `RagTool.status`
monkeypatcheado a desfasado, `gate()` devuelve un `warn` con "RAG desfasado"
y sigue siendo `success=True`.

## Enlaces

- `agents/tools/rag_tool.py` · `agents/agents/harness_agent.py`
- `docs/shell_audit_2026-11-18.md` (H7, RAG-001)
- Ticket `OPS-011`
