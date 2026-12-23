# multi-docente-fase2

Plan de tareas de Fase 2 derivado de docs/ANALISIS_MULTIDOCENTE_FASE2.md
(decisiones confirmadas por el usuario en 3 rondas). Pendiente de
aprobación: NO implementar hasta que el usuario apruebe el plan.

## Specs

- S1: PK de docente = ID interno (slug del archivo) + `prioridad` opcional (1 = más importante, orden ascendente) para el armado de informes PDF; `cuil` opcional, excluido de logs.
- S2: Política de coords: Merlo obligatorio progresivo; escuela sin coords → proxy de hueco 30 min (ya implementado; solo documentar/pulir aviso).
- S3: Ingesta multi-distrito: unión a demanda en recipiente temporario; bloques paginados aleatorios 5000 ± 10 % (si la API rechaza: techo real − 20 % aleatorio); rate limiter entre bloques; informes al final desde el recipiente; log de tamaño del recipiente por corrida (revisión periódica empírica). ige duplicado: solo warning, sin política de deduplicación.
- S4: Persistencia BD por lista explícita `persistencia_distritos` (hoy ["MERLO"]); distritos fuera de la lista = lectura efímera sin BD.
- S5: Distritos por docente: lista de objetos {codigo, activo} (formato string sigue válido); cadencia anual, máx. 3; distrito inactivo = invisible.
- S6: Materias por docente con cadencia manual anual: lista `materias` + `materias_modo: incluir|excluir` (vacío = todas); exclusión ANTES de la combinación/embudo; la materia excluida no aparece en el reporte.
- S7: Copete post-filtro por docente; latido diferenciado «sin ofertas de tus materias» cuando la API trajo ofertas pero ninguna de las materias declaradas del docente.
- S8: Todo lo anterior sin cambios funcionales para el modo lectura single-docente actual (retrocompatibilidad diferencial).

## Tasks

- T1 (S1): campo id (slug) + prioridad en docentes.py y orden de informes. commit:
- T2 (S5): distritos lista de objetos {codigo, activo} + unión solo de activos. commit:
- T3 (S6): materias + materias_modo (incluir/excluir) y exclusión pre-embudo por docente. commit:
- T4 (S3): ingesta a demanda: paginación aleatoria + rate limiter entre distritos/bloques + log de tamaño del recipiente. commit:
- T5 (S7): copete post-filtro + latido diferenciado «sin ofertas de tus materias». commit:
- T6 (S4): persistencia_distritos en config (BD solo para la lista). commit:
- T7 (S2+S8): verificación diferencial single-docente + docs de Fase 2. commit:

## Log

- L1: Análisis en docs/ANALISIS_MULTIDOCENTE_FASE2.md cerrado tras 3 rondas de zonas grises (usuario 2026-12-23). Plan presentado para aprobación.
