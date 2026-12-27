# bloque-b-b7 — B7: restos de bajo impacto en repositorios y exportador

Cierre acotado del hallazgo B7 de `docs/DISENO_BLOQUE_B.md`: limpieza de
restos muertos, espacio libre sobre el volumen de salida, hojas unificadas y
`except` desnudos.

## Specs

- S1: En `apd_scrap/database/repositories.py` (`save_ofertas`), eliminar la construcción de `iges` y la línea no-op `iges = iges`; sin cambio observable en logs, deduplicación (`vistos`) ni retorno.
- S2: Eliminar `OfertaRepository.TABLAS_VALIDAS` (sin uso); `DatabaseConnection.TABLAS_VALIDAS` queda como única whitelist (la usada por `get_count`).
- S3: En `apd_scrap/exporters/excel_exporter.py`, `_validate_export_safety` calcula `output_dir = os.path.dirname(output_path) or os.getcwd()` antes de consultar espacio y pasa ese directorio a `_get_available_disk_space(path)`; el método mide el volumen de `path` en ambas ramas (Windows y POSIX) y en `except Exception` loguea warning y conserva el fallback de 1 GB.
- S4: Unificar `_export_ofertas_sheet` y `_export_postulantes_sheet` en un helper `_export_sheet(...)`; las funciones originales quedan como wrappers de una línea. Preservar nombres de hojas, tablas Excel (`TableOfertas`/`TablePostulantes`) y uso de paginados.
- S5: Reemplazar los `except:` desnudos de `apd_scrap/exporters/formatters.py` por `except Exception:` manteniendo la tolerancia actual.
- S6: En `repositories.py`, extraer un helper para el fallback de DDL por `"no such table"` usado en `_guardar_catalogos` y `_guardar_docentes_y_postulaciones`, preservando la semántica (reintento único tras ejecutar los DDL; `raise` si vuelve a fallar).
- S7: Nuevo `tests/test_b7_limpieza.py` con: `not hasattr(OfertaRepository, "TABLAS_VALIDAS")`; `get_count` válido/`ValueError` sigue igual; captura del `path` pasado a `_get_available_disk_space` igual a `os.path.dirname(output_path)` y fallback+warning ante excepción; smoke de `export_data("both", ...)` con hojas `Ofertas`/`Postulantes`/`Resumen`; regresión de dedup con tests existentes de ofertas. Subset de database/export y suite completa sin test de red en verde; `ruff`/`mypy` limpios en lo tocado.

## Tasks

- T1 [S1, S2] Limpiar restos muertos en `repositories.py` → commit 2501275
- T2 [S6] Helper de fallback DDL en `repositories.py` → commit 2501275
- T3 [S3, S4] Espacio libre sobre salida y hoja unificada en `excel_exporter.py` → commit 2501275
- T4 [S5] `except Exception:` en `formatters.py` → commit 2501275
- T5 [S7] Tests y suite → commit 2501275

## Log

- L1 (usuario, verbatim): «actualice el documento del plan y continue»
- L2: Exploración de B7 con evidencia: `repositories.py:520-522` `TABLAS_VALIDAS` muerto; `:103,106` `iges`/`iges = iges` no-op; DDL fallback duplicado en `:316-322` y `:859-865`; `excel_exporter.py:207-227` mide dir del paquete y `_validate_export_safety` lo llama antes de calcular `output_dir`; hojas casi idénticas `:231-273`/`:275-319`; `formatters.py:163,192,217` `except:` desnudos.
- L3: Implementado por worker y verificado en parent: S1-S7 cubiertos; focused 95 passed, suite completa (sin test de red) 748 passed; ruff/mypy limpios. Commit `2501275`.
