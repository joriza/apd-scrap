# rangos-fecha — Rangos de fecha por docente (Etapa 4, ítem 11)

Ventanas de vigencia configurables por docente en `docentes/*.yaml`, basadas en
`docs/BACKLOG_RANGOS_FECHA_DOCENTES.md`.

## Decisiones del usuario (2026-12-27)

- Fecha de comparación: **fecha de inicio de la oferta** (no la toma de posesión).
- Límites: **ambos extremos inclusive** (`desde` y `hasta` incluidos).
- El campo es opcional; ausente o vacío = comportamiento actual (todo el año).

## Specs

- S1: El loader v2 de docentes (`apd_scrap/docentes.py`) acepta un campo opcional
  `rangos` (lista) con elementos `{modo: incluir|excluir, desde, hasta}`.
  Formatos de fecha: `YYYY-MM-DD` (aplica solo a ese ciclo) y `MM-DD`
  (recurrente, todos los años). Un rango con `desde > hasta` (comparando sin
  año / mismo formato) envuelve el fin de año (ej. `12-16`→`02-09`) y es
  válido. Se rechazan con error de validación: modo desconocido, fecha con
  formato inválido o inexistente, campos faltantes, tipo incorrecto de `rangos`.
- S2: Semántica de vigencia para una fecha dada, con ambas fechas inclusive:
  si hay al menos un `incluir`, la ventana activa es la unión de esos rangos;
  si no hay `incluir`, la base es todo el año. Los `excluir` restan de la
  ventana; en solape gana `excluir`. Si la unión queda vacía, el docente está
  fuera de vigencia. Sin `rangos` o lista vacía = siempre vigente.
- S3: El filtro de vigencia se aplica por docente en el embudo/informe
  multi-docente (donde hoy se aplican materias/escuelas del perfil): una oferta
  cuya fecha de inicio esté fuera de vigencia para ese docente se trata como no
  elegible para ese docente (ni elegible ni caída normal; se excluye de sus
  informes y del escalafón de ese docente). La fecha de inicio es el campo de
  inicio de la oferta que ya usan los datos del embudo; documentar el campo
  elegido en el doc del backlog.
- S4: `--informar-config` (o el informe de configuración equivalente) muestra
  la vigencia del docente e indica cuando está fuera de ventana, para soporte.
- S5: Tests nuevos que cubran: envolvente fin de año, rango con año, rango sin
  año, combinación incluir+excluir (precedencia excluir), ausencia del campo
  (regresión: todo el año), límites inclusive en `desde` y `hasta`, validaciones
  del loader y filtro en embudo/informe por docente. Suite completa sin test de
  red en verde y `ruff`/`mypy` limpios en lo tocado.
- S6: Documentar el campo y su semántica en
  `docs/BACKLOG_RANGOS_FECHA_DOCENTES.md` y registrar estado/evidencia en el Log
  de este documento.

## Tasks

- T1 [S1, S2] Parseo/validación de `rangos` y cálculo de vigencia en `apd_scrap/docentes.py`
- T2 [S3] Aplicar el filtro de vigencia por docente en embudo/informe y escalafón
- T3 [S4] Mostrar vigencia en el informe de configuración
- T4 [S5] Tests de vigencia, loader y filtro
- T5 [S6] Actualizar docs del backlog y Log

## Superficies de edición previstas

- `apd_scrap/docentes.py`
- `apd_scrap/embudo.py`
- `apd_scrap/pipeline_docentes.py`
- `apd_scrap/pipeline_lectura.py`
- `apd_scrap/reporte.py`
- `apd_scrap/config_informe.py`
- `tests/**`
- `docs/BACKLOG_RANGOS_FECHA_DOCENTES.md`
- `odd/tasks/rangos-fecha.md` (este documento; evidencia en Log)

## Log

- L1 (usuario, 2026-12-27): pedido original de rangos con inclusión/exclusión y recurrencia sin año (`docs/BACKLOG_RANGOS_FECHA_DOCENTES.md`).
- L2 (usuario, 2026-12-27): fecha de comparación = fecha de inicio de la oferta; ambos extremos inclusive.
- L3 (implementación, 2026-12-27): S1-S6 implementadas en la rama `feat/rangos-fecha`.
  Campo de fecha elegido: `iniciooferta` (inicio de la oferta, ya usado por el
  embudo en `publicada_12hs`); `tomaposesion` no aplica. Ambos extremos
  inclusive; ausencia/lista vacía = todo el año; fuera de vigencia se excluye
  del cand del docente (ni elegible ni caída normal; fuera de informe y
  escalafón); `iniciooferta` ausente/ilegible = fail-open.
  Evidencia: RED `tests/test_rangos_fecha.py` falló en colección con
  `ImportError: cannot import name 'vigente_en'` antes de implementar; GREEN
  focused 24 passed (`tests/test_rangos_fecha.py`); suite completa
  `venv/Scripts/python.exe -m pytest --deselect tests/test_modular.py::test_scraper -q -p no:cacheprovider`
  = 789 passed, 1 deselected; `ruff check` y `mypy` sobre
  `apd_scrap/docentes.py`, `apd_scrap/embudo.py`, `apd_scrap/pipeline_docentes.py`,
  `apd_scrap/config_informe.py` y `tests/test_rangos_fecha.py`: limpios.
