# normalizacion-fase3 — Fase 3 de normalización de BD (columnas muertas)

Definición detallada de la fase 3 de `docs/BACKLOG_NORMALIZACION.md` según
las decisiones registradas por el usuario el 2026-12-27. Estado: **implementada** (T1-T6; ver L4).

## Decisiones de alcance (2026-12-27)

- `observaciones` (tabla `ofertas`): **mantener como está**. Usuario:
  «mantener como está, aveces tiene dato importante». Sigue en esquema y
  escritura.
- `idsuna` (tabla `ofertas`): **mantener tal como está**. Sigue en esquema y
  escritura.
- `cuilautor` en `postulantes`: **dejar de escribir y conservar histórico**.
  El dato de la oferta ya vive en `ofertas.cuilautor`; en `postulantes` la
  columna queda como histórico de solo lectura. Decisión 2026-12-27: tras
  validar cobertura contra `ofertas.cuilautor`, eliminarla con migración y
  backup.

## Specs

- S1: `observaciones` e `idsuna` no sufren cambios de esquema ni de
  escritura. Siguen presentes en `COLUMNAS`, `CREATE_TABLE_SQL` y en
  `save_ofertas`; un test de regresión fija que un valor guardado en ambas se
  conserva y que las columnas existen.
- S2: `save_postulantes` deja de persistir `cuilautor` en `postulantes` para
  filas nuevas: aunque el payload de la API traiga `cuilautor`, la columna
  queda `NULL` en altas nuevas.
- S3: Al re-guardar un postulante existente (misma PK `(ige, cuil)`), el valor
  histórico de `postulantes.cuilautor` **se conserva** (no se pisa con NULL ni
  con un valor nuevo), mientras el resto de las columnas mantiene la
  actualización actual. Para lograrlo, el `INSERT OR REPLACE` de
  `postulantes` pasa a un UPSERT (`INSERT ... ON CONFLICT(ige, cuil) DO UPDATE
  SET ...`) que excluye `cuilautor` del `SET`; la columna `cuilautor` permanece
  en el DDL de la tabla como histórico.
- S4: Sin cambios destructivos de esquema ni migración de datos existentes en
  esta fase. Decisión 2026-12-27: una vez validada la cobertura con la consulta
  de auditoría, la columna `postulantes.cuilautor` se eliminará con migración
  destructiva controlada y backup previo. `cuilautor` en `postulantes` sigue en `CREATE_TABLE_POSTULANTES_SQL`
  y en bases existentes; no se agrega `DROP COLUMN`. `scripts/migrar_normalizacion.py`
  y la escritura dual `docentes`/`postulaciones` no cambian su contrato.
- S5: La validación previa a una futura eliminación de la columna queda
  documentada como consulta SQL de auditoría (no se ejecuta en esta fase):
  contar filas con `postulantes.cuilautor` no nulo y verificar que
  `ofertas.cuilautor` cubre esos casos con el mismo valor canónico.

## Tasks

- T1 [S1] Test de regresión de `observaciones` e `idsuna` (sin cambio de código de producción)
- T2 [S2, S3] Cambiar `get_insert_postulantes_sql()` a UPSERT sin tocar `cuilautor` y quitar `cuilautor` de las columnas insertadas/actualizadas (mantener la columna en el DDL)
- T3 [S3] Ajustar `save_postulantes`/`COLUMNAS_POSTULANTES` o la lista de columnas de inserción para que las filas nuevas omitan `cuilautor` sin afectar el resto de columnas ni el conteo de retorno
- T4 [S2, S3] Tests nuevos: alta nueva guarda `cuilautor` NULL aunque el payload lo traiga; re-save preserva `cuilautor` histórico y actualiza el resto de columnas; base vieja con histórico mantiene valor; escritura dual `docentes`/`postulaciones` intacta
- T5 [S4, S5] Documentar en `docs/BACKLOG_NORMALIZACION.md` e `docs/IMPLEMENTACION_NORMALIZACION.md` el estado implementado y la consulta de auditoría previa a eliminar la columna
- T6 [S4] Correr subset de normalización/database y suite completa sin test de red; ruff/mypy limpios en lo tocado

## Superficies de edición previstas

- `apd_scrap/database/schema.py` (`COLUMNAS_POSTULANTES`, `get_insert_postulantes_sql`, sin tocar DDL de `cuilautor`)
- `apd_scrap/database/repositories.py` (`save_postulantes` y armado de `values_list` si hace falta)
- `tests/test_normalizacion_bd.py` o `tests/test_fase3_normalizacion.py` (nuevo)
- `docs/BACKLOG_NORMALIZACION.md`, `docs/IMPLEMENTACION_NORMALIZACION.md`
- `odd/tasks/normalizacion-fase3.md` (este documento; evidencia en Log)

## Consulta de auditoría para futura eliminación de `postulantes.cuilautor`

```sql
-- Filas con histórico en postulantes que no tendrían respaldo en ofertas
SELECT COUNT(*)
FROM postulantes p
JOIN ofertas o ON o.ige = p.ige
WHERE p.cuilautor IS NOT NULL
  AND TRIM(p.cuilautor) <> ''
  AND (o.cuilautor IS NULL OR TRIM(o.cuilautor) <> TRIM(p.cuilautor));

-- Cobertura de la columna histórica
SELECT COUNT(*) AS total,
       SUM(CASE WHEN cuilautor IS NOT NULL AND TRIM(cuilautor) <> '' THEN 1 ELSE 0 END) AS con_dato
FROM postulantes;
```

## Criterio de aceptación

- S1-S5 cubiertos con tests; suite completa en verde; sin pérdida de
  `observaciones`/`idsuna` ni del histórico de `cuilautor` en `postulantes`.
- El cambio de `INSERT OR REPLACE` a UPSERT no altera el retorno de
  `save_postulantes`, la sincronización de ganador ni la escritura dual.

## Log

- L1 (usuario, 2026-12-27): decisiones de fase 3: `observaciones` «mantener como está, aveces tiene dato importante.»; `idsuna` «Mantener tal como está»; `cuilautor` en `postulantes` «Dejar de escribir y conservar histórico».
- L2 (usuario, 2026-12-27): «avance con la definicion detallada del plan» — se documenta esta especificación sin implementar código todavía.
- L3 (usuario, 2026-12-27): definiciones adicionales: no implementar la fase 3 ahora; destino final de `postulantes.cuilautor` = eliminar con migración y backup tras validar cobertura; reporte programado sigue con `-d merlo` y chat único; scheduler Etapa 3 = homeserver systemd + CI en PRs.
- L4 (implementación, rama `fix/normalizacion-fase3`): T1-T6 implementadas. Test-first en `tests/test_fase3_normalizacion.py`: RED con 5 fallos en S2/S3 (`cuilautor` se escribía en altas nuevas y se pisaba al re-guardar) y 3 regresiones S1 en verde; GREEN tras cambiar `get_insert_postulantes_sql()` a UPSERT sobre `(ige, cuil)` sin `cuilautor` en INSERT/SET y quitarlo de `COLUMNAS_POSTULANTES` (columna conservada en el DDL). Documentada la consulta SQL de auditoría en `docs/BACKLOG_NORMALIZACION.md` y `docs/IMPLEMENTACION_NORMALIZACION.md`. Sin cambios en `scripts/migrar_normalizacion.py` ni en la escritura dual.
