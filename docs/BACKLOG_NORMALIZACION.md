# Backlog: Normalización de la tabla `postulantes`

> Estado (2026-12-27): **fases 0-3 + migración implementadas** (ver
> docs/IMPLEMENTACION_NORMALIZACION.md, odd/tasks/normalizacion-bd.md y
> odd/tasks/normalizacion-fase3.md). Pendiente: Fase 4 (FKs/constraints, tras
> verificar 1-3 en producción).

Registrado: 2026-12-21 (análisis pedido por el usuario; **corregir a futuro**,
no urgente — la tabla actual funciona y el uso principal, consulta por oferta,
es directo).

---

# Backlog: Normalización de la tabla `ofertas` (51 columnas)

Registrado: 2026-12-21 (análisis sobre 42.107 ofertas).

## Entidades identificadas

| Entidad | Campos hoy | Evidencia |
|---|---|---|
| Materia (catálogo) | `areaincumbencia` + `descripcioncargo` | 552 códigos → **739 pares código+descripción**: la misma materia tiene descripciones variantes (encoding cp1252 + cambios de redacción del sistema). Ej: `/FG` con 2 variantes, `/GP` con 3 |
| Escuela | `escuela` + `domiciliodesempeno` | Merlo: 23.398 ofertas → solo ~321 combinaciones escuela+domicilio. **44 escuelas aparecen con más de un domicilio** (dato sucio o sedes anexas) |
| Operador (catálogo) | `cuilautor` | Solo 34 cuilautor distintos en toda la BD |
| Nivel/modalidad (catálogo) | `nivelmodalidad` + `descnivelmodalidad` | 11 códigos → 13 pares (variantes de descripción) |
| Oferta (núcleo) | `ige`, estado, fechas, tipooferta, jornada, turno, cupof, etc. | ✅ Queda en ofertas con FKs a los catálogos |
| Suplencia | `supl_revista`, `supl_desde/hasta`, `reemp_*` | 1:1 con la oferta → quedan en ofertas |
| Ganador | `cuil_ganador`, `nombre_ganador`, `puntaje_ganador`, `cuil_puntero`, `nombre_puntero`, `puntaje_puntero` | 1:1 con la oferta → quedan en ofertas |
| Horarios | `lunes`..`sabado` (texto libre, 5.654 variantes de lunes) | 1:1 con la oferta; normalizar a tabla `franjas` tendría bajo beneficio — opcional |

## Datos mayormente vacíos (candidatos a columna opcional / auditoría)

- `observaciones`: 73% vacío
- `idsuna`: 50% vacío
- `reemp_apeynom/cuil/motivo`: 27% vacío (las provistas)

## Propuesta (3FN), pre-requisito de limpieza

```
materias (codigo PK, descripcion_canonica)   -- requiere canonicalizar descripciones
escuelas (cue PK, domicilio_canonico, distrito)  -- requiere resolver las 44 multi-domicilio
operadores (cuil PK)
niveles (codigo PK, descripcion_canonica)
ofertas (ige PK, ... FKs a catálogos, suplencia y ganador como hoy)
```

**Pre-requisito crítico**: canonicalizar descripciones (normalizar encoding
cp1252/UTF-8 y colapsar variantes) ANTES de crear los catálogos con PK, si no
el catálogo nace sucio. Mismo plan no destructivo que postulantes: tablas
nuevas, migrar, consumidores con tests, tabla vieja como respaldo.

## Beneficios esperados

- Catálogos limpios de materias/escuelas (hoy la misma materia puede aparecer
  con 3 descripciones distintas).
- Reportes por escuela/materia sin agrupar duplicados de escritura.
- BD más chica y con integridad referencial opcional (FKs).

## Situación actual

`postulantes` (135.569 filas) mezcla 4 entidades en una sola tabla:

| Entidad | Campos hoy | Problema |
|---|---|---|
| Docente (persona) | `cuil`, `nombres`, `telefono`, `email`, `fechanacimiento`, `tienehojaruta` | Duplicados en cada postulación (un docente con N postulaciones repite sus datos N veces) |
| Situación del docente | `TieneCargoTitular`, `pun_titu`, `pun_res`, `recalificadoart` | Atributos del docente, no de la postulación |
| Postulación | `id`, `ige`, `cuil`, `idpostulacion`, `designado`, `puntaje`, `prioridad`, `estadopostulacion`, `listadoorigen`, `cupof` | ✅ Entidad correcta |
| Materia (catálogo) | `areaincumbencia`, `cargo` | Código→descripción repetido en 135 mil filas (ya existe en `ofertas`) |
| Oferta (mal ubicado) | `cuilautor` | Atributo de la oferta; ya existe en `ofertas.cuilautor` |

## Problemas de calidad de datos

- Nombres con encoding roto (`MART�N`) en filas históricas previas al fix
  cp1252 del 2026-12-21 (`f2e6184` evita nuevos casos).
- Mayúsculas inconsistentes (`Victoria Ayl�n pucheta` vs `BERELLA GISELA SOLEDAD`).
- Emails aparentemente generados (nombre@abc.gob.ar): verificar si son dato
  real o derivable.
- `fechanacimiento` con sufijo horario inconsistente (`21:00:00Z` en algunas).

## Propuesta (3FN), migración no destructiva

```
docentes (cuil PK, nombres, telefono, email, fechanacimiento, tienehojaruta,
          tiene_cargo_titular, pun_titu, pun_res, recalificadoart, actualizado_en)

postulaciones (idpostulacion PK, ige FK→ofertas, cuil FK→docentes,
               designado, puntaje, prioridad, estadopostulacion,
               listadoorigen, cupof)
```

Plan sugerido: crear las tablas nuevas, migrar datos, dejar `postulantes`
intacta como respaldo, cambiar consumidores (`save_postulantes` en
`apd_scrap/database/repositories.py`, consultas) con tests, y recién después
decidir el destino de la tabla vieja.

## Beneficios esperados

- Un solo registro por docente (integridad, sin variantes de escritura).
- PII más contenida y fácil de purgar/exportar.
- Actualización de datos del docente en un solo lugar.

---

# Plan completo de normalización (orden de realización)

Criterios: impacto (cuánto mejora integridad/reportes), beneficio (ahorro
real de trabajo), fricción (riesgo y trabajo de migración). Cada fase es
independiente, no destructiva (tablas nuevas + vistas compatibles + tests) y
con backup previo (`main.py --backup`).

## Fase 0 — Canonicalización de datos (prerequisito de todo)
- Impacto: ALTO | Beneficio: ALTO | Fricción: BAJA
- Normalizar encoding histórico (cp1252/UTF-8), colapsar variantes de
  descripción de materias y niveles, resolver 44 escuelas multi-domicilio.
- Sin esto, cualquier catálogo nace sucio. Es trabajo de datos, no de esquema.

## Fase 1 — Catálogos de ofertas (materias, escuelas, operadores, niveles)
- Impacto: ALTO | Beneficio: ALTO (reportes por escuela/materia sin duplicados
  de escritura) | Fricción: BAJA
- Crear `materias`, `escuelas`, `operadores`, `niveles` (PK canónica).
- `ofertas` CONSERVA sus columnas actuales (escritura dual: al guardar oferta
  se resuelve el FK al catálogo). Vistas compatibles para los consumidores
  actuales. Zero riesgo para `main.py --lectura` (no toca la BD).

## Fase 2 — Docentes + postulaciones (normalización de `postulantes`)
- Impacto: ALTO | Beneficio: ALTO (un registro por docente, PII contenida) |
  Fricción: MEDIA (toca el camino de escritura `save_postulantes` y varias
  consultas + tests)
- Crear `docentes` y `postulaciones` según el análisis de arriba; migrar
  datos; cambiar `save_postulantes` y consultas paginadas con tests;
  `postulantes` queda como respaldo hasta verificar un ciclo completo.

## Fase 3 — Limpieza y auditoría de columnas muertas

> Definición detallada y tareas: `odd/tasks/normalizacion-fase3.md` (T1-T6).
- Impacto: MEDIO | Beneficio: MEDIO | Fricción: BAJA
- `observaciones` (73% vacío), `idsuna` (50%): **decisión 2026-12-27: se mantienen como están** (`observaciones` a veces tiene dato importante; `idsuna` también se conserva y sigue escribiéndose).
- `cuilautor` en `postulantes` (ya está en `ofertas`): **decisión 2026-12-27: dejar de escribirlo en `postulantes` y conservar la columna histórica**; validar cobertura contra `ofertas.cuilautor` antes de evaluar eliminarla. **Implementado**: `save_postulantes` hace UPSERT sin tocar `cuilautor` (altas nuevas quedan con `NULL`; filas existentes conservan el histórico); la columna sigue en el DDL y no hay migración destructiva. Validación previa a una futura eliminación (no se ejecuta en esta fase):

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

## Fase 4 — FKs reales y constraints (cierre)
- Impacto: MEDIO | Beneficio: ALTO a largo plazo | Fricción: ALTA
- Activar `PRAGMA foreign_keys=ON`, declarar FKs reales entre postulaciones→
  ofertas→catálogos, UNIQUE ya existente en postulantes se hereda.
- Solo después de que las fases 1-3 estén verificadas en producción.

## Fuera de alcance (decidido)
- Horarios (lunes..sábado): quedan como texto 1:1 en ofertas; tabla `franjas`
  solo si algún día se necesita cruce horario fino.
- Suplencia y ganador/puntero: ya son 1:1 correctos en ofertas.

---

# Backlog: Tabla `docentes` + captura completa de campos del docente

Registrado: 2026-12-22 (pedido del usuario: "deje registrado" la separación
en tabla docente y "tomar de la api la mayor cantidad de datos del docente").
Prioridad: antes de la próxima re-ingesta histórica o de la publicación del
repo. Backup previo obligatorio.

## 1. Normalización persona/postulación

Evidencia: 154.895 filas de postulantes, 13.046 CUILs distintos — el mismo
docente aparece ~12 veces y sus datos de persona (nombre, teléfono, email,
fecha de nacimiento) están duplicados en cada fila.

- **Tabla nueva `docentes`** (PK `cuil`): `nombres`, `snombres`, `apellido`,
  `email`, `telefono`, `fechanacimiento`, `domicilio`, `localidad`,
  `distritoresidencia`, `reside`, `pdistrito`, `tienehojaruta`, `hojaruta`,
  `TieneCargoTitular`, `recalificadoart`, `art139140`, `cambiofunciones121`,
  `ddjjsalud`, `esforte`, `excedido`, `licenciamaternidad`, `certificadocarrera1`,
  `certificadocarrera2`, `perteneceatr`, + `actualizado_en`.
- **Tabla `postulantes` queda** (PK `(ige, cuil)`): `puntaje`, `pun_titu`,
  `pun_res`, `prioridad`, `orden`, `vuelta`, `designado`, `estadopostulacion`,
  `idpostulacion`, `areaincumbencia`, `cargo`, `cupof`, `listadoorigen`,
  `postulacionfechacarga`.
- `save_postulantes`: upsert en ambas (docentes por cuil con
  INSERT OR REPLACE; postulantes igual que hoy). El embudo no cambia:
  sigue leyendo `postulantes` con los mismos campos.
- Migración con backup previo: crear tabla, `INSERT ... SELECT` por cuil
  (conservar el registro más reciente por persona), ajustar
  `save_postulantes` + tests (test_database, test_winner_sync_sin_ige,
  test_reparacion_ganador).
- Ganancia de privacidad: permite publicar/anonimizar datos de persona
  por separado de las postulaciones.

## 2. Captura completa de campos del docente desde la API

El endpoint `apd.oferta.postulante` devuelve **~70 campos por doc** y hoy
`COLUMNAS_POSTULANTES` guarda solo ~18. Campos disponibles hoy NO guardados
(verificado 2026-12-22 con IGE 4109146):

`apellido`, `snombres`, `domicilio`, `localidad`, `distritoresidencia`,
`reside`, `pdistrito`, `hojaruta`, `art139140`, `cambiofunciones121`,
`ddjjsalud`, `esforte`, `excedido`, `licenciamaternidad`,
`certificadocarrera1`, `certificadocarrera2`, `perteneceatr`, `orden`,
`vuelta`, `postulacionfechacarga`, `cursodivision` (y campos de oferta ya
cubiertos por la tabla ofertas: estado, fechas, escuela, etc. — no
duplicar).

Tarea: comparar `COLUMNAS_POSTULANTES` contra los campos reales del
endpoint, ampliar el esquema y el mapeo, y repartirlos entre `docentes`
(datos de persona) y `postulantes` (datos de la postulación) según el
punto 1. Verificar que `fetch_postulantes` paginado trae todos los docs
(fix de paginación ya aplicado 2026-12-22).

## Nota sobre la ventana API

El endpoint de postulantes sigue sirviendo datos de ofertas viejas
(verificado con IGEs 381xxxx y 3.794.xxx-4.456.xxx en la reparación
U+FFFD), a diferencia de lo observado el 2026-12-21. Aprovechar para el
backfill de `docentes` en la primera pasada de captura completa.

## Secuencia de fechas de oferta (baja prioridad)

Hallazgo 2026-12-24 (usuario): la secuencia natural
`iniciooferta < finoferta < tomaposesion(real)` no siempre se cumple.

- `finoferta` (cierre) es el campo confiable y el que importa: validado
  al minuto contra la app oficial en dos casos (IGE 4445751 y 4255219).
  Es la base del criterio de renuncias penalizables (mismo año).
- `tomaposesion` NO es la presentación real del designado: es la ventana
  estimada de suplencia pre-declarada por el operador al crear la oferta
  (43.617 casos anteriores al cierre vs 43.231 mismo día o después;
  modos +0 y -1 días; horarios default 21:00/00:00; placeholders 9999).
- Anomalías de secuencia `iniciooferta >= finoferta`: solo 29 de 58.006
  ofertas (0.05%), casi todas Desierta/Anulada — republicación tardía.

Tarea (cuando toque): auditar y clasificar las anomalías de secuencia
(inicio >= cierre; y eventualmente una fuente para la toma de posesión
real, hoy inexistente en la API). No bloquea nada vigente.

### Ciclo de fechas (modelo del usuario, 2026-12-24)

Secuencia administrativa correcta: inicio de vacante (`supl_desde`) <=
inicio publicacion (`iniciooferta`) <= cierre (`finoferta`) <= toma de
posesion. Medido sobre 43.502 ofertas con las 4 fechas: ciclo completo
72,1%; eslabon 2 cumple 99,9%; eslabon 1, 89,6% (cargas tardias);
eslabon 3, 81,2% (tomaposesion estimada pre-cargada, no real). La
cadencia de renuncias penalizables usa finoferta, el eslabon confiable.

### Regla: vacante siempre con código de escuela (2026-12-24)

Regla del usuario: una vacante SIN código de escuela es un error de
publicación (sin el código no se conoce su ubicación). Verificado:
0 casos en 58.006 ofertas — la API siempre lo trae. El embudo ya aplica
comportamiento conservador ante el dato faltante (lo trata como escuela
distinta, gap mínimo). Si algún día aparece un caso real, marcarlo como
error de carga (paralelo S10 horario ilegible), no excluirlo en silencio.
