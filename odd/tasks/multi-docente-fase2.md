# multi-docente-fase2

Plan de tareas de Fase 2 derivado de docs/ANALISIS_MULTIDOCENTE_FASE2.md
(decisiones confirmadas por el usuario en 3 rondas). Pendiente de
aprobación: NO implementar hasta que el usuario apruebe el plan.

## Specs

- S1: Identidad de docente: `cuil` opcional (id natural de persona; obligatorio recién al automatizar ingesta de incumbencias; sin él, materias se cargan manualmente), id interno = slug del archivo, `prioridad` opcional (1 = más importante, ascendente) para el orden de informes. Cuil excluido de logs.
- S2: Política de coords: Merlo obligatorio progresivo; escuela sin coords → proxy de hueco 30 min (ya implementado; solo documentar/pulir aviso).
- S3: Ingesta multi-distrito: unión a demanda en recipiente temporario; bloques paginados aleatorios 5000 ± 10 % (si la API rechaza: techo real − 20 % aleatorio); rate limiter entre bloques; log de tamaño del recipiente por corrida. ige duplicado: solo warning, sin política de deduplicación.
- S10: Embudo simplificado: solo solapes (horarios ocupados + empalme entre escuelas distintas, gap < 30 min sin config adicional); capa de traslados haversine DESACTIVADA por config (módulo/coords/tests conservados para reactivación futura).
- S4: Persistencia BD por lista explícita `persistencia_distritos` (hoy ["MERLO"]); distritos fuera de la lista = lectura efímera sin BD.
- S5: Distritos por docente: lista de objetos {codigo, activo} (formato string sigue válido); cadencia anual, máx. 3; distrito inactivo = invisible.
- S6: Materias por docente con cadencia manual anual: lista `materias` + `materias_modo: incluir|excluir` (vacío = todas); exclusión ANTES de la combinación/embudo; la materia excluida no aparece en el reporte.
- S7: Copete post-filtro por docente; latido diferenciado «sin ofertas de tus materias».
- S9 (stateful, equipo principal = home server): modo con BD como recipiente — corrida re-lee el set completo de Publicadas de los distritos activos (patrón detectar_cambios: nuevos + cambios de estado por ige), guarda en la tabla ofertas, y arma los informes desde la tabla enriqueciendo con tabla postulantes (cantidad de postulantes, puesto del docente, sin postulantes → oportunidad de postularse), indicando «datos al <fecha>». GitHub Actions queda como respaldo stateless (mismo núcleo compartido: embudo/traslados/informes puros).
- S8: Todo lo anterior sin cambios funcionales para el modo lectura single-docente actual (retrocompatibilidad diferencial).

## Tasks

- T1 (S1): campo id (slug) + prioridad en docentes.py y orden de informes. commit:
- T2 (S5): distritos lista de objetos {codigo, activo} + unión solo de activos. commit:
- T3 (S6): materias + materias_modo (incluir/excluir) y exclusión pre-embudo por docente. commit:
- T4 (S3+S10): ingesta a demanda (paginación aleatoria + rate limiter + log de recipiente) Y simplificación del embudo con traslados off por config. commit:
- T5 (S7): copete post-filtro + latido diferenciado «sin ofertas de tus materias». commit:
- T6 (S4): persistencia_distritos en config (BD solo para la lista). commit:
- T7 (S2+S8): verificación diferencial single-docente + docs de Fase 2. commit:
- T8 (S9): modo stateful en home server: ingesta completa a BD + informes desde tabla + enriquecimiento postulantes (con fecha de datos). commit:
- T9 (investigación, usuario+asistente): encontrar el endpoint del universo completo de ofertas (DevTools sobre la app web; sin automatizar hasta validar). Sin commit de código.

## Log

- L1: Análisis en docs/ANALISIS_MULTIDOCENTE_FASE2.md cerrado tras 3 rondas de zonas grises (usuario 2026-12-23). Plan presentado para aprobación.
- L2 (usuario, 2026-12-23, 5ª ronda): arquitectura definida — home server stateful principal (recipiente alimenta la tabla ofertas; re-lectura completa por corrida porque el ige cambia de estado), Actions stateless de respaldo; cuil opcional con limitaciones aceptadas; flujo real: cierre 7:30-10:00, reportes fin de día, ofertas válidas con ≥12 hs de publicación.
- L3 (usuario, 2026-12-24): análisis del plan (15 hallazgos) resuelto en la 7ª ronda del doc de Fase 2; inventario de 11 endpoints verificados (Solr ofertas, check/offer por lote, oblea PID de puntajes por incumbencia+rama, mis.postulaciones por CUIL, bono residencia pun_res=5 en postulantes); hipótesis de carga masiva descartada; hipótesis de anulación/recarga confirmada. Solo documentación: ninguna tarea iniciada. Al arrancar Fase 2, revisar "Próximos pasos documentados (NO ejecutados)" en el doc y reconciliar este ODD (la re-lectura completa de L2 puede afinarse con check/offer).
