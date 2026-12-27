# api-zero-consistency — detección robusta de API caída disfrazada de cero ofertas

Endurecimiento de la lectura de ofertas: un cero amplio de la API no se acepta sin
corroboración por agregados (distrito, área/rama, provincia/estado); la API caída se
reintenta y se notifica distinto de un vacío real.

## Specs

- S1: «Evalue una deteccion robusta de que la api en realidad es una falla que sea oferta cero items. Aunque valido desde la teoría, es altamente improbable que no tenga items para toda la provincia, creo que viene por el lado de que luego de cero items no valide los numeros con los otros endpoints que agrupan totales por distintos items, como distrito o rama.»
- S2: Validación estructural siempre: HTTP 200; body no vacío; JSON decodificable; `response.numFound` entero ≥ 0; `response.docs` lista; si `numFound > 0` y se pidieron filas (`rows > 0`), `len(docs) > 0`; faceta presente cuando se pidió faceta. Cualquier fallo eleva `FetchError` o subtipo `ApiConsistencyError`.
- S3: Un cero amplio (consulta sin `ige_minimo`; por ejemplo `fetch_all_records(distrito)` sin filtros acotados) NO se acepta solo. Antes de aceptarlo se corrobora con consultas `rows=0&facet=true` sobre el mismo endpoint: faceta por `descdistrito` (mismo filtro de estado, sin filtro de distrito), faceta por área/rama (`descripcionarea`), y vista provincial/por estado (`q=*:*` sin `fq` de distrito, facet por `estado`/`descdistrito`). Si alguna corroboración válida contradice el cero → `ApiConsistencyError`. Si una corroboración falla o viene inválida (body vacío/HTTP malo) → también es falla de API; nunca se acepta como cero. Las consultas acotadas (`ige_minimo`/`ige` puntual) quedan exentas del chequeo de cero amplio. Las consultas de faceta no se validan recursivamente contra sí mismas.
- S4: El cero amplio genuino se acepta SOLO si distrito + área + provincia dan cero consistente y todas las corroboraciones responden JSON válido. En ese caso, «aceptarlo como dato real solo si distrito + área + provincia dan cero consistente y, aun así, notificar con un mensaje distinto de “API caída” para que quede visible.»: emitir un mensaje de Telegram distinto de `api_caida` y de `sin_ofertas` (por ejemplo `vacio_global`/`API devolvió vacío global`) desde el modo lectura con `enviar=True`.
- S5: `check/offer`: si se pidieron `iddetalles` (lista no vacía) y la respuesta trae solo objetos con campos vacíos (`iddetalle`/`estado` vacíos), tratarlo como `ApiConsistencyError`; una lista vacía legítima o entradas con datos válidos se aceptan.
- S6: En `pipeline_lectura.run_lectura`, `FetchError`/`ApiConsistencyError` se tratan como API caída retryable: reintentan según `lectura.reintentos_corrida_min` y al agotar reintentos llaman a `_avisar_api_caida` (Telegram “API no respondió”), nunca `_avisar_sin_ofertas`. El vacío global corroborado (S4) usa su mensaje distinto.
- S7: En la ingesta (`pipeline_run.run`), una anomalía de API (`FetchError`/`ApiConsistencyError`) aborta antes de guardar JSON/BD o cambiar estados/congelar. Un cero genuino en modo incremental (`ige_minimo`) sigue siendo resultado normal sin facetas.

## Tasks

- T1 [S1, S2, S5] Excepción `ApiConsistencyError` y validación estructural + `check/offer` semántico en scraper → commit c0ebda8
- T2 [S3, S4] Corroboración de cero amplio con facetas distrito/área/provincia y regla de aceptación → commit c0ebda8
- T3 [S4, S6] Notificador `vacio_global` y propagación en `pipeline_lectura` / `pipeline_run` → commit c0ebda8
- T4 [S1-S7] Tests (fakes, sin red), documentación en README/TAREAS_PROGRAMADAS y suite → commit c0ebda8

## Log

- L1 (usuario, verbatim): «Evalue una deteccion robusta de que la api en realidad es una falla que sea oferta cero items. Aunque valido desde la teoría, es altamente improbable que no tenga items para toda la provincia, creo que viene por el lado de que luego de cero items no valide los numeros con los otros endpoints que agrupan totales por distintos items, como distrito o rama. Evalue una un deteccion robusta y presente un plan de implementacion»
- L2 (usuario, verbatim): «me gusta la propuesta aceptarlo como dato real solo si distrito + área + provincia dan cero consistente y, aun así, notificar con un mensaje distinto de “API caída” para que quede visible.»
- L3: Contexto verificado 2026-12-26: el endpoint `apd.oferta.encabezado/select` responde HTTP 200, `application/json`, body vacío (0 bytes) para cualquier consulta; `/check/offer/` devuelve array con todos los campos vacíos. El scraper ya eleva `FetchError` por body vacío, pero `pipeline_lectura` lo captura como `APDScrapError` y retorna 1 sin reintentos ni aviso Telegram. Tests de errores/fallback/retry: 57 passed.
- L4: Implementado en commit c0ebda8 (433 insertiones, 10 archivos + test nuevo). Suite: 676 passed, 1 failed (`tests/test_modular.py::test_scraper`, API real devolviendo body vacío; fallo esperado del entorno). Target nuevos tests `tests/test_api_consistency.py`: 14 passed. Worker delegado falló por cuota 429 (zai) y se completó inline.
- L5: `gentle-ai-verify` sobre a001877..ffe7b76 dio fail por 2 blockers de S2: (a) `numFound>0` con `docs` vacío se aceptaba en `get_total_records` y `fetch_bloque` (solo `fetch_all_records` pasaba `require_docs=True`); (b) HTTP no-200 elevaba `RetryError` en vez de `FetchError`. Corregido: `_validar_respuesta_solr(data, rows=...)` exige docs cuando `rows>0 && numFound>0`, y `_fetch_data` traduce `requests.HTTPError` a `FetchError`. Tests de regresión S2 agregados en `tests/test_api_consistency.py`; mocks de `tests/test_scraper.py` actualizados; docs README/TAREAS_PROGRAMADAS ajustadas. Pendiente de decisión de alcance: propagación en `pipeline_docentes.py` (Risk item 3) y advisory de caché de cero global.
