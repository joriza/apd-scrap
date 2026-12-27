# normalizacion-bd

Normalización de la base de datos (punto 16 del plan unificado). Fuente:
`docs/BACKLOG_NORMALIZACION.md` (Plan completo de normalización, fases 0-4).

## Specs

- S1 (Fase 0 — canonicalización): "Normalizar encoding histórico (cp1252/UTF-8),
  colapsar variantes de descripción de materias y niveles, resolver 44 escuelas
  multi-domicilio". Función de canonicalización determinista (colapsa espacios,
  repara U+FFFD cuando haga falta), aplicada al construir catálogos y al escribir
  ofertas. Sin esto, cualquier catálogo nace sucio.
- S2 (Fase 1 — catálogos de ofertas): "Crear `materias`, `escuelas`,
  `operadores`, `niveles` (PK canónica). `ofertas` CONSERVA sus columnas
  actuales (escritura dual: al guardar oferta se resuelve el FK al catálogo)."
  Sin cambios de contrato para consumidores actuales.
- S3 (Fase 2 — docentes + postulaciones): crear `docentes` (PK `cuil`) con los
  datos de persona y situación del docente, y `postulaciones` (PK
  `idpostulacion`) con los datos de la postulación; `save_postulantes` hace
  upsert en ambas manteniendo `postulantes` como respaldo (escritura dual, sin
  romper consumidores). `postulantes` intacta.
- S4 (migración no destructiva): script/comando idempotente que crea tablas
  nuevas y migra datos existentes con `INSERT OR SELECT` (catálogos, docentes,
  postulaciones) sin borrar ni modificar tablas actuales; las tablas actuales y
  sus datos quedan intactos. No aplica en modo lectura (no toca la BD).
- S5 (retrocompatibilidad): los repositorios y consultas existentes conservan
  sus firmas y resultados; la suite completa pasa. Fases 3 (columnas muertas) y
  4 (FKs reales/constraints) quedan documentadas como pendientes: 3 requiere
  decisión del usuario y 4 solo tras verificar 1-3 en producción.

## Tasks

- T1 (S1-S2): canonicalización + tablas catálogo + escritura dual en `save_ofertas`; commit: (hecho inline, ver Log L2)
- T2 (S3): `docentes` + `postulaciones` + escritura dual en `save_postulantes`; commit: (hecho inline, ver Log L2)
- T3 (S4): script/módulo de migración idempotente + tests; commit: (hecho inline, ver Log L2)
- T4 (S5): docs `docs/IMPLEMENTACION_NORMALIZACION.md` + suite completa; commit: (hecho inline, ver Log L2)

## Log

- L1 (usuario, verbatim): «implemente punto 16» — ítem 16 del plan
  unificado (`docs/PLAN_UNIFICADO.md`): "Normalización de `ofertas` y
  `postulantes`", cuyo alcance es el plan de `docs/BACKLOG_NORMALIZACION.md`
  (fases 0-4, no destructivas). Se implementan fases 0-2 + migración; fases 3
  y 4 quedan documentadas como pendientes.
- L2 (parent, 2026-12-27): el worker delegado para T1 falló por cuota (429
  usage limit) sin escribir nada; T1-T4 ejecutados inline. Evidencia: suite
  632 passed; tests nuevos `tests/test_normalizacion_bd.py` (16). Fases 3 y 4
  quedan pendientes según S5.
- L3 (usuario, 2026-12-27): decisiones de fase 3 registradas: `observaciones` «mantener como está, aveces tiene dato importante.»; `idsuna` «Mantener tal como está»; `cuilautor` en `postulantes` «Dejar de escribir y conservar histórico». Implementación pendiente; no tocar fase 3 todavía.
