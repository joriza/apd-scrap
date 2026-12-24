# Extractor de oblea ServaDDo (Fase 2, Etapa 6)

Implementación: `apd_scrap/oblea.py` — oblea de Puntaje Ingreso a la
Docencia, fuente oficial de puntajes por incumbencia y rama.

## Endpoint

`http://servicios.abc.gob.ar/servaddo/puntaje.ingreso.docencia/ingreso.servaddo.cfm`
con parámetros **base64**: `documento` (DNI), `anio` (ciclo lectivo),
`listado` (`oficial`), `tipo` (opcional). El servidor exige la cookie
anti-caché `z31tst3mp3l` (si falta, reenvía el shell anti-bot).

## API

- `construir_url(documento, anio, listado="oficial", tipo=None)` — URL con
  parámetros base64.
- `parsear_oblea(html) -> list[FilaOblea]` — extrae las filas de la tabla.
- `fetch_oblea(documento, anio, ...)` — descarga y parsea (fallo suave,
  lista vacía ante error/shell).
- `filas_a_dict(filas)` — clave `(cargoarea, rama)` → datos de la fila,
  para cargar el campo `puntajes` del YAML de docente.

## Reglas de parseo (spec S13, validadas contra oblea real 2027)

- La unidad es la **FILA** (`cargoarea` + `rama`): la misma incumbencia
  puntúa distinto por rama; **NO se agregan filas** de la misma incumbencia.
- `puntaje_base` = celda `rpi="titulo"` ("Por Título");
  `total` = primer `td` **sin** atributo `rpi` siguiente al
  `rpi="bonificante"` ("Puntaje Total").
- Denominación desde la primera columna (ej. "ADULTOS y CENS (L)"); la
  letra de rama sale de ahí y solo es identificador interno — nunca se
  asume mapeo letra→denominación.

## Ventana horaria y privacidad

- El endpoint **no responde entre 01:00 y 05:00** (devuelve el shell
  anti-bot): correr las obtenciones reales fuera de esa franja... en
  realidad la restricción es inversa: la oblea dejó de servir en esa
  ventana observada; ante 0 filas el módulo loguea la advertencia.
- El **DNI/CUIL nunca aparece en logs** (regla de la 7ª ronda); los tests
  usan fixtures anonimizados y lo verifican (`caplog`).

## Estado

- Extractor + parser + tests (13) implementados; suite 517 passed.
- Obtección real verificada (2026-12-26, fuera de la franja deshabilitada):
  docente 1 = 239 filas, docente 2 = 113 filas (ciclo 2027); pares del
  análisis (NTI T/E/A 38.29/39.85/42.35, APE A 49.35) matchean exactamente.
  Artefactos en `docentes/obleas/*.json` (excluidos de git por datos
  personales).
- Pendiente: T7.2 — comparación de escalafón con `pun_res`; requiere
  resolver el mapeo del código de incumbencia de la oferta al par
  (asignatura, rama) de la oblea.
