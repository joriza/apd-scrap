# bloque-b-b6 — B6: Config con esquema único de claves

Cierre acotado del hallazgo B6 de `docs/DISENO_BLOQUE_B.md`: declarar en
`DEFAULT_CONFIG` las claves que hoy se leen con defaults duplicados, validarlas
en `validate()` y ubicar `ConfigError` en la jerarquía de dominio.

## Specs

- S1: Declarar en `DEFAULT_CONFIG` de `apd_scrap/config.py` las 4 claves flat hoy ausentes con los defaults que usan los consumidores: `persistencia_distritos: ["MERLO"]`, `traslados_activos: False`, `max_duracion_corrida_min: 120`, `oblea_anio: 2026`. No tocar `_expose_attributes` ni overrides de entorno.
- S2: Extender `Config.validate()` para validar: `oblea_anio` entero o string convertible a entero; `traslados_activos` booleano (rechazar strings como `"false"`); `max_duracion_corrida_min` numérico >= 0 (0 = sin límite); `persistencia_distritos` lista vacía o de elementos convertibles a string. Errores agregados con el patrón existente de `errors`/`ConfigError`.
- S3: Mover `ConfigError` a `apd_scrap/exceptions.py` como subclase de `APDScrapError`; en `apd_scrap/config.py` re-exportarlo desde `apd_scrap.exceptions` para que `from apd_scrap.config import ConfigError` siga funcionando. Sin import circular.
- S4: Agregar `TestConfigEsquemaB6` en `tests/test_config.py`: defaults presentes vía `get()`, `validate()` pasa con defaults, casos inválidos de cada clave, `issubclass(ConfigError, APDScrapError)`, import desde `apd_scrap.config`, y YAML que sobrescribe las 4 claves. Consumidores y `stateful.py` sin cambios.

## Tasks

- T1 [S1, S2] Claves en `DEFAULT_CONFIG` y validaciones en `validate()` → commit 396add3
- T2 [S3] `ConfigError` en `exceptions.py` + re-export en `config.py` → commit 396add3
- T3 [S4] Tests de esquema y compatibilidad → commit 396add3

## Log

- L1 (usuario, verbatim): «ya está completa la etapa 1? continúe en una nueva rama la siguente etapa»
- L2: Exploración de B6 con evidencia: `DEFAULT_CONFIG` en `apd_scrap/config.py:56-105` no declara `persistencia_distritos`, `traslados_activos`, `max_duracion_corrida_min` ni `oblea_anio`; defaults duplicados en `main.py`, `pipeline_core.py`, `pipeline_docentes.py`, `stateful.py`; `validate()` en `:374-412` no se llama en runtime; `ConfigError` en `:39-42` fuera de `APDScrapError`. Preserva comportamiento; solo endurece `validate()`.
- L3: Implementado por worker y verificado en parent: S1-S4 cubiertos; focused 56 passed, suite completa (sin test de red) 727 passed; mypy limpio; ruff sin hallazgos nuevos (B904 preexistente en config.py:174). Commit `396add3`.
