# Backlog: unificar los datos de los docentes en la base de datos

**Fecha**: 2026-12-27
**Estado**: pendiente de análisis/diseño
**Prioridad**: media
**Relacionado**: Fase 2 de normalización (`docentes` + `postulaciones`),
Fase 4 pendiente (`docs/BACKLOG_NORMALIZACION.md`)

## Contexto

Hoy la identidad "Docente" está repartida entre tres fuentes:

- `docentes/*.yaml` — config operativa: nombre, chat_id de Telegram, distritos,
  materias/whitelists, escuelas excluidas, rangos de fecha, puntajes de oblea.
- BD tabla `docentes` (Fase 2) — nombres, CUIL, teléfono, email, fecha nacimiento,
  puntajes, recalificación (lo que devuelve la API).
- `docs/*.md` — procedimientos (ALTA_DOCENTE_TELEGRAM.md) e historia; no son datos.

Riesgo actual: desincronización (p. ej. el chat_id vive solo en el YAML, mientras
teléfono y email se actualizan por ingesta sin que el YAML lo refleje).

## Propuesta de alcance

**A la BD** (tabla `docentes`, identidad resuelta por CUIL/DNI) — todo el bloque
descriptivo:

- CUIL/DNI, nombres y apellido (oblea oficial como fuente de verdad).
- Teléfono, email, fecha de nacimiento (API).
- Puntajes (`pun_titu`, `pun_res`) y recalificación (oblea como techo).
- **Chat_id de Telegram** (hoy huérfano en el YAML; viene del flujo de alta).

**Permanece en YAML** — solo config de operación (decisiones del operador, diff de
git como trazabilidad):

- Distritos declarados con `activo` por distrito.
- Materias + `materias_modo` (ver `docs/BACKLOG_MODELO_TECHO_EXCLUSION.md`, que
  simplifica este bloque a techo + exclusiones).
- Escuelas excluidas, rangos de fecha por docente, referencia al archivo de oblea.

**Documentación** sigue en `.md` (procedimientos, no datos).

## Qué analizar en el diseño

1. Sincronización YAML → BD al cargar docentes: qué gana cada lado cuando un campo
   difiere (oblea/BD como fuente vs. corrección manual del operador).
2. Tratamiento del chat_id: tabla propia si un docente tiene más de un chat
   (el listener puede ver varios chats).
3. Impacto en el listener y en `cargar_docentes` (`apd_scrap/docentes.py`).
4. Fase 4 (FKs/constraints) como base para que la identidad sea realmente única.

## Decisión pendiente

Aprobar el alcance y el orden: primero Fase 4 (integridad), luego integración
descriptiva, manteniendo YAML solo para operación.
