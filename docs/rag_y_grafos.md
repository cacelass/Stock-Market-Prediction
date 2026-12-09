# RAG, embeddings y grafos — estado (2026-11-16)

## Embeddings (RAG)

- Índice actualizado tras esta sesión: **13.789+ fragmentos de 815 fuentes**
  (embedder `onnx`).
- Incremental: +1.291 nuevos, 24 ficheros reindexados, 756 sin cambios.
- Cubre código, `docs/`, `harness/progress/`, el vault y `docs/knowledge/`.
- Los documentos nuevos están dentro:
  - `docs/modulos_huerfanos_decisiones.md`
  - `docs/deuda_tecnica.md`
  - `docs/rag_y_grafos.md`
  - `harness/progress/explorer-*.md`
  - `harness/progress/history.md`

Verificación:

```bash
uv run python -m agents --json run rag search --query "modulos_huerfanos_decisiones"
# → devuelve docs/modulos_huerfanos_decisiones.md

uv run python -m agents --json run rag search --query "deuda tecnica ruff E501"
# → devuelve docs/deuda_tecnica.md
```

## Grafos (graphify)

`graphify` es una herramienta **cross-repo** del workspace
(`/home/cancelas/Proyectos`), no un grafo interno de edgebet:

- `graphify build --root edgebet` devuelve `0 repo(s) found`: edgebet no es un
  workspace de servicios con routing keys ni DTOs cross-repo.
- `graphify-out/graph.json` (66 MB) es un artefacto antiguo (nov-5) y no se
  regenera desde edgebet.
- El grafo actualizado del workspace está en
  `/home/cancelas/.cache/graphify/Proyectos-2e707320/graph.json` (43 nodos,
  34 edges, 15 KB) y su resumen en `ARCHITECTURE_GRAPH.md`.

Para consultar dependencias internas de edgebet, el camino es el RAG
(embeddings + BM25) y los tests. Para el grafo cross-repo, ejecutar `graphify`
desde `/home/cancelas/Proyectos`, no desde el repo.

## Conclusión

- **RAG con embeddings:** actualizado y verificado.
- **Grafo cross-repo:** actualizado en el workspace; no se indexa en el RAG de
  edgebet para no contaminarlo con nodos de otros repos.
- **Grafo interno de edgebet:** no existe como grafo dedicado; el RAG cubre la
  búsqueda semántica y `graphify` el mapa cross-repo.
