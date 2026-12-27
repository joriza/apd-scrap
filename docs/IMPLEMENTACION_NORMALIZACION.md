# Implementación: normalización de la base de datos (ítem 16)

Plan unificado, ítem 16. Fuente de diseño: `docs/BACKLOG_NORMALIZACION.md`
("Plan completo de normalización"). Feature: `odd/tasks/normalizacion-bd.md`.

## Alcance implementado (fases 0-3 + migración, no destructivo)

- **Fase 0 — Canonicalización** (`apd_scrap/database/canonical.py`):
  `canonical_texto` (NFC, trim, colapsa espacios), `canonical_key` (clave en
  mayúsculas; vacío → None) y `canonical_descripcion` (entre variantes de un
  mismo código prefiere las que no traen U+FFFD y, entre esas, la más
  frecuente).
- **Fase 1 — Catálogos** (`schema.py`, `connection.initialize_schema`,
  `OfertaRepository.save_ofertas`): tablas `materias (codigo PK,
  descripcion_canonica)`, `escuelas (cue PK, domicilio_canonico, distrito)`,
  `operadores (cuil PK)`, `niveles (codigo PK, descripcion_canonica)`.
  Escritura dual: al guardar ofertas se hace upsert de catálogo con clave
  canónica; `ofertas` conserva sus columnas y valores originales. Claves
  vacías/NULL se omiten. Una descripción rota (U+FFFD) se reemplaza si llega
  una limpia; nunca al revés. Si la base es previa a la fase (sin tablas de
  catálogo), se crean al primer guardado.
- **Fase 2 — Docentes y postulaciones** (`schema.py`,
  `PostulanteRepository.save_postulantes`): tablas `docentes (cuil PK,
  nombres, telefono, email, fechanacimiento, tienehojaruta,
  tiene_cargo_titular, pun_titu, pun_res, recalificadoart, actualizado_en)` y
  `postulaciones (idpostulacion PK, ige, cuil, designado, puntaje, prioridad,
  estadopostulacion, listadoorigen, cupof)`. Escritura dual: un registro por
  cuil (upsert; un NULL/vacío entrante no pisa el dato bueno) y una fila por
  idpostulacion. `postulantes` queda intacta como respaldo y contrato.
- **Fase 3 — Columnas muertas** (`schema.py`, `PostulanteRepository.save_postulantes`):
  `observaciones` e `idsuna` se mantienen sin cambios de esquema ni de escritura.
  `COLUMNAS_POSTULANTES` y `get_insert_postulantes_sql()` pasan a un UPSERT
  sobre `(ige, cuil)` que excluye `cuilautor` del INSERT y del SET: las altas
  nuevas dejan `postulantes.cuilautor` en `NULL` aunque el payload lo traiga y
  los re-guardados conservan el valor histórico. La columna sigue en el DDL
  como histórico de solo lectura; sin `DROP COLUMN` ni migración destructiva.
  `scripts/migrar_normalizacion.py` y la escritura dual `docentes`/
  `postulaciones` no cambian su contrato.
- **Migración no destructiva** (`scripts/migrar_normalizacion.py`): crea las
  tablas nuevas (IF NOT EXISTS) y las puebla desde `ofertas`/`postulantes`
  (catálogos con descripción canónica; docente = registro más reciente por
  cuil; postulaciones por idpostulacion). Idempotente; no borra ni modifica
  `ofertas` ni `postulantes`. Uso: `python scripts/migrar_normalizacion.py
  [--db data/apd.db]` (backup previo recomendado: `python main.py --backup`).

## Verificación

- `tests/test_normalizacion_bd.py` (16 tests): canonicalización, tablas
  catálogo, escritura dual de ofertas, docentes+postulaciones, upsert sin
  duplicar y sin pisar con NULL, migración desde esquema viejo, idempotencia,
  tablas viejas intactas.
- `tests/test_fase3_normalizacion.py` (8 tests): regresión de
  `observaciones`/`idsuna`, alta nueva con `cuilautor` NULL, re-guardado que
  conserva histórico y actualiza el resto, base vieja con histórico, escritura
  dual `docentes`/`postulaciones` intacta.

## Auditoría previa a eliminar `postulantes.cuilautor` (futura fase)

No se ejecuta en esta fase; queda documentada para decidir la migración
destructiva controlada con backup previo:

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

## Pendientes (fuera de esta entrega)

- **Fase 4 — FKs reales y constraints**: solo después de verificar las fases
  1-3 en producción (activar `PRAGMA foreign_keys=ON`, declarar FKs reales).
- `docentes`/`postulaciones` aún no reemplazan consumidores: `postulantes`
  sigue siendo la fuente leída por el embudo (escritura dual).
