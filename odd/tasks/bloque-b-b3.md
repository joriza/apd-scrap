# bloque-b-b3 — B3: acoplamiento de dominio a datos, entorno y estado global

Cierre acotado del hallazgo B3 de `docs/DISENO_BLOQUE_B.md`: sacar la
constante de dominio del módulo de esquema, unificar la normalización de
clave de escuela y anclar la ruta de `escuelas_coords.json` al repo.

## Specs

- S1: Nuevo módulo hoja `apd_scrap/dominio.py` (sin imports de `apd_scrap`) con la tupla `ASIGNATURAS_AUTORIZADAS` movida byte a byte desde `apd_scrap/database/schema.py` y la función `clave_escuela(escuela: str) -> str` (lógica actual: strip; si `len > 6`, últimos 6 caracteres).
- S2: `apd_scrap/database/schema.py` re-exporta `ASIGNATURAS_AUTORIZADAS` desde `apd_scrap.dominio` (mismo objeto, compatibilidad de imports existentes). `embudo.py` importa `ASIGNATURAS_AUTORIZADAS` y `clave_escuela` de `dominio`; `_clave_escuela` delega en `dominio.clave_escuela` (se mantiene el alias para `reporte.py` y usos internos). `traslados.py` hace que `_clave` delegue en `dominio.clave_escuela`.
- S3: `apd_scrap/traslados.py` ancla `ARCHIVO_COORDS` al directorio del repo (`join(dirname(dirname(abspath(__file__))), "escuelas_coords.json")`), en vez de cwd; comportamiento idéntico corriendo desde la raíz del repo y los tests que parchean el atributo siguen funcionando.
- S4: No se introduce `ClienteCoords` ni se cambia el cache global `_DATOS_CACHE` (diferido por el hallazgo hasta reactivar traslados). No cambiar el gating de traslados en `pipeline_lectura.py` (corresponde a otro hallazgo).
- S5: Nuevo `tests/test_dominio.py`: identidad `schema.ASIGNATURAS_AUTORIZADAS is dominio.ASIGNATURAS_AUTORIZADAS`, tupla no vacía y códigos en mayúsculas, tabla de `clave_escuela` (`0136DM0453`→`DM0453`, `DM0453`→`DM0453`, `abc`→`abc`, `""`→`""`), y equivalencia de `embudo._clave_escuela`/`traslados._clave` con `dominio.clave_escuela`. Subset de tests relacionados y suite completa sin test de red en verde; `ruff`/`mypy` limpios en lo tocado.

## Tasks

- T1 [S1] Crear `apd_scrap/dominio.py` con la constante y `clave_escuela` → commit 951e858
- T2 [S2] Re-exportar en `schema.py` y delegar en `embudo.py`/`traslados.py` → commit 951e858
- T3 [S3] Anclar `ARCHIVO_COORDS` al repo → commit 951e858
- T4 [S5] Tests y suite → commit 951e858

## Log

- L1 (usuario, verbatim): «actualice el documento del plan y continue»
- L2: Exploración de B3 con evidencia: `embudo.py:27` importa `ASIGNATURAS_AUTORIZADAS` de `database/schema.py:393-640`; `traslados.py:24` usa ruta relativa a cwd y `:116-122` duplica `_clave_escuela` de `embudo.py:45-51`; `reporte.py:210` importa `_clave_escuela`. Diferidos: `ClienteCoords` y gating de traslados en lectura.
- L3: Implementado por worker y verificado en parent: S1-S5 cubiertos; focused 130 passed, suite completa (sin test de red) 740 passed; ruff/mypy limpios. Commit `951e858`.
