# ci-pr — CI con tests en cada PR (Etapa 3, ítem 9)

CI de pruebas obligatorias para pull requests y pushes a `main`, sin corridas
programadas nuevas (decisión 2026-12-27: el scheduler sigue en el homeserver
con timers systemd).

## Specs

- S1: Nuevo workflow `.github/workflows/ci.yml` que se dispara en
  `pull_request` (opened, synchronize, reopened) y en `push` a `main`, más
  `workflow_dispatch`. Debe usar `concurrency` por ref con
  `cancel-in-progress: true`, `runs-on: ubuntu-latest` y `timeout-minutes`
  acotado (≤ 20). No agrega `schedule` (eso queda en
  `.github/workflows/reporte-diario.yml`).
- S2: El job instala `requirements.txt` y `requirements-prod.txt`, instala la
  fuente DejaVu (`fonts-dejavu-core`, necesaria para los PDF con acentos) y
  ejecuta la suite completa sin test de red:
  `pytest --deselect tests/test_modular.py::test_scraper`.
  No ejecuta `ruff`/`mypy` (tienen hallazgos preexistentes que no son objeto de
  este ítem) y no publica artefactos.
- S3: Nunca expone secretos: el workflow no referencia `TELEGRAM_*` ni tokens.
- S4: Nuevo `tests/test_ci_workflow.py` que parsee
  `.github/workflows/ci.yml` con PyYAML y verifique: triggers (`pull_request`,
  `push` a `main`, `workflow_dispatch`, sin `schedule`), `concurrency` con
  `cancel-in-progress: true`, `ubuntu-latest`, `timeout-minutes` ≤ 20,
  Python 3.11, instalación de ambos `requirements*.txt` y `fonts-dejavu-core`,
  comando `pytest --deselect tests/test_modular.py::test_scraper`, ausencia de
  referencias a secrets/tokens, y que `tests/test_modular.py` contiene el test
  `test_scraper` existente (el deselect apunta a un test real).
- S5: Documentación: marcar el ítem 9 como hecho en `docs/PLAN_ETAPAS.md` y
  `docs/PLAN_UNIFICADO.md` (con el nombre del workflow y el comando de tests) y
  registrar evidencia/commit en el Log de este documento. Suite completa sin
  test de red y `ruff`/`mypy` limpios en lo tocado.
- S6 (corrección post-verificador, 2026-12-27): `TestMainEscuchar.test_escuchar_arranca_listener`
  (`tests/test_config_informe_cli.py`) deja de depender del `.env` local: fija
  un `TELEGRAM_BOT_TOKEN` de prueba y stubs de `Config`/entorno como el test
  vecino `test_escuchar_sin_token_es_error`, de modo que la suite completa
  `pytest --deselect tests/test_modular.py::test_scraper` pasa en un checkout
  limpio sin `.env` (entorno de CI).
- S7 (corrección post-verificador, 2026-12-27): test de regresión durable en
  `tests/test_ci_workflow.py` que ejecuta `test_escuchar_arranca_listener` en un
  subproceso con `cwd` temporal (sin `.env`) y `TELEGRAM_BOT_TOKEN` ausente del
  entorno, con el repo en `PYTHONPATH`, y exige exit 0. Debe fallar (RED) antes
  de S6 y pasar después.

## Tasks

- T1 [S1, S2, S3] Crear `.github/workflows/ci.yml`
- T2 [S4] Crear `tests/test_ci_workflow.py`
- T3 [S5] Actualizar docs del plan y Log
- T4 [S6] Aislar `test_escuchar_arranca_listener` del `.env`/entorno local
- T5 [S7] Test de regresión en subproceso limpio en `tests/test_ci_workflow.py`

## Superficies de edición previstas

- `.github/workflows/ci.yml` (nuevo)
- `tests/test_ci_workflow.py` (nuevo)
- `tests/test_config_informe_cli.py` (aislamiento de `test_escuchar_arranca_listener`)
- `docs/PLAN_ETAPAS.md`, `docs/PLAN_UNIFICADO.md`
- `odd/tasks/ci-pr.md` (este documento; evidencia en Log)

## Criterio de aceptación

- S1-S5 cubiertos con tests; suite completa sin test de red en verde;
  workflow válido como YAML parseable; sin secretos ni `schedule`.

## Log

- L1 (usuario, 2026-12-27): «continue. Pause luego de algunos items. todo lo que puede en sub agentes para preservar contexto actual. recuerde generar ramas para que le revisión RDD sea razonable y no muy extensa».
- L2 (plan): `docs/PLAN_ETAPAS.md` — al reanudar la Etapa 3, implementar únicamente el ítem 9 (CI con tests en cada PR); ítems 7 y 10 ya decididos.
- L3 (verificador, 2026-12-27): S2/S5 no cumplidas en entorno CI limpio: `test_escuchar_arranca_listener` falla sin `.env` (`TELEGRAM_BOT_TOKEN` ausente, exit 1). Bloqueante para CI en verde. Se agregan S6/S7/T4-T5 en nueva unidad de trabajo.
- L3 (implementación, 2026-12-27): T1-T3 implementados en rama `ci/automatizacion` (sin commitear todavía): `.github/workflows/ci.yml` (S1-S3), `tests/test_ci_workflow.py` con 8 tests (S4), y actualización de `docs/PLAN_ETAPAS.md` y `docs/PLAN_UNIFICADO.md` (S5).
- L4 (evidencia, 2026-12-27): `tests/test_ci_workflow.py` → 8 passed; suite completa sin test de red (`pytest --deselect tests/test_modular.py::test_scraper`) → 756 passed, 1 deselected; `ruff check tests/test_ci_workflow.py` → All checks passed; `mypy tests/test_ci_workflow.py` → Success: no issues found in 1 source file (solo aviso preexistente de `python_version = 3.9` en pyproject).
- L5 (implementación, 2026-12-27): T4/T5 implementados (S6/S7) en `tests/test_config_informe_cli.py` y `tests/test_ci_workflow.py`. RED: test de regresión S7 falla en subproceso limpio con exit 1 (`TELEGRAM_BOT_TOKEN ausente`). GREEN: `test_escuchar_arranca_listener` y test de regresión → 2 passed; suite completa sin test de red → 757 passed, 1 deselected; `ruff check tests/test_ci_workflow.py tests/test_config_informe_cli.py` → All checks passed; `mypy` ambos archivos → Success: no issues found in 2 source files (solo aviso preexistente de `python_version = 3.9`).
