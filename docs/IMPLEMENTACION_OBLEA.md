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

## Actualización 2026-12-26

- Ventana observada (hora Argentina): el endpoint seguía devolviendo el
  shell/form a las 05:22–05:26 (incluso para docente 1 y para 2026/2027) y
  volvió a responder a las 05:48:58; el rango documentado `01:00–05:00` no
  es exacto. A partir de las 06:04 el servidor devolvió HTTP 503 (caído al
  cierre de la sesión).
- Obleas reales 2026 cargadas para docentes 3 y 4 (solo listado `oficial`):
  Patricia Soliz 98 filas / 86 códigos; Yanina Duran 41 filas / 29 códigos.
- **Pendiente**: completar la **unión multi-listado** de docentes 3 y 4
  (regla de `docs/SESION_2026-12-24.md`); los códigos postulados que faltan
  en `oficial` (`WCO/WEC/WEE/WPC` de Patricia, `J4W` de Yanina) pertenecen a
  otros listados (fines/encierro), no están fuera de la oblea. El intento
  quedó bloqueado por el 503.
- Detalle completo de la sesión: `docs/SESION_2026-12-26_ingestas_oblea.md`.
