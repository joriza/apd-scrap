# Sesión 2026-12-26 — Auditoría de diseño, Bloques A y B

Continuación de la sesión del 2026-12-26 (ver `docs/SESION_2026-12-26.md`):
auditoría de diseño read-only (SOLID/GRASP, acoplamiento, manejo de errores,
testabilidad, consistencia) e implementación del Bloque A (A1–A14) y
documentación del Bloque B (B2–B8), más el estado de las revisiones nativas
RDD. Rama: `feat/siguientes-caracteristicas`.

## 1. Auditoría de diseño (read-only)

- Pedido del usuario: «Auditá el diseño de software (...). Entregá hallazgos
  ordenados por impacto con evidencia y, para cada uno, indicá si conviene
  implementarlo, descartarlo con justificación o solo documentarlo — igual
  que las rondas DRY anteriores. Sin tocar código hasta que confirme etapas.»
- Los subagentes de exploración (`gentle-ai-explore` y el fallback
  `jd-judge-b`) fallaron con `429 code 1308: Usage limit reached for 5 hour`.
  El usuario autorizó exploración inline extendida (opción 1 de ask_user_choice).
- Resultado: Bloque A (A1–A14, implementar), Bloque B (B1–B8, documentar o
  decidir) y Bloque C (C1–C3, descartar con justificación).

## 2. Bloque A — implementado en 4 slices

Feature doc: `odd/tasks/design-block-a.md` (specs, tasks con hashes, log).
Tests nuevos: `tests/test_design_block_a.py` (24 casos; RED observado por
slice antes de cada fix). Suite completa: **639 baseline → 663 passed**.

| Slice | Commit | Hallazgos |
| --- | --- | --- |
| 1 | `8cb4165` | A1 db_path desde `Config` (`pipeline_core.db_path` property; crea dir padre), A12 versión única (`version_texto()` en log de inicio y metadatos Excel), A3 `ExportError` único (la de `exceptions.py`, `raise ... from e`) |
| 2 | `d7bb993` | A2 `fetch_postulantes(designado=...)` combina `idoferta:… AND designado:…`, A8 `embudo.evaluar` no muta la fila (copia marcada en `cand`) y soporta `sqlite3.Row` (`publicada_12hs` usa lector `dict|Row`), A9 rama muerta del timeout multi-docente eliminada (contrato 1) |
| 3 | `2b6adcb` | A4 lecturas críticas levantan `DatabaseError` (`estados_vigentes`, `get_all_*_paginated`, `get_count`); conveniencia conserva best-effort documentado; A11 retry valida `max_retries>=1` y `backoff_factor>0`; A13 `validador` tolera estado desconocido, filtra por distrito en SQL y cierra la conexión en `main()` |
| 4 | `5e0c431` | A6 `autorizadas_para(...)` pura en `embudo.py`, A7 `slug_docente`/`ruta_oblea_docente` únicos en `docentes.py` (listener re-exporta), A10 `notificador_factory` inyectable + `Notificador.enviar_texto` público, A14 listener envía vía `utils.telegram.send_mensaje` |
| docs | `4836043` | cierre y log de `odd/tasks/design-block-a.md` |

Detalles útiles:
- **A5 descartado por falso positivo**: `Config.__init__` ya llama
  `_expose_attributes()` después de `_load_config()` (`config.py:112`); el
  test de paridad atributo/`get` quedó como regresión.
- **A3** se adelantó al slice 1 porque `excel_exporter.py` se tocó para A12
  y pi-lens exigió `raise ... from e`.
- **A8**: `embudo` marcaba `_horario_ilegible` mutando el dict de entrada y
  `publicada_12hs` hacía `row.get(...)` (rompía con `sqlite3.Row`). Ahora
  `cand` contiene una copia del dict marcada; los tests existentes
  `test_embudo.py` / `test_embudo_v2.py` se actualizaron al nuevo contrato.
- **A9**: al timeout multi-docente se le quitó la rama muerta (`if not ok`)
  y el contrato queda siempre `1` (consistente con `run_lectura`).
- **A10**: la fábrica por defecto resuelve `apd_scrap.notificador.Notificador`
  en runtime; los tests que parcheaban `apd_scrap.pipeline.Notificador` se
  migraron a `apd_scrap.notificador.Notificador`. `enviar_texto` público
  delega en `_enviar_texto` para no romper parches existentes.
- **A11**: delay negativo sigue permitido porque
  `tests/test_retry.py::test_retry_with_negative_initial_delay` fija ese
  contrato previo.
- **A4**: cambia el contrato de error de lecturas críticas de repositorio y
  `DatabaseConnection.get_count` (ahora `DatabaseError`); actualizado
  `tests/test_database.py::test_get_count_con_error`.
- **A14**: `send_mensaje` usa `data=`; los fakes `fake_post` de
  `tests/test_listener.py` aceptan `data` y `json`.
- `Risk: item 3` (cambio de contrato en lecturas críticas) cubierto por
  tests nuevos y suite completa.

## 3. Bloque B — documentado (sin cambios de código)

- `docs/DISENO_BLOQUE_B.md` (commit `5bc35ac`) documenta B2–B8 con evidencia
  `path:línea` actual y acción recomendada:
  - B2 `horarios_ocupados` interpretado en 3 módulos.
  - B3 `embudo` importa `schema`; `traslados` con `_DATOS_CACHE` y ruta
    relativa al cwd; normalización de escuela duplicada.
  - B4 reintentos duplicados (`pipeline_lectura`/`pipeline_docentes`), PDF de
    `--lectura` en cwd vs `OUTPUT_DIR`, `--enviar` sin validar flags.
  - B5 suite sin `tests/conftest.py`, fixtures `autouse` duplicadas.
  - B6 claves fuera de `Config.DEFAULT_CONFIG` (`oblea_anio`,
    `traslados_activos`, `max_duracion_corrida_min`,
    `persistencia_distritos`) y `ConfigError` fuera de `exceptions.py`.
  - B7 restos en repositorios/exportador (whitelist muerta, `iges = iges`,
    fallback `"no such table"`, disco del directorio equivocado, `except:`
    desnudos).
  - B8 `fetch_postulantes` fallo-suave (`None`) y `_check_offer_session` sin
    cerrar en `close()`.
- `odd/tasks/design-block-b.md` (commits `5bc35ac`).
- **B1 sigue pendiente de decisión del usuario**: `ingesta.py`/`stateful.py`
  no están cableados al pipeline; decidir cablear o retirar.
- Bloque C (descartados): cuerpos de Protocol sin `...`/`NotImplementedError`
  (regla ast-grep), migrar `Validators` legacy (solo se usa `mask_cuil`),
  reemplazar códigos `int` 0/1 del pipeline por excepciones hacia `main.py`.

## 4. Revisiones nativas RDD — bloqueadas por cuota

Con RDD activo se hicieron los dos ciclos de revisión (antes y después de
B2–B8). En ambos, el `review.start` creó lineage y el primer `model_run` del
relay falló por cuota del proveedor revisor:

- `review-58c2f8741f719dec` — target `sha256:94d8fb68…3422c` (Bloques A),
  tier medium, 24 archivos / 1017 líneas, presupuesto 200.
- `review-250b1c754c1ffd92` — target `sha256:0c84fd5f…20982` (A + docs B),
  tier medium, 26 archivos / 1145 líneas, presupuesto 200.

Error en ambos: `429 code 1308: Usage limit reached for 5 hour` sobre
`zai/glm-5.3-flash` (proveedor `zai`); `prepared_reviewers: 0`,
`submitted_reviewers: 0`, sin mutación. Lentes: `review-risk`,
`review-resilience`, `review-readability`, `review-reliability`; transporte
`pi_host_relay`, `model_runs: 4`.

Ambos lineages quedan en estado `reviewing` y los STATUS reofrecen los
bindings `collect`. **No reintentar a ciegas** (`automatic_retry: false`,
`provider-unavailable`): cuando se libere la cuota o el usuario cambie el
perfil de revisores (`/gentle:profiles` → *Use in this session*), retomar con
`gentle_review` STATUS fresco sobre el `lineageId` y reenviar el
`collectBinding` reofrecido; no hace falta nuevo START ni re-armar bindings
desde el transcript. No hay consentimiento de revisión pendiente.

## 5. Hallazgos técnicos y utilidades de la sesión

- **Runner correcto**: `venv/Scripts/python.exe -m pytest` (el `python` del
  sistema/pi-lens no tiene pytest).
- **pytest-cov y `.coverage`**: correr dos pytest en paralelo falla con
  `PermissionError` sobre `.coverage`; usar `--no-cov` para corridas
  puntuales mientras hay una suite en background.
- **pi-lens con caché vieja**: durante la sesión siguió reportando como
  blockers errores ya corregidos en `listener.py` (`slug_docente`/`Path`/
  `re`/`unicodedata` redefinidos) y `pipeline_core.py:90` (`cast` sin
  comillas). El código actual está corregido (`listener.py` importa y
  re-exporta desde `docentes.py`; `pipeline_core.py` usa
  `cast("Notificador", ...)`) y la suite pasa. Confirmar con
  `lens_diagnostics source=lsp mode=full` antes de "arreglar" de nuevo.
- **Cuota de subagentes**: `gentle-ai-explore`, `jd-judge-b` y los
  revisores nativos comparten límite del proveedor (429 code 1308); el
  revisor nativo está fijado por binding de sesión a `zai/glm-5.3-flash`
  (no editar JSONL para cambiarlo; se rompe la autoridad).
- **Edición de tests masiva**: para reemplazar 10 bloques idénticos en
  `tests/test_listener.py` se usó un script Python puntual (los `edit`
  requieren texto único).
- **Regla ast-grep del repo**: `typing.cast` prefiere tipo entre comillas
  (`cast("Notificador", ...)`) y los Protocol no admiten `...`.

## 6. Estado al cierre

- Rama `feat/siguientes-caracteristicas`, commits `8cb4165`, `d7bb993`,
  `2b6adcb`, `5e0c431`, `4836043`, `5bc35ac` (+ commit de este doc).
- Suite completa: **663 passed** (última corrida con código; `5bc35ac` y este
  doc son solo documentación). Árbol limpio.
- Push a `origin/feat/siguientes-caracteristicas`.
- Pendientes: (1) B1 — decisión cablear vs retirar `ingesta.py`/`stateful.py`;
  (2) retomar revisiones nativas `review-58c2f8741f719dec` y
  `review-250b1c754c1ffd92` cuando se libere la cuota del revisor;
  (3) B2–B8 son documentación/limpieza oportunista, sin acción inmediata.
