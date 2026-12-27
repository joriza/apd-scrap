# indices-rendimiento — índices faltantes y cierre documental de reintentos

Índices de base de datos para consultas por distrito y vigencia, y cierre
documental del ítem 15 (reintentos crecientes ya implementados).

## Specs

- S1: Agregar `CREATE INDEX IF NOT EXISTS idx_ofertas_distrito ON ofertas (descdistrito)` a `CREATE_INDEXES_SQL` en `apd_scrap/database/schema.py`, de modo que `initialize_schema` lo cree idempotentemente. Las consultas con `descdistrito` como filtro líder (`save_ofertas` estados previos, `get_distrito_count`, `get_ofertas_paginated`, `validador`) deben usar el índice en `EXPLAIN QUERY PLAN`.
- S2: Agregar `CREATE INDEX IF NOT EXISTS idx_estado_historico_vigente ON estado_historico (ige) WHERE visto_hasta IS NULL` al mismo esquema para `estados_vigentes()`.
- S3: Actualizar `docs/BACKLOG_VERSIONADO.md` marcando el Pendiente 2 (reintentos crecientes de corrida completa) como HECHO, con referencias a commits `0dc6287`/`494ccdd` y tests existentes. Sin cambios de código de reintentos.
- S4: Tests nuevos en `tests/test_database.py` (o archivo de esquema existente) que ejecuten `initialize_schema` y verifiquen la existencia de ambos índices en `sqlite_master` y el plan de la consulta por distrito. Suite completa sin test de red en verde.

## Tasks

- T1 [S1, S2] Índices en `apd_scrap/database/schema.py` → commit 44b7ec0
- T2 [S4] Tests de esquema y plan de consulta → commit 44b7ec0
- T3 [S3] Cierre documental en `docs/BACKLOG_VERSIONADO.md` → commit 44b7ec0

## Log

- L1 (usuario, verbatim): «ok. arranque»
- L2 (usuario, verbatim): «realice todo lo posible en sub agentes, par preservar el contexto principal»
- L3: Plan acordado en `docs/PLAN_UNIFICADO.md` (Etapa 2, ítems 17 y 15). Evidencia de exploración: ítem 15 ya implementado (`0dc6287`, `494ccdd`); único índice faltante real `idx_ofertas_distrito` y opcional `idx_estado_historico_vigente`.
- L4: Implementado por worker y verificado en parent: S1-S4 cubiertos; focused 21 passed, suite completa (sin test de red) 692 passed. Commit `44b7ec0`.
