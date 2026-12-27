# design-audit-2026-12-27

Revisión de diseño de software (ronda 2026-12-27) ejecutada sobre `docs/PLAN_REVISION_DISENO.md`.
Ocho etapas aprobadas por el usuario, una por commit, con rama `refactor/design-audit-2026-12-27`.

## Specs

- S1: H1+H2 — La ruta de base de datos por defecto se resuelve en un único lugar (desde `Config.DEFAULT_CONFIG`); `DatabaseConnection`, `validador`, `backup` y `main` usan el mismo default, `--backup` usa `Config`, y los scripts `scripts/*.py` resuelven la BD vía `Config`/`APD_DB_PATH` con override opcional por argumento en lugar de rutas literales.
- S2: H3+H5 — `scripts/actualizar_postulantes.py` delega el congelado de postulantes en el repositorio (sin `ESTADOS_CERRADOS` ni INSERT local duplicado), cierra scraper y DB en `finally`, y propaga errores al código de salida (`main()` devuelve distinto de 0 si hubo errores). `pipeline_core._esperas_corrida` y `stateful.completar_desde_bd` acotan las excepciones capturadas y registran la causa en vez de degradar silenciosamente a defaults o listas vacías.
- S3: H4 — El validador no ejecuta SQL directo ni N+1 consultas: accede a los datos vía repositorio/consulta agregada de la capa `database`, y su `main` usa la misma resolución de ruta de S1.
- S4: H6+H7+H8+H14 — Dominio limpio y duplicaciones: `vigente_en`/`_aplica_rango` viven en `dominio.py` y se reexportan desde `docentes` (sin que `embudo` importe `docentes`/yaml); `iges_con_cambio_estado` existe una sola vez y `stateful` escribe por `OfertaRepository`; `config_informe` reutiliza `materias_de_oblea` (normalización única); la ruta base de artefactos de oblea se expone en `Config` y se inyecta en lugar de `base="docentes/obleas"` relativo al cwd.
- S5: H9+H10+H13 — `ExcelExporter` usa `database.batch_size` y `output.directory` de `Config`, calcula columnas reales en la hoja Metadatos y acota el `except` de `export_data` a errores de exportación; `CustomHttpAdapter` recibe los ciphers de `Config.ssl.ciphers`; el transporte Telegram se centraliza en `utils/telegram.py` (token/timeout inyectables, una sola sesión HTTP) y el listener lo usa en lugar de `requests.get/post` crudos.
- S6: H11+H12+H18 — `APDScraper` usa `RetryConfig.API_HTTP` en lugar de constantes duplicadas, recibe limiter/reloj inyectables (el pacing no depende de `time` global), `scripts/actualizar_postulantes.py` no duplica el sleep del limiter, `fetch_faceta_distritos` delega en `_fetch_faceta`, se elimina el `except json.JSONDecodeError` inalcanzable y se actualiza el docstring.
- S7: H15+H17 — Las barreras CLI registran `exc_info=True` de forma consistente y los loggers usan el namespace `apd_scrap`; `reporte.py` usa `dominio.clave_escuela` (no el privado de `embudo`) e inyecta el contexto de ejecución (variables `GITHUB_*`) como parámetro opcional.
- S8: H19+H20 — Se elimina el código muerto de `exporters/formatters.py`; los scripts que escriben en BD tienen tests con base temporal y carga común; `main.py` importa `slug_docente`/`ruta_oblea_docente` directamente de `apd_scrap.docentes`.
- S9: H16, H21, H22 — Solo documentados: semántica fail-soft de `fetch_oblea`, deuda SRP de `Config.get_api_query_params`/`get_output_filename`, reexports de test y tipado mixto de la fachada de pipeline. No se cambia comportamiento.

## Tasks

- T1 (S1): E1 — rutas de BD consistentes; commit: 6966d91 ✅
- T2 (S2): E2 — errores y cierre de recursos; commit: e9276dc ✅
- T3 (S3): E3 — validador en capa de datos; commit: ba0c212 ✅
- T4 (S4): E4 — dominio limpio y duplicaciones; commit: 42aac7b ✅
- T5 (S5): E5 — Config en exporters, SSL y Telegram; commit: a8a71c3 ✅
- T6 (S6): E6 — scrapers: reintentos, pacing y limpieza; commit: d0fe888 ✅
- T7 (S7): E7 — observabilidad e informe; commit: 4d1a39e ✅
- T8 (S8): E8 — limpieza y cobertura de scripts; commit: a68b807 ✅

## Log

- L1 (usuario, verbatim): «ejecute plan de analisis de diseño»
- L2 (usuario, verbatim): «ok. inicie» — confirma ejecución de las etapas E1–E8 propuestas en el informe (hallazgos H1–H22; H16/H21/H22 solo documentados).
- L4 (usuario): «recuerde realizar todo lo posible en sub agentes para preservar el contexto principal» — etapas restantes E3-E8 delegadas a workers `gentle-ai-worker`; el hilo principal coordina, revisa y commitea.
- L3: Rama de trabajo `refactor/design-audit-2026-12-27` creada desde `main` (commit base 7a74d55). Worktrees `.review-wt/` no se tocan.

- L5: Etapas E1–E8 completadas por workers `gentle-ai-worker` (E3, E7, E4, E6, E5, E8) con revisión y commit del hilo principal. Suite completa: 856 passed. Hashes: E1 6966d91, E2 e9276dc, E3 ba0c212, E4 42aac7b, E6 d0fe888, E5 a8a71c3, E8 a68b807, E7 4d1a39e. README actualizado con estimación de tamaño de código.
- L6: S9 (solo documentar, sin cambios de comportamiento): (a) `apd_scrap/oblea.py:178-186,215-218` convierte `RequestException` en `[]` igual que "sin oblea"; revisar al reactivar el generador offline de oblea (`fetch_oblea` no está en el pipeline de corrida); (b) `apd_scrap/config.py:324-374` `Config.get_api_query_params`/`get_output_filename` mezclan SRP de scraper/salida; revisar al tocar la capa de query API; (c) `apd_scrap/pipeline.py:20-29` y firmas tipadas mixtas en `pipeline_docentes.py:24,46,106` / `pipeline_core.py:47`; revisar cuando los tests migren a factorías inyectadas.
