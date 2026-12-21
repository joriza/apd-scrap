# Backlog: Normalización de la tabla `postulantes`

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
