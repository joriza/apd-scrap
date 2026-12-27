# bloque-b-b8 — B8: contrato mixto de fetch_postulantes y sesión sin cerrar

Cierre del hallazgo B8 de `docs/DISENO_BLOQUE_B.md`: sesión de
`check_offer` sin cerrar y contrato fail-soft no documentado.

## Specs

- S1: `APDScraper.close()` cierra también `_check_offer_session` si existe, con el mismo patrón que `_postulantes_session` (getattr, close, debug, sin fallar si es None).
- S2: Docstring de `fetch_postulantes` documenta el contrato fail-soft: ante error de red o JSON inválido loguea y devuelve `None` (no eleva), a diferencia de `fetch_all_records` que propaga `FetchError`/`RetryError`. Mantener el comportamiento actual (no cambiar a excepción).
- S3: Tests en `tests/test_fetch_postulantes_sesion.py`: `close()` cierra `_check_offer_session`; `fetch_postulantes` devuelve `None` cuando `session.get` levanta `RequestException` y cuando el contenido no es JSON. Suite completa sin test de red en verde.

## Tasks

- T1 [S1] Cerrar `_check_offer_session` en `close()` → commit d2603e4
- T2 [S2] Documentar contrato fail-soft en docstring → commit d2603e4
- T3 [S3] Tests de cierre de sesión y contrato `None` → commit d2603e4

## Log

- L1 (usuario, verbatim): «ya está completa la etapa 1? continúe en una nueva rama la siguente etapa»
- L2: Exploración de `docs/DISENO_BLOQUE_B.md` B8 con evidencia: catch fail-soft en `apd_scrap/scrapers/apd_scraper.py:761-765`; `close()` en `:633-658` no cierra `_check_offer_session` (creada en `:379-393`). B2 queda para rama aparte.
- L3: Implementado por worker y verificado en parent: S1-S3 cubiertos; focused 6 passed, suite completa (sin test de red) 695 passed. Commit `d2603e4`.
