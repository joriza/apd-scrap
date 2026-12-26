# Implementación: normalización de la base de datos (ítem 16)

Plan unificado, ítem 16. Fuente de diseño: `docs/BACKLOG_NORMALIZACION.md`
("Plan completo de normalización"). Feature: `odd/tasks/normalizacion-bd.md`.

## Alcance implementado (fases 0-2 + migración, no destructivo)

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
- Suite completa: 632 passed; ruff limpio en lo tocado.

## Pendientes (fuera de esta entrega)

- **Fase 3 — columnas muertas**: `observaciones` (73% vacío), `idsuna` (50%)
  y `cuilautor` en `postulantes` requieren decisión del usuario.
- **Fase 4 — FKs reales y constraints**: solo después de verificar las fases
  1-3 en producción (activar `PRAGMA foreign_keys=ON`, declarar FKs reales).
- `docentes`/`postulaciones` aún no reemplazan consumidores: `postulantes`
  sigue siendo la fuente leída por el embudo (escritura dual).
