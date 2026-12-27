# Plan de trabajo por etapas — apd-scrap

Documento vivo de seguimiento del plan acordado el 2026-12-27.
Última actualización: 2026-12-27 (**plan redefinido**; ejecución cancelada por el
usuario hasta nueva indicación — este documento queda para evaluación).

## Reglas de trabajo

- Una rama por etapa o unidad temática, creada desde `main` actualizado.
- Commits por unidad de trabajo (~400 líneas), con tests y docs junto al código.
- Revisión RDD por candidato chico; merge a `main` antes de abrir la rama siguiente.
- Al cerrar cada etapa se informa: lo realizado, verificaciones y lo que sigue.
- Delegar en subagentes las tareas acotadas para preservar el contexto principal.
- Los cambios de etapa se registran en este documento y en `docs/PLAN_UNIFICADO.md`.

## Estado al corte

- `main`: al día con `origin/main` (`29b2edd`).
- Ramas de trabajo activas: ninguna.
- Ejecución del plan: **cancelada por el usuario** (2026-12-27); no avanzar
  ítems hasta nueva indicación.

## Definición vigente del plan (redefinido 2026-12-27)

Orden de ejecución recomendado y por qué:

1. **Etapa B (calidad y CI)** primero: es corta y barata, cierra cabos sueltos
   de la entrega reciente y valida el CI antes de sumar más código.
2. **Etapa C (rendimiento y empaquetado)**: valor operativo sin dependencias de
   datos humanos; el cache TTL conviene antes que el dashboard y la ingesta.
3. **Etapa D (dashboard)**: consume la BD y el pipeline ya estabilizados.
4. **Etapa E (ingesta unión de distritos)**: pesada y requiere que el usuario
   defina alcance; va después de C para aprovechar el cache TTL si aplica.
5. **Etapa F (normalización fase 4)**: destructiva, solo tras verificar las
   fases 1-3 en producción y con indicación explícita.
6. **Etapa A (datos humanos y decisiones)** no bloquea: se completa en
   paralelo cuando el usuario aporte los datos.

### Etapa A — Datos humanos y decisiones — ⏳ según aporte del usuario

| Ítem | Estado | Detalle |
|------|--------|---------|
| 4 `chat_id` reales de Patricia y Yanina | ⏳ humano | Hoy comparten el provisorio `942975546` (docente 1). |
| 6 Regenerar token de `@apd_informes_bot` | ⏳ humano | Con BotFather antes de lanzar pruebas públicas. |
| Exclusiones puntuales de escuelas/materias | ⏳ humano | Solo cuando el usuario las indique (el mecanismo `escuelas_excluidas`/materias ya existe). |
| Obleas 2027 de docentes 3 y 4 | ⏳ humano | Cuando aplique el ciclo nuevo (artefactos 2026/2027 ya cargados). |
| Monetización y capa gratuita | ⏳ decisión | Borrador en `docs/BACKLOG_MONETIZACION.md` (no vinculante). |
| Periodicidad del informe de configuración | ⏳ decisión | Hoy solo a pedido (`/config`, `--informar-config`). |

### Etapa B — Calidad, CI y cierres documentales — ⏳ PENDIENTE (primera a ejecutar)

| Ítem | Estado | Detalle |
|------|--------|---------|
| B1 Advisories del review de CI | ⏳ | R2-001: redacción del doc sobre «PRs a `main`» vs `pull_request` sin `branches`; R3-001: validar el `--deselect` por AST en `tests/test_ci_workflow.py` en vez de búsqueda de texto. Informativos, no reabren la revisión. |
| B2 Validar primera corrida real del CI en GitHub Actions | ⏳ | Confirmar que `.github/workflows/ci.yml` corre verde en un PR/push real (entorno ubuntu limpio) y dejar evidencia. |
| B3 Auditar y cerrar ítem 8 (informes docente Telegram + PDF) | ⏳ | Ya implementado en Fase 2 (`--docentes`, PDF por docente, Telegram); documentar cobertura y separar lo que dependa de `chat_id` reales (Etapa A). |
| B4 Actualizar docs de estado desactualizados | ⏳ | `docs/ESTADO_DEL_PROYECTO.md`, `docs/ARCHIVO_RAIZ.md` y referencias al plan redefinido. |

Rama sugerida: `chore/calidad-ci`.

### Etapa C — Rendimiento y empaquetado — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 18 Cache de respuestas con TTL | ⏳ | Backlog en `docs/ANALISIS_Y_MEJORAS.md` §15. Rama `perf/cache-ttl`. |
| 20 Dockerización | ⏳ | `Dockerfile` + `docker-compose.yml` (backlog §14). Rama `build/docker`. |
| 19 Documentación de API con Sphinx | ⏳ | Backlog §13. Rama `docs/sphinx`. |

### Etapa D — Dashboard de estadísticas — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 21 Dashboard Streamlit | ⏳ | Backlog §16 de `docs/ANALISIS_Y_MEJORAS.md`; el más pesado de los extras. Rama `feat/dashboard`. |

### Etapa E — Ingesta sobre unión de distritos — ⏳ REQUIERE DECISIÓN DEL USUARIO

| Ítem | Estado | Detalle |
|------|--------|---------|
| 13 Ingesta regular sobre unión de distritos de todos los docentes | ⏳ análisis | Diseño en `docs/BACKLOG_INGESTA_UNION_DISTRITOS.md`. Decisiones abiertas: alcance (completo con cadena de dumps y `apd_remota.db` —recomendado— vs solo `--docentes-ingesta`) y momento. Rama `feat/ingesta-union`. |

### Etapa F — Normalización fase 4 (FKs reales) — ⏳ BLOQUEADA POR PRODUCCIÓN

| Ítem | Estado | Detalle |
|------|--------|---------|
| 16 Normalización fase 4 (FKs/constraints) | ⏳ después de producción | Solo tras verificar fases 1-3 en producción. Migración destructiva con backup previo y auditoría SQL; requiere indicación explícita. Rama `feat/normalizacion-fase4`. |

### Frenados / decididos (no ejecutar sin indicación explícita)

| Ítem | Estado | Detalle |
|------|--------|---------|
| `mis.postulaciones` con sesión del docente | ⏸ **frenado en backlog** | NO implementar ni presentar como implementación hasta indicación explícita (ref. `odd/tasks/multi-docente-fase2.md` T7.3/L13). |
| Eliminar `postulantes.cuilautor` | ⏸ futuro | Solo tras validar cobertura con la consulta de auditoría (`docs/IMPLEMENTACION_NORMALIZACION.md`) y con backup; requiere indicación explícita. |
| 7 Persistencia y corrida diaria en GitHub Actions | ✅ decidido | No migrar: scheduler systemd del homeserver + modo lectura actual. |
| 10 VPS / alternativa gratuita | ✅ decidido | Mantener homeserver con timers systemd; sin VPS. |
| Scheduler Etapa 3 (ítems 7 y 10) | ✅ decidido | Homeserver con timers systemd + CI de tests en PRs (ítem 9 hecho). |

## Histórico de etapas cerradas

| Etapa / ítem | Estado | Evidencia |
|--------------|--------|-----------|
| Etapa 0 — cierre rama anterior y facetas | ✅ | Fix facetas S2 `1516fdd`; verificador ejecutado. |
| Etapa 1 — ítem 3 (obleas reales 2026 docentes 3/4) | ✅ | Artefactos 2026/2027 en `d1a2918`. |
| Etapa 2 — ítems 17 (índices) y 15 (reintentos) | ✅ | `44b7ec0`, `cc52fd5`; cierre documental en `docs/BACKLOG_VERSIONADO.md`. |
| Etapa 2 — Bloque B (B2–B8) | ✅ | `fac9153`, `309646b`, `b31796c`, `396add3`, `951e858`, `2501275`, `d2603e4` y docs; suite 748 passed al cierre. |
| Etapa 2 — ítem 16 fase 3 normalización | ✅ | `93ad144`: UPSERT de `postulantes` conserva histórico de `cuilautor`, sin DROP; `observaciones`/`idsuna` intactas; auditoría SQL documentada. Spec `odd/tasks/normalizacion-fase3.md`. |
| Etapa 3 — ítem 9 CI en PRs | ✅ | `84e6179` + `37688eb` (aislamiento del test listener del `.env`); workflow `.github/workflows/ci.yml`; suite limpia 757 passed. Spec `odd/tasks/ci-pr.md`. |
| Etapa 4 — ítem 11 rangos de fecha por docente | ✅ | `0aac4e5` (rama `feat/rangos-fecha`): campo `rangos`, vigencia contra `iniciooferta`, extremos inclusive, filtro por docente y visibilidad en informe de configuración. Spec `odd/tasks/rangos-fecha.md`. |
| Etapa 4 — ítem 12 informe de configuración | ✅ | Solo por comando (`/config`, `--informar-config`). |
| Etapa 4 — ítem 14 versión visible | ✅ | `v2.0.0` + hash corto (PDF, copete, `--version`). |

## Decisiones registradas

- **Scheduler**: homeserver con timers systemd + CI en PRs; sin Actions schedules ni VPS.
- **Normalización fase 3**: `observaciones` e `idsuna` se mantienen; `cuilautor` en `postulantes` deja de escribirse y se conserva el histórico; destino final: eliminar con migración y backup tras auditoría.
- **Reporte programado multi-docente**: seguir con `-d merlo` y chat único mientras no estén los `chat_id` reales.
- **Rangos de fecha**: comparar contra `iniciooferta`; ambos extremos inclusive.
- **`mis.postulaciones`**: frenado en backlog.

## Decisiones humanas pendientes

- `chat_id` reales de Patricia y Yanina (Etapa A).
- Regenerar token del bot (Etapa A).
- Monetización y capa gratuita (Etapa A).
- Alcance y momento del ítem 13 (Etapa E).
- Exclusiones puntuales de escuelas (Etapa A).
- Obleas 2027 cuando aplique el ciclo nuevo (Etapa A).

## Próximos pasos inmediatos

1. **Ejecución cancelada**: no iniciar ninguna etapa hasta indicación del usuario.
2. Al reanudar: arrancar por **Etapa B** (calidad y CI), luego **Etapa C**.
3. **Etapa E (ítem 13)** requiere decisión de alcance del usuario antes de implementar.
4. **Etapa F** y la eliminación de `postulantes.cuilautor` requieren indicación explícita.

## Referencias

- `docs/PLAN_UNIFICADO.md` — fusión original de mejoras y pendientes con disposiciones.
- `docs/DISENO_BLOQUE_B.md` — detalle de B2-B8.
- `docs/BACKLOG_*.md` — diseño de cada ítem de backlog.
- `odd/tasks/*.md` — specs y evidencia de cada feature.
- `docs/SESION_2026-12-27.md` — cierre de sesión y decisiones previas.
