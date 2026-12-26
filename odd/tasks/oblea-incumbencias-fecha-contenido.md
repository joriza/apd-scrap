# Oblea define incumbencias + fecha de contenido en el informe

## Specs

- S1: "Si no tiene materias excluidas, solo debe incluir las materias de la oblea." (2026-12-27, verbatim)
- S2: "Una correccion en el pdf, la fecha en el reporte, debe ser la fecha a la cual pertenece el contendio del reporte, en este caso es una fecha del pasado, si fuera ejecucion real, la fecha del contenido y la fecha de emision del reporte son las mismas." (verbatim)
- S3: "Lo mismo para la fecha informada en el copete." (verbatim)

## Tasks

- T1 [S1] `materias_de_oblea(filas)` en `escalafon.py`: códigos `cargoarea` del artefacto.
- T2 [S1] `_correr_docentes`: piso de materias del docente = oblea si existe; sin oblea, solo whitelist explícita (modo incluir) usa el piso global; "todo incluido" sin oblea → sin incumbencias (informe sin materias + warning).
- T3 [S2,S3] `_correr_docentes`: `fecha_label` = fecha máxima de `timestamp` de las ofertas del snapshot (formato YYYY-MM-DD); sin timestamp válido → fecha de emisión (comportamiento actual). Copete y PDF usan la misma variable — un solo punto.
- T4 [S1,S2,S3] Suite completa en verde + re-simulación para Patricia y Yanina.

## Log

- L1 (2026-12-27): pedido tras el simulado: LT1 apareció entre elegibles de Patricia sin tener incumbencia; causa: modo excluir vacío = todo el piso global. Regla nueva S1. Corrección de fecha S2/S3 observada en PDFs simulados (fecha de emisión 26/12 sobre contenido del 30/10).
- L2 (2026-12-27) aclaración del usuario: "para id 3 y 4 toma solo materias de la oblea, porque no tienen carga manual y no tiene exclusiones" — la regla de oblea aplica a docentes sin whitelist manual ni exclusiones; docentes con whitelist manual (1 y 2) conservan su configuración actual.
- L3 (2026-12-27) reafirmación del usuario: "el techo de materias elegibles es lo que indica la oblea si no hay otra indicación".
- L4 (2026-12-27) T1–T3 implementadas, evidencia commit:
  - `escalafon.materias_de_oblea(filas)` → códigos `cargoarea` de la oblea.
  - `_correr_docentes`: piso = oblea si existe; incluir sin whitelist = piso completo (retrocompatibilidad, tests existentes en verde); excluir sin lista sin oblea = sin incumbencias + warning (S1).
  - `fecha_label` = fecha máxima de `timestamp` de las ofertas del snapshot; sin timestamp válido → fecha de emisión (S2/S3). Un solo punto: PDF y copete usan la misma variable.
  - Hallazgo durante RED: `SIC` NO está en el piso global `ASIGNATURAS_AUTORIZADAS` (código exclusivo del flujo Merlo).
- L5 (2026-12-27) aclaración definitiva del usuario: "la frase 'todo incluido' me refiero a todas las materias indicadas en la oblea, eso es el techo de códigos de materia. Si necesitara ajustar eso, son casos puntuales que le voy a indicar explícitamente" — la oblea es EL techo; los YAML de 3 y 4 quedan con modo excluir vacío (sin exclusiones) y el artefacto de oblea gobierna; ajustes futuros solo por indicación explícita.
- T4: suite completa 605 passed (6 tests nuevos en `test_lectura_docentes_oblea_fecha.py`); ruff y LSP limpios. Re-simulación pendiente de cargar obleas de ids 3 y 4: sin oblea, ahora reciben aviso "sin ofertas de sus materias" (comportamiento correcto según S1).
- L6 (2026-12-27, pedido explícito del usuario): "Agregar a los docentes id 3 y 4 como materias autorizadas, aquellas materias que se han postulado." + aclaración posterior: "No veo esos datos cargados en el archivo yaml de esos docentes". Implementado: YAMLs de 3 y 4 con `materias_modo: incluir` + materias POSTULADAS de BD `postulantes` (Patricia 19, Yanina 8), sincronizadas con los artefactos provisionales `docentes/obleas/*-2026.json` (postuladas reemplazan a "solo ganadas"). Commit `ba102ab`.
- L7 (2026-12-27): "envie a telegram reporte de una fecha pasada, para verificar los datos de los reportes, utilice una fecha del pasado como si fuera actual, elija una fecha que tenga varias materias elegibles" + "guarde el script para simular fecha pasada, suelo usarlo para simular datos para comprobar modificaciones en el proyecto". Implementado `scripts/simular_fecha_pasada.py` (replay por fecha; `FakeScraperFecha`, default todos los activos, `--docente`, `--no-enviar`, `--db`) + `tests/test_simular_fecha_pasada.py`. Fecha 2026-04-16: Patricia 9 elegibles / 18 caídas, Yanina 7 / 25; enviados a Telegram 942975546; PDFs fechados 2026-04-16. Commit `d208652`. Suite 608 passed.
