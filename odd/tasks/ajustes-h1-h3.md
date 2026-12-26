# ajustes-h1-h3

Implementación de los hallazgos H1 y H3 de la auditoría de diseño 2026-12-26 (H2 descartado por falso positivo).

## Specs

- S1 (usuario, verbatim): «Implemente H1, 2 y 3»
- S2 (H1): `CoreMixin`/`ScrapingPipeline` guarda la `Config` recibida por constructor; `main` le pasa la instancia creada; los modos no construyen `Config()` para guardia, traslados, esperas, oblea ni directorio de salida; el scraper por defecto recibe la misma config.
- S3 (H2 descartado): `Config.__init__` reexpone atributos después de `_load_config` (`config.py:110-111`); verificado que `APD_DB_PATH`, `APD_OUTPUT_DIR`, `APD_LOG_LEVEL` y `APD_LECTURA_REINTENTOS_MIN` se reflejan en los atributos expuestos. No hay defecto que implementar.
- S4 (H3): `OfertaRepository.max_ige()` centraliza el máximo de `ige`; el pipeline guarda ofertas por el repositorio y no ejecuta SQL; `_log_validador` usa la conexión abierta (o `DatabaseConnection` si no recibe conexión); la ruta de `pendientes_cambio_estado.txt` es configurable (`output.pendientes_cambio_estado`) con el default actual.
- S5: Sin cambios de comportamiento observable por defecto (CLI, códigos de salida, datos persistidos, ruta default de pendientes).

## Tasks

- T1 (S2): H1 — inyección real de Config en pipeline y scraper; tests. commit:5396cf7 ✅
- T2 (S4): H3 — max_ige en repositorio, guardado por repo, validador sobre conexión abierta, ruta de pendientes configurable; tests. commit:5396cf7 ✅

## Log

- L1 (usuario, verbatim): «Implemente H1, 2 y 3»
- L2: H2 descartado: la auditoría leyó el `_expose_attributes()` intermedio de `_override_with_env` y omitió el del final de `Config.__init__` (`config.py:111`); prueba directa con env vars confirma atributos correctos.
- L3: Verificación: 7 tests nuevos RED→GREEN en `tests/test_ajustes_h1_h3.py`, suite completa 639 passed, mypy 43 archivos sin errores. `Config` del pipeline es lazy (propiedad) para preservar el test que setea `APD_LECTURA_REINTENTOS_MIN` después de construir el pipeline.
