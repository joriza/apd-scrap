# Backlog: modelo techo-exclusión para materias, distritos, escuelas y horarios

**Fecha**: 2026-12-27
**Estado**: pendiente de análisis/diseño
**Prioridad**: media (cambia el modelo mental de configuración por docente)
**Relacionado**: `docs/BACKLOG_EXCLUSION_ESCUELAS.md`, docs de whitelists por docente,
`docs/BACKLOG_UNIFICACION_DATOS_DOCENTES.md` (unificación de datos en BD)

## Pedido (verbatim del usuario)

> Simplificar el comportamiento de materias a solo 2 partes, La oblea carga el techo
> de materias para ese docente, y excluye las que no quiera, aunque sea la mayoría en
> cantidad. Mismo criterio para los otros campos, como distritos. Las escuelas, aunque
> no se cargar todas las de los distritos del docente, están habilitadas por default,
> y solo se indican las que se deben excluir. Con los horarios sigue un criterio
> similar, si no se indica la exclusion (horarios ocupados) se asumen todos
> disponibles para con las ofertas. De esta forma, si no hay omision explícita, el
> sistema toma la mayor cantidad posible, para que al docente no le sea omitida
> ninguna ofera por default de sistema.

## Principio del nuevo modelo

**Techo + exclusión explícita, con default maximalista**: si el docente no excluye
explícitamente algo, el sistema lo incluye. Ninguna oferta debe perderse por defecto
del sistema; solo por exclusión explícita del docente (u omisión de datos fuente).

## Modelo actual vs. propuesto

| Campo | Hoy | Propuesto |
|---|---|---|
| Materias | Whitelists/mix de modos (`materias_modo`, `materias_excluidas`); el docente 1 usa sincronización especial | Oblea = techo completo de materias; se indican solo las excluidas (aunque sea la mayoría) |
| Distritos | Lista declarada con `activo` por distrito | Mismo criterio techo-exclusión (techo = distritos de la oblea) |
| Escuelas | No se cargan todas; exclusión por elección (`BACKLOG_EXCLUSION_ESCUELAS.md`) | Todas las del distrito habilitadas por default; se indican solo las excluidas |
| Horarios | (verificar estado actual) | Sin exclusión declarada = todos los horarios disponibles para matchear ofertas |

## Qué analizar / alcanzar en el diseño

1. **Fuente del techo**: la oblea oficial vigente define el techo de materias y
   distritos por docente (hoy mezcla de obleas 2026 provisionales y 2027 oficiales).
2. **Migración**: convertir los YAML actuales (whitelists de docentes 1 y 2,
   materias postuladas de 3 y 4) al nuevo formato techo+exclusiones sin perder
   exclusiones existentes ni comportamiento validado.
3. **Horarios**: definir cómo se declaran los horarios ocupados (granularidad:
   franja por día) y dónde impacta en el embudo de elegibilidad.
4. **Trazabilidad**: registrar en log/informe por qué se descartó cada oferta
   (techo vs. exclusión explícita vs. fuera de distrito).
5. **Compatibilidad**: qué pasa si un docente no tiene oblea cargada aún
   (techo vacío ¿ = sin ofertas o error visible?).
6. **Tests**: cada regla con su caso límite (exclusión total, sin exclusiones,
   techo vacío, exclusión de escuela inexistente en distrito).

## Decisiones registradas (2026-12-27, verbatim del usuario)

1. **El techo completo de materias es lo razonable: la oblea manda.** Las exclusiones
   quedan bajo otra clave (`materias_excluidas`), por lo que la sincronización del
   techo **nunca pisa** las exclusiones (patrón ya establecido con el docente 1:
   la oblea es techo; las exclusiones son capa de elección y no se sobreescriben).
2. **Docente sin materias autorizadas = error reportado, no silencio.** Un docente
   sin datos de materias autorizadas (al menos temporalmente, de manera manual) no
   tendrá materias elegibles por como debería funcionar el embudo. Ese estado debe
   **reportarse para corregirse**: no tiene sentido un docente cargado sin al menos
   una materia autorizada. O sea: el techo vacío no es "sin ofertas" silencioso —
   es un estado inválido visible en la corrida/informe.

## Decisión pendiente

Aprobar el diseño y definir el orden de migración por campo (sugerido:
materias → escuelas → distritos → horarios, por impacto y complejidad).
