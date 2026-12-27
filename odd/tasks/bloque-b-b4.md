# bloque-b-b4 — B4: duplicación de flujos del pipeline y salida inconsistente

Cierre del hallazgo B4 de `docs/DISENO_BLOQUE_B.md`: bucle de reintentos
duplicado entre lectura y docentes, PDF de lectura fuera de `output.directory`
y flag `--enviar` ignorado en silencio fuera de `--lectura`/`--docentes`.

## Specs

- S1: En `apd_scrap/pipeline_core.py` (`CoreMixin`), extraer un helper `_correr_con_reintentos(self, correr, avisar_api_caida)` con el comportamiento actual de `run_lectura`/`run_lectura_docentes`: lee `_esperas_corrida()`, reintenta ante `requests.exceptions.RequestException`, `RetryError` y `FetchError`, loguea WARNING `API caída (corrida X/Y): ... Reintentando en N min...`, duerme la espera, y al agotar intentos loguea CRITICAL `La API no respondió tras N corrida(s): ...` y llama a `avisar_api_caida()`.
- S2: `LecturaMixin.run_lectura` y `DocentesMixin.run_lectura_docentes` delegan en el helper sin cambiar su comportamiento observable (mismos intentos, avisos y retornos). No duplicar el bucle.
- S3: En `CoreMixin`, agregar `_ruta_pdf_salida(self, nombre_archivo) -> str` que cree `Path(self.config.OUTPUT_DIR)` con `mkdir(parents=True, exist_ok=True)` y devuelva `str(out_dir / nombre_archivo)`. Usarlo tanto en `pipeline_lectura` (PDF de lectura) como en `pipeline_docentes` (PDF por docente), de modo que con `output.directory="."` el string resultante siga siendo el nombre relativo (sin prefijo `./`) y con un subdirectorio el PDF se escriba ahí.
- S4: En `apd_scrap/cli/commands.py` (`parse_args`), validar que `--enviar` solo se acepte con `--lectura` o `--docentes`; en caso contrario llamar `parser.error("--enviar requiere --lectura o --docentes")`. Mantener válidos `--lectura --enviar` y `--docentes --enviar`.
- S5: Tests: `tests/test_cli.py` con los 3 casos de `--enviar`; en `tests/test_lectura.py` un test de PDF bajo `output.directory` en subdirectorio temporal y no en cwd; los tests existentes de reintentos de lectura/docentes y de PDF en default siguen verdes. Suite completa sin test de red en verde y ruff/mypy limpios en lo tocado.

## Tasks

- T1 [S1] Helper `_correr_con_reintentos` en `pipeline_core.py` → commit 309646b
- T2 [S2] Delegar `run_lectura` y `run_lectura_docentes` en el helper → commit 309646b
- T3 [S3] Helper `_ruta_pdf_salida` y uso en lectura/docentes → commit 309646b
- T4 [S4] Validación de `--enviar` en `parse_args` → commit 309646b
- T5 [S5] Tests y suite → commit 309646b

## Log

- L1 (usuario, verbatim): «ya está completa la etapa 1? continúe en una nueva rama la siguente etapa»
- L2: Exploración de B4 con evidencia: bucles duplicados en `pipeline_lectura.py:118-136` y `pipeline_docentes.py:39-58`; PDF de lectura relativo en `pipeline_lectura.py:194` vs `pipeline_docentes.py:224-232`; `--enviar` muerto en `main.py:214-219`. Cambio de comportamiento intencional: `--enviar` con otros modos ahora falla con exit 2.
- L3: Implementado por worker y verificado en parent: S1-S5 cubiertos; focused 45 passed, suite completa (sin test de red) 713 passed; ruff/mypy limpios. Commit `309646b`.
