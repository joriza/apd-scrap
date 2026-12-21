# Backlog: Normalización de la tabla `postulantes`

Registrado: 2026-12-21 (análisis pedido por el usuario; **corregir a futuro**,
no urgente — la tabla actual funciona y el uso principal, consulta por oferta,
es directo).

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
