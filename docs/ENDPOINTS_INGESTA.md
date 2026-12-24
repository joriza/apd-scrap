# Endpoints de ingesta de información

Referencia rápida de las fuentes de datos del proyecto (actualizado
2026-12-26). Respaldo en memoria: `ingesta-endpoints-apd`.

## 1. Ofertas (pública)

```
https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.encabezado/select
```

- Solr/JSON: `q`, `fq` (estado, distrito), `rows`, `start`, facets.
- Cliente: `apd_scrap/scrapers/apd_scraper.py`; URL en `config.yaml`
  (`api.base_url`), configurable por env `APD_API_URL`.
- Sin autenticación; incluye `check/offer` para postulantes por oferta.

### Variante de consulta amplia con parciales (URL del portal APD)

El portal APD (`misservicios.abc.gob.ar/actos.publicos.digitales/`) consulta
esta MISMA API pública con facetas (sin backend propio — confirmado 2026-12-26:

ofertas por distrito idénticas 1:1 a nuestra ingesta; MERLO 57/57, MORENO 17/17,

MORÓN 13/13, LANÚS 5/5, cualquier estado MERLO 13.538/13.538). Consulta tipo:

```
https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.encabezado/select?rows=0&facet=true&facet.limit=-1&facet.mincount=1&json.nl=map&facet.field=descdistrito&q=*:*&wt=json
```

- `rows=0` + facets: totales por distrito en una sola llamada rápida, sin
  traer las ofertas. Útil para dashboards/verificaciones de consistencia.
- Variante por niveles/áreas (`facet.field=descnivelmodalidad`):

```
https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.encabezado/select?rows=0&facet=true&facet.limit=-1&facet.mincount=1&json.nl=map&facet.field=descnivelmodalidad&q=*:*&wt=json
```

  Totales por nivel/modalidad en una llamada (mismo patrón `rows=0` + facets).
- Variante por cargo (`facet.field=cargo`):

```
https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.encabezado/select?rows=0&facet=true&facet.limit=-1&facet.mincount=1&json.nl=map&facet.field=cargo&q=*:*&wt=json
```

  Totales por tipo de cargo. Nota: la faceta es `cargo`, no la materia — el
  inventario por MATERIA se obtiene con `facet.field=areaincumbencia`
  (siguiente punto).
- Variante por estado (`facet.field=estado`):

```
https://servicios3.abc.gob.ar/valoracion.docente/api/apd.oferta.encabezado/select?rows=0&facet=true&facet.limit=-1&facet.mincount=1&json.nl=map&facet.field=estado&q=*:*&wt=json
```

  Totales por estado (Publicada, Designada, Anulada, etc.) en una llamada —
  la foto completa del ciclo de vida del inventario sin traer ofertas.
- Con `facet.field=areaincumbencia` da el inventario de materias (1149
  valores crudos históricos; la lista curada vive en `schema.py`).
- Diferencia pendiente de explicar: con `estado:publicada` la API suma 3.656
  y el portal APD logueado muestra 610 — el portal aplica filtros de sesión
  (hipótesis: niveles del listado del docente). Capturar la URL de la
  consulta del portal cuando muestre 610 (F12 → Red → Copiar URL) revela los
  `fq` exactos. Mejora potencial: replicarlos para notificar solo ofertas
  postulables.

## 2. Postulantes (pública)

- `POSTULANTES_API_URL` en `config.yaml` (env `APD_POSTULANTES_API_URL`).
- Postulantes y ganadores por oferta; también `check/offer` en el scraper.

## 3. Oblea (portal PID, pública por documento)

```
http://servicios.abc.gob.ar/servaddo/puntaje.ingreso.docencia/
```

- Form: POST `redirector.cfm` → `ingreso.servaddo.cfm` con documento/anio/
  listado en base64 + cookie anti-bot `z31tst3mp3l`.
- Trae: nombre, distritos solicitados, asignaturas y puntajes del docente.
- Año de listado MANUAL (vigente 2027). Fuente de verdad para alta de
  docentes. No implementado aún (futuro `fetch_oblea`).

## Reglas de manejo

- Ninguna consulta usa datos personales como parámetro (oblea usa documento,
  pero es consulta pública de registro).
- Credenciales/cookies de sesiones del portal: nunca en el chat ni en logs;
  archivo local git-ignored, borrado tras uso.
- Escuelas: default = todas las de los distritos del docente; exclusión
  manual (docs/BACKLOG_EXCLUSION_ESCUELAS.md).
