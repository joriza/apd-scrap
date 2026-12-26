# Revisión nativa RDD por slices — rama `feat/siguientes-caracteristicas`

Cierre de la revisión nativa (gentle-ai review, contrato `gentle-ai.review-integration/v2`)
de la rama `feat/siguientes-caracteristicas` (base `04774d8`, `main`). Los cuatro slices
quedaron **APPROVED** con acuse quemado (`acknowledge-approved`); las correcciones del
slice 3 se integraron por cherry-pick a la rama.

## Estado final

- Rama: `feat/siguientes-caracteristicas`, HEAD `5edecd9` al cerrar la revisión.
- Slices 1 y 2: APPROVED + acuse (`review-3fd07229468e6102`, `review-7aa4068ce537d8b3`).
- Slice 3 (rango `536ecb1..5e0c431`): APPROVED + acuse en el lineage sucesor
  `review-ead2214c1fe1cb1f` (`consumed_revision`
  `sha256:299ea194c157ca43a504678fff80ed7c74674ef22f13b7bb099d317049e8633d`).
- Slice 4 (rango `5e0c431..48559ce`, 7 archivos, 550 líneas, solo docs + `config.yaml`):
  APPROVED + acuse en `review-835ec19e1010becc` (`consumed_revision`
  `sha256:4813a823804014dc95e48d1e2942eb425ed0a3b332f1a974314d3409436045f5`).
- Los worktrees temporales de revisión viven en `.review-wt/slice1..4` (untracked).

## Slice 3: correcciones aplicadas

Lineage original `review-5d5bd166ac5ee1f5` → `correction_required` (R3-001, R4-001):

1. Commit `95cd54e` (después cherry-pick `e06933c`):
   - `apd_scrap/config.py`: `_load_config` termina con `_expose_attributes()`.
   - `main.py`: backup por `config.get("database.path", "apd.db")`.
   - `apd_scrap/validador.py`: `auditar_filtrado` sin `ok_iges`.

Tras `recover`, el lineage sucesor `review-ead2214c1fe1cb1f` volvió a pedir corrección
(R2-001, R3-001, budget 200, plan capturado con `correction_lines=35`):

2. Commit `99e9b5b` (después cherry-pick `5edecd9`):
   - **R2-001** (`apd_scrap/embudo.py`): `autorizadas_para` acepta `docente: Optional[str]`
     y el warning sin oblea/whitelist vuelve a incluir el nombre
     (`Docente %s sin oblea cargada y sin whitelist manual: sin incumbencias definidas`).
     `apd_scrap/pipeline_docentes.py` pasa `docente=docente.nombre`.
   - **R3-001** (`apd_scrap/pipeline.py`): se restaura el re-export público `Notificador`
     (import + `__all__`), manteniendo la fábrica inyectable del notificador.
   - `tests/test_design_block_a.py`: asserts de regresión (nombre del docente en el
     warning y `apd_scrap.pipeline.Notificador is apd_scrap.notificador.Notificador`).

El validador dirigido aprobó el fix (`model_runs: 1`, `roles: ["review-validator"]`,
modelo `openrouter/deepseek/deepseek-v4.1-flash-1214`) y se quemó el acuse.

## Slice 4: revisión y aprendizaje operativo

- Lentes: `review-readability` + `review-reliability` (riesgo `configuration_change` en
  `config.yaml`: `oblea_anio` 2026 → 2027 y plegado de líneas de URL/ciphers).
- **Aprendizaje**: en `gentle_review {operation: start}` hay que pasar `baseRef` (SHA
  completo de 40 caracteres) y `committedOnly: true` dentro de `input`. Si se omiten,
  el START toma la base de la rama (`04774d8`) con todo el diff acumulado y falla con
  `lens_context_budget_exceeded` sin crear autoridad (`mutation_outcome: none`,
  `retry_safe: true`); reintentar con el `input` correcto funciona.
- Los worktrees de revisión se movieron con `git -C .review-wt/slice4 checkout --detach
  <commit>` para que el rango `committedOnly` evaluara el slice exacto.

## Perfil de revisores (extensión local)

`C:\Users\USER\.pi\agent\extensions\model-router.ts` mapea `router/pago` y `router/plan`
al perfil `gentle-pi.session-profile/v1` (roles lentes + `review-refuter` +
`review-validator`). En `router/pago` el físico es
`openrouter/deepseek/deepseek-v4.1-flash-1214`. Tras editar la extensión requiere
`/reload` y reseleccionar `/model router/plan` y `/model router/pago`; si los revisores
vuelven a salir con `zai/glm-5.3-flash`, faltó el reload/reselección. Costos aproximados
de esta sesión: grupo de 4 lentes ≈ USD 0.030; refuter ≈ USD 0.0016; validador
`0.00059`; grupo de 2 lentes del slice 4 `0.0208`.

## Verificación

- `./venv/Scripts/python.exe -m pytest -q --no-cov` en la rama:
  **662 passed, 1 failed**.
- El único fallo es `tests/test_modular.py::test_scraper`, que consulta la API real
  (`get_total_records("merlo")`) y falló por respuesta no-JSON del entorno; no está
  relacionado con los cambios (en la línea base ese test pasa cuando la API responde).
- `python -m pytest tests/test_design_block_a.py -q --no-cov`: 24 passed.

## Hallazgos advisory (no bloqueantes, trabajo posterior)

Ninguno reabre la revisión ni requiere re-correrla sobre estos candidatos.

Slice 3:

- `apd_scrap/listener.py:123` — el transporte común de Telegram reemplazó el log con
  detalle de la excepción por un mensaje genérico; dificulta diagnosticar fallos.
- `apd_scrap/pipeline_core.py:72-86` — `db_path` crea el directorio padre en un getter
  con efectos laterales; convendría prepararlo al abrir la base.
- `odd/tasks/design-block-a.md:18` — S12 declara validación de delays no negativos en
  retry que la implementación no hace (solo `max_retries` y `backoff_factor`).
- `apd_scrap/embudo.py:235-237` y `:235-238` (R3-002/R4-001) — warning genérico sin
  nombre del docente (quedó cubierto por la corrección R2-001 en el slice 3).
- `apd_scrap/utils/retry.py:81-84` — validación de `initial_delay`/`max_delay` negativos
  ausente en constructores.
- `apd_scrap/exporters/excel_exporter.py:142-143` — el `except ExportError: raise`
  temprano saltea el log del exportador.

Slice 4 (documentación):

- `docs/SESION_2026-12-26_ingestas_oblea.md:88` — la fila Total no coincide con la suma
  de las filas por distrito en varias columnas.
- `docs/IMPLEMENTACION_OBLEA.md:60-61` — contradicción sobre si el servidor estaba
  caído o restablecido al cierre.
- `odd/tasks/design-block-a.md:32` — contradicción "Sin push (decisión del usuario)" vs
  documento de sesión que registra un push.
- `odd/tasks/design-block-b.md:12` — T1 figura con "commit pendiente" pese a que L3
  registra el commit `5bc35ac`.

## Limpieza de worktrees de revisión

Los worktrees `.review-wt/slice1..4` son temporales y no están trackeados. Cuando ya no
hagan falta:

```bash
git worktree remove --force .review-wt/slice1
git worktree remove --force .review-wt/slice2
git worktree remove --force .review-wt/slice3
git worktree remove --force .review-wt/slice4
git worktree prune
```
