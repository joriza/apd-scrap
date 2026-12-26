# design-block-a — implementación del Bloque A de la auditoría de diseño

Implementación de los 14 hallazgos A1–A14 aprobados por el usuario («implemente bloque A») de la auditoría de diseño del 2026-12-27 (SOLID/GRASP, acoplamiento, manejo de errores, testabilidad, consistencia), sin cambios funcionales observables salvo los defectos corregidos.

## Specs

- S1: «implemente bloque A» — implementar los hallazgos A1–A14 con disposición "implementar" de la auditoría entregada en esta sesión.
- S2: A1 — la ruta de BD del pipeline sale de `Config` (`database.path`) cuando no se inyecta `db_path` explícito; `--backup` y el pipeline usan la misma base.
- S3: A2 — `fetch_postulantes(designado=...)` combina los filtros `idoferta` y `designado` con `AND` en lugar de pisar `fq`.
- S4: A3 — existe una sola `ExportError`, la de `apd_scrap.exceptions` (subclase de `APDScrapError`); el exportador lanza esa y conserva la causa (`from e`).
- S5: A4 — lecturas críticas de repositorio/conexión (`estados_vigentes`, `get_all_*_paginated`, `get_count`) levantan `DatabaseError`; las de conveniencia conservan su contrato best-effort documentado.
- S6: A5 — `Config._override_with_env` reexpone atributos al final; `config.DB_PATH`/`LOG_*`/`OUTPUT_DIR`/`ENVIRONMENT` coinciden con `get()`.
- S7: A6 — la regla de materias autorizadas por docente se extrae a una función pura en `embudo.py` con ramas sin duplicados y sin cambio de comportamiento.
- S8: A7 — slug de docente y ruta de oblea viven en un único módulo (`docentes.py`); pipeline, listener y CLI usan esa fuente.
- S9: A8 — `embudo.evaluar` no muta la fila de entrada; acepta `dict` y `sqlite3.Row` y devuelve la marca `_horario_ilegible` en una copia dentro de `cand`.
- S10: A9 — el timeout de corrida multi-docente elimina la rama muerta y conserva el contrato de retorno 1.
- S11: A10 — el notificador se crea por fábrica inyectable en `CoreMixin`; `Notificador.enviar_texto` es público; el pipeline no importa desde la fachada `pipeline` y `main.py` no llama métodos privados.
- S12: A11 — `retry_with_backoff` y `retry_conditionally` validan `max_retries >= 1` (y delays no negativos) al construirse.
- S13: A12 — la versión mostrada en logs y metadatos sale de `apd_scrap.version` / `__version__`, sin literales contradictorios.
- S14: A13 — `validador.clasificar` no revienta con estado desconocido; `auditar_filtrado` filtra por distrito en SQL; `main()` cierra la conexión.
- S15: A14 — el listener envía mensajes por el transporte común `utils.telegram.send_mensaje` en lugar de duplicar el POST de Telegram.

## Tasks

- T1 [S2, S6, S13] config/datos: A1 db_path desde Config, A5 (descartado por falso positivo, test de paridad), A12 versión única → commit 8cb4165
- T2 [S3, S9, S10] scraper/dominio: A2 fq combinado, A8 embudo sin mutación, A9 timeout docs → commit d7bb993
- T3 [S4, S5, S12, S14] errores: A3 ExportError único, A4 lecturas críticas tipadas, A11 validación de retry, A13 validador → commits 8cb4165, 2b6adcb
- T4 [S7, S8, S11, S15] estructura: A6 autorizadas puras, A7 slug/ruta únicos, A10 notificador inyectable, A14 transporte Telegram común → commit 5e0c431

## Cierre

Bloque A completo en 4 slices: 8cb4165 (A1, A12, A3), d7bb993 (A2, A8, A9), 2b6adcb (A4, A11, A13), 5e0c431 (A6, A7, A10, A14). A5 descartado por falso positivo (test de paridad conservado). Suite completa: 663 passed (baseline 639). Sin push (decisión del usuario).

## Log

- L1 (usuario, verbatim): «Auditá el diseño de software (principios SOLID/GRASP, arquitectura y acoplamiento, manejo de errores, testabilidad, consistencia). Entregá hallazgos ordenados por impacto con evidencia y, para cada uno, indicá si conviene implementarlo, descartarlo con justificación o solo documentarlo — igual que las rondas DRY anteriores. Sin tocar código hasta que confirme etapas.»
- L2 (usuario, verbatim): «implemente bloque A»
- L3: Auditoría entregada con Bloque A (A1–A14 implementar), Bloque B (documentar) y Bloque C (descartar). Subagentes de exploración bloqueados por 429 del proveedor; exploración inline autorizada por el usuario («Autorizar lectura inline extendida»).
- L4: A5 descartado por falso positivo: `Config.__init__` ya llama `_expose_attributes()` después de `_load_config()` (`apd_scrap/config.py:112`), por lo que los atributos reflejan las env vars; el test de paridad quedó como regresión. A3 (`ExportError` único) se adelantó al slice 1 porque el archivo se tocó para A12 y pi-lens exigió `raise ... from e`.
- L5: Slice 1 commit 8cb4165 (A1, A12, A3) — tests nuevos tests/test_design_block_a.py; targeted 36 passed.
- L6: Slice 2 commit d7bb993 (A2, A8, A9) — RED observado en 3 tests; ajuste de contrato de no-mutación en tests/test_embudo.py y tests/test_embudo_v2.py; targeted 120 passed.
- L7: Slice 3 commit 2b6adcb (A4, A11, A13) — RED observado en 5 tests; se actualizó test_database (get_count propaga DatabaseError) y test_retry (max_retries=0 rechazado); delay negativo se mantiene permitido por test existente; targeted 105 passed.
- L8: A8 requirió además un lector de campos `dict | sqlite3.Row` en `publicada_12hs` (antes `row.get` fallaba con Row).
- L9: Slice 4 commit 5e0c431 (A6, A7, A10, A14) — RED observado en 5 tests; tests existentes que parcheaban `apd_scrap.pipeline.Notificador` migrados a `apd_scrap.notificador.Notificador`; fakes `fake_post` de test_listener aceptan `data` (transporte común usa `data=`); suite completa 663 passed (baseline 639).
- L10: Cierre de sesión documentado en `docs/SESION_2026-12-26_bloques_ab.md`. Revisión nativa `review-58c2f8741f719dec` (target `sha256:94d8fb68…3422c`) quedó en `reviewing` bloqueada por 429 code 1308 del revisor `zai/glm-5.3-flash`; retomar con STATUS fresco cuando haya cuota o se cambie el perfil de revisores.
