# bloque-b-b2 — B2: interpretación única de horarios_ocupados

Cierre del hallazgo B2 de `docs/DISENO_BLOQUE_B.md`: el formato de
`horarios_ocupados` se interpreta en varios módulos con divergencias
(se pierde el formato dict legacy con lista de rangos, p. ej.
`{"lunes": ["08:00-12:00"]}`).

## Specs

- S1: Nuevo módulo `apd_scrap/horarios.py` con una función pública de normalización de `horarios_ocupados` que centralice días, minutos (`HH:MM`) y franjas. Debe cubrir todos los formatos hoy aceptados por `apd_scrap/pipeline_docentes.py::_ocupacion_docente` y `apd_scrap/config_informe.py::_horarios_ocupados_texto` (bloques lista con `dia`/`horario`, dict v2, dict legacy con string de rango, tuplas) y además dict legacy con lista de rangos por día (`{"lunes": ["08:00-12:00", ...]}`).
- S2: `_ocupacion_docente` en `apd_scrap/pipeline_docentes.py` pasa a ser un adaptador sobre `horarios.py`, conservando la firma y el resultado esperado por el embudo (lista de `(escuela, {dia: [(ini_min, fin_min)]})`). Se elimina la lógica duplicada `_minutos_hhmm`/`dias_cod` de ese módulo.
- S3: `_horarios_ocupados_texto` en `apd_scrap/config_informe.py` consume la misma normalización y conserva el texto de configuración actual (materia/escuela/día/rango). Ante el formato legacy lista-de-rangos ahora muestra el horario en vez de omitirlo.
- S4: Tests: nueva matriz en `tests/test_horarios.py` para todos los formatos, incluido `{"lunes": ["08:00-12:00"]}`, y tests de regresión en `tests/test_ocupacion_previa.py`, `tests/test_config_informe.py` y `tests/test_docentes_v2.py` (o los que correspondan) que comprueben que los formatos existentes siguen igual y el caso legacy lista-de-rangos se conserva end-to-end. Suite completa sin test de red en verde y `ruff`/`mypy` limpios en lo tocado.

## Tasks

- T1 [S1] Módulo `apd_scrap/horarios.py` con normalización única → commit fac9153
- T2 [S2] Rewire `pipeline_docentes._ocupacion_docente` y eliminar helpers duplicados → commit fac9153
- T3 [S3] Rewire `config_informe._horarios_ocupados_texto` → commit fac9153
- T4 [S4] Tests de formatos, regresión y suite → commit fac9153

## Log

- L1 (usuario, verbatim): «ya está completa la etapa 1? continúe en una nueva rama la siguente etapa»
- L2: Exploración de `docs/DISENO_BLOQUE_B.md` B2 con evidencia: `_ocupacion_docente` (`apd_scrap/pipeline_docentes.py:79-162`) y `_horarios_ocupados_texto` (`apd_scrap/config_informe.py:19-63`) duplican dispatch; `{"lunes": ["08:00-12:00"]}` es aceptado por el loader (`apd_scrap/docentes.py:107-117`) y hoy se descarta en silencio en ambos consumidores. `embudo.py` no cambia.
- L3: Implementado por worker y verificado en parent: S1-S4 cubiertos; focused 62 passed, suite completa (sin test de red) 708 passed; ruff/mypy limpios. Commit `fac9153`.
