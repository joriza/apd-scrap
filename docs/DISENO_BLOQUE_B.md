# Auditoría de diseño — Bloque B (documentado, sin cambios de código)

Hallazgos B2–B8 de la auditoría de diseño del 2026-12-27 (ronda posterior al
Bloque A, commits `8cb4165`, `d7bb993`, `2b6adcb`, `5e0c431`). Disposición
acordada: **solo documentar**; cada ítem indica evidencia actual y la acción
recomendada cuando se toque el área. B1 (`ingesta.py`/`stateful.py` sin
cablear) queda fuera: requiere decisión del usuario.

## B2 — Formatos de `horarios_ocupados` interpretados en 3 módulos

- Evidencia: validación en `apd_scrap/docentes.py:109` (`_validar_horarios_dict`
  y rama lista en `_validar`), parseo en `apd_scrap/pipeline_docentes.py:74`
  (`_ocupacion_docente`), formateo en `apd_scrap/config_informe.py:19`
  (`_horarios_ocupados_texto`).
- Riesgo: la validación y el parseo no cubren exactamente los mismos casos
  (p. ej. listas legacy de tuplas en `_ocupacion_docente`); un formato nuevo
  exige tocar tres módulos.
- Acción recomendada: al tocar `Docente`, normalizar los tres formatos a un
  único modelo en el loader y consumir ese modelo en embudo e informe.

## B3 — Acoplamiento de dominio a datos, entorno y estado global

- Evidencia: `apd_scrap/embudo.py:27` importa `ASIGNATURAS_AUTORIZADAS` de
  `apd_scrap.database.schema` (dominio depende de la capa de datos);
  `apd_scrap/traslados.py:24,40,44-80` usa `_DATOS_CACHE` global y la ruta
  relativa al cwd `escuelas_coords.json`; `_clave_escuela`
  (`apd_scrap/embudo.py:45`) y `_clave` (`apd_scrap/traslados.py:116`)
  duplican la normalización "últimas 6 letras".
- Riesgo: reglas de negocio no testeables sin cwd/BD; el caché global
  contamina tests.
- Acción recomendada: si se reactiva traslados (`traslados_activos: true`),
  inyectar el cliente de coordenadas y mover la normalización de escuela y
  la constante de materias a un módulo de dominio.

## B4 — Duplicación de flujos del pipeline y salida inconsistente

- Evidencia: bucle de reintentos copiado en `apd_scrap/pipeline_lectura.py:105`
  y `apd_scrap/pipeline_docentes.py:41`; el PDF de `--lectura` se escribe
  relativo al cwd (`apd_scrap/pipeline_lectura.py:174`) mientras el modo
  docentes lo escribe bajo `OUTPUT_DIR` (`apd_scrap/pipeline_docentes.py:275`);
  `--enviar` sin `--lectura`/`--docentes` se ignora en silencio
  (`apd_scrap/cli/commands.py:254-318`).
- Riesgo: artefactos en ubicaciones distintas según el modo y flags sin
  efecto sin aviso.
- Acción recomendada: unificar la ruta de salida de ambos modos bajo
  `output.directory` y validar combinaciones de flags al parsear.

## B5 — Test suite sin `conftest.py` y acoplada a internals

- Evidencia: no existe `tests/conftest.py`; fixtures `autouse` duplicadas en
  `tests/test_database.py:15` y `tests/test_modular.py:19`; la mayoría de los
  archivos usan `tmp_path`/`monkeypatch` y varios parchan nombres internos
  (p. ej. `apd_scrap.reporte.generar_pdf`, `apd_scrap.notificador.Notificador`).
- Riesgo: mover módulos rompe tests sin señalar el contrato real.
- Acción recomendada: al tocar los módulos afectados, centralizar el
  aislamiento de cwd/escrituras en un `conftest.py` y preferir inyección
  (`notificador_factory`, `scraper`) sobre parches de módulo.

## B6 — `Config` sin esquema único de claves

- Evidencia: claves usadas en código/config fuera de `Config.DEFAULT_CONFIG`
  (`apd_scrap/config.py:62-120`): `oblea_anio`
  (`apd_scrap/pipeline_docentes.py:235`, `main.py:78,124`),
  `traslados_activos` (`apd_scrap/pipeline_core.py:119`),
  `max_duracion_corrida_min` (`apd_scrap/pipeline_core.py:106`),
  `persistencia_distritos` (`apd_scrap/stateful.py:39`). `ConfigError` vive
  en `apd_scrap/config.py:39`, fuera de `apd_scrap/exceptions.py`.
- Riesgo: defaults dispersos y sin validación central; errores de config
  fuera de la jerarquía `APDScrapError`.
- Acción recomendada: al modificar `Config`, declarar y validar esas claves
  en `DEFAULT_CONFIG`/`validate()` y reubicar `ConfigError`.

## B7 — Restos de bajo impacto en repositorios y exportador

- Evidencia: `TABLAS_VALIDAS` sin uso en `OfertaRepository`
  (`apd_scrap/database/repositories.py:522`; la whitelist viva es
  `DatabaseConnection.TABLAS_VALIDAS`,
  `apd_scrap/database/connection.py:333`); `iges = iges` no-op
  (`repositories.py:106`); fallback de DDL por string `"no such table"`
  (`repositories.py:319,862`); `_get_available_disk_space` mide el disco del
  directorio del paquete y no del output y ante error devuelve 1 GB
  (`apd_scrap/exporters/excel_exporter.py:207-227`); `_export_ofertas_sheet`
  y `_export_postulantes_sheet` casi idénticos
  (`excel_exporter.py:231,275`); `except:` desnudos en
  `apd_scrap/exporters/formatters.py:163,192,217`.
- Riesgo: bajo; confusión y falsos positivos al mantener.
- Acción recomendada: limpieza oportunista al tocar esos archivos.

## B8 — Contrato mixto de `fetch_postulantes` y sesión sin cerrar

- Evidencia: `apd_scrap/scrapers/apd_scraper.py:644` captura
  `RequestException/KeyError/JSONDecodeError` y devuelve `None` (mientras
  `fetch_all_records` propaga excepciones); `_check_offer_session`
  (`apd_scraper.py:288-294`) no se cierra en `close()`
  (`apd_scraper.py:509-525`, que sí cierra `session` y
  `_postulantes_session`).
- Riesgo: fallos de red de postulantes indistinguibles de "sin datos" y
  sesión HTTP liberada solo por GC.
- Acción recomendada: cerrar `_check_offer_session` en `close()` al próximo
  toque del scraper y dejar documentado que `fetch_postulantes` es
  fallo-suave (el enriquecimiento del informe lo trata así).

## Descartados (Bloque C, sin cambios)

- Cuerpos de `Protocol` con retornos vacíos: reglas ast-grep del repo
  prohíben `...`/`NotImplementedError`.
- Migrar `Validators` legacy a `exceptions.py`: el flujo productivo solo usa
  `mask_cuil`.
- Reemplazar códigos `int` 0/1 del pipeline por excepciones hacia `main.py`:
  es el contrato del CLI/CI.
