# Plan de trabajo por etapas — apd-scrap

Documento vivo de seguimiento del plan acordado el 2026-12-27.
Última actualización: 2026-12-27 (ítem 11 cerrado; pausa).

## Reglas de trabajo

- Una rama por etapa o unidad temática, creada desde `main` actualizado.
- Commits por unidad de trabajo (~400 líneas), con tests y docs junto al código.
- Revisión RDD por candidato chico; merge a `main` antes de abrir la rama siguiente.
- Al cerrar cada etapa se informa: lo realizado, verificaciones y lo que sigue.
- Delegar en subagentes las tareas acotadas para preservar el contexto principal.
- Los cambios de etapa se registran en este documento y en `docs/PLAN_UNIFICADO.md`.

## Estado al corte

- `main`: al día con `origin/main` (`0aac4e5`).
- Ramas de trabajo activas: ninguna.
- Plan de implementación: Etapas 2 y 3 cerradas; `mis.postulaciones` queda en backlog **frenado** (no implementar ni presentar como implementación hasta indicación explícita).

## Etapas

### Etapa 0 — Cierre y orden de la rama anterior — ✅ COMPLETA

- `main` quedó alineado con `origin/main`; sin ramas divergentes.
- Verificador de `api-zero-consistency` ejecutado: halló S2 incompleto en facetas.
- Corregido en `1516fdd`: `_parse_faceta` valida `response.numFound`/`response.docs`
  con `_validar_respuesta_solr(data, rows=0)`; 3 tests S2 nuevos.
- Suite sin test de red: 689 passed. Mergeado a `main` y pusheado.

### Etapa 1 — Seguridad y contacto — 🟡 PENDIENTE DE DATOS HUMANOS

| Ítem | Estado | Detalle |
|------|--------|---------|
| 3 Oblea real 2026 de docentes 3 y 4 | ✅ | Artefactos 2026/2027 cargados (`patricia-soliz-2026.json`, `yanina-duran-2026.json`, etc.); ítem cerrado en `d1a2918`. |
| 4 `chat_id` reales de Patricia y Yanina | ⏳ humano | Hoy comparten el provisorio `942975546` con el docente 1. El usuario los pasa cuando los tenga. |
| 6 Regenerar token de `@apd_informes_bot` | ⏳ humano | Hacerlo con BotFather antes de lanzar pruebas públicas. |

### Etapa 2 — Datos, rendimiento y diseño — ✅ COMPLETA (con pendientes humanos)

| Ítem | Estado | Detalle |
|------|--------|---------|
| 17 Índices de base de datos | ✅ | `idx_ofertas_distrito` y parcial `idx_estado_historico_vigente`; tests de plan. Commits `44b7ec0`, `cc52fd5`; en `main`. |
| 15 Reintentos crecientes de corrida completa | ✅ | Ya implementado en `main` (`0dc6287`, `494ccdd`); cierre documental en `docs/BACKLOG_VERSIONADO.md`. |
| B8 Sesión `check_offer` y contrato `fetch_postulantes` | ✅ | `close()` cierra `_check_offer_session`; docstring fail-soft; 3 tests. Commits `d2603e4`, `da7111a`; en `main`. |
| B2 Horarios ocupados en 3 módulos | ✅ | Módulo único `apd_scrap/horarios.py`; `_ocupacion_docente` y `_horarios_ocupados_texto` adaptados; ahora se conserva `{"lunes": ["08:00-12:00"]}`. Commits `fac9153`, `4469f7e`; suite 708 passed. |
| B4 Duplicación de flujos del pipeline y salida inconsistente | ✅ | Reintentos compartidos en `pipeline_core._correr_con_reintentos`, PDF bajo `output.directory` con `_ruta_pdf_salida`, y `--enviar` validado a `--lectura`/`--docentes`. Commits `309646b`, `92fa8dd`; suite 713 passed. |
| B5 Suite sin `conftest.py` y acoplada a internals | ✅ | `tests/conftest.py` con `aislar_cwd` y `notificador_fake`; autouse deduplicado y piloto de `notificador_factory` en `test_lectura_docentes.py`. Commits `b31796c`, `5c7ae51`; suite 713 passed. |
| B6 `Config` sin esquema único de claves | ✅ | 4 claves en `DEFAULT_CONFIG` y `validate()`; `ConfigError` ahora hereda de `APDScrapError`. Commits `396add3`, `28a7b3f`; suite 727 passed. |
| B3 Acoplamiento de dominio a datos, entorno y estado global | ✅ | Módulo hoja `apd_scrap/dominio.py` (`ASIGNATURAS_AUTORIZADAS`, `clave_escuela`), re-export en `schema.py`, delegación en `embudo`/`traslados` y `ARCHIVO_COORDS` anclado al repo. Commits `951e858`, `25998f3`; suite 740 passed. |
| B7 Restos de bajo impacto en repositorios y exportador | ✅ | `TABLAS_VALIDAS`/`iges` muertos eliminados, helper único de fallback DDL, espacio libre sobre volumen de salida, hojas unificadas y `except Exception` en formatters. Commits `2501275`, `c5b240d`; suite 748 passed. |
| 16 Normalización fase 3 (columnas muertas) | ✅ | Implementada (`93ad144`): `observaciones`/`idsuna` intactas; `save_postulantes` usa UPSERT y deja de escribir `cuilautor` en `postulantes` conservando el histórico; sin `DROP`; auditoría SQL documentada en `docs/IMPLEMENTACION_NORMALIZACION.md`. Spec y evidencia en `odd/tasks/normalizacion-fase3.md`. |
| 16 Normalización fase 4 (FKs reales) | ⏳ después de producción | Solo tras verificar fases 1-3 en producción. |

### Etapa 3 — Automatización y entrega — ✅ COMPLETA

| Ítem | Estado | Detalle |
|------|--------|---------|
| 9 CI con tests en cada PR | ✅ | Workflow `.github/workflows/ci.yml` (PRs a `main` + `push` a `main` + `workflow_dispatch`, sin `schedule`); ejecuta `pytest --deselect tests/test_modular.py::test_scraper` con Python 3.11 y `fonts-dejavu-core`; tests en `tests/test_ci_workflow.py`. Evidencia en `odd/tasks/ci-pr.md`. |
| 7 Persistencia y corrida diaria en GitHub Actions | ✅ decidido | Decisión 2026-12-27: no migrar corridas a Actions; mantener scheduler systemd del homeserver y modo lectura actual. |
| 10 VPS / alternativa gratuita | ✅ decidido | Decisión 2026-12-27: mantener homeserver con timers systemd; no se migra a VPS ni a otra alternativa gratuita. |

### Etapa 4 — Características pedidas — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 8 Entrega de informes al docente (Telegram + PDF) | ⏳ | Retomar. |
| 11 Rangos de fecha por docente | ✅ | `0aac4e5`: campo `rangos` validado en loader v2, vigencia contra `iniciooferta` con ambos extremos inclusive, filtro por docente en embudo/informe/escalafón, visibilidad en informe de configuración. Spec y evidencia en `odd/tasks/rangos-fecha.md`. |
| `mis.postulaciones` con sesión del docente | ⏸ frenado en backlog | Decisión 2026-12-27: queda en backlog **frenado**; NO implementar ni presentar como implementación hasta indicación explícita del usuario. Ref. `odd/tasks/multi-docente-fase2.md` (T7.3, L13). |
| 13 Ingesta regular sobre unión de distritos | ⏳ | Backlog; es la más pesada. |

### Etapa 5 — Calidad y extras — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 18 Cache de respuestas con TTL | ⏳ | Backlog. |
| 19 Documentación de API con Sphinx | ⏳ | Backlog. |
| 20 Dockerización | ⏳ | Backlog. |
| 21 Dashboard Streamlit | ⏳ | Backlog. |

## Observaciones operativas pendientes

- **Envío multi-docente al docente 2** (chat `1239394691`): verificado que el bot tiene acceso (`getChat` OK). Decisión 2026-12-27: mantener por ahora el reporte programado con `-d merlo` y chat único `942975546` (JORIZA) mientras no estén los `chat_id` reales; el docente 2 no recibe el reporte diario todavía.

## Decisiones registradas (fase 3 normalización, 2026-12-27)

- **Cuándo implementar la fase 3**: dejarla definida y esperar; no se implementa ahora.
- **Destino final de `postulantes.cuilautor`**: tras validar cobertura contra `ofertas.cuilautor`, eliminar la columna con migración y backup.
- **Reporte programado multi-docente**: seguir con `-d merlo` y chat único mientras no estén los `chat_id` reales.
- **Scheduler Etapa 3 (ítems 7 y 10)**: mantener homeserver con timers systemd + CI de tests en PRs; no migrar a GitHub Actions schedules ni VPS.


- `observaciones`: **mantener como está** (usuario: «mantener como está, aveces tiene dato importante»).
- `idsuna`: **mantener tal como está**.
- `cuilautor` en `postulantes`: **dejar de escribir y conservar histórico**; validar cobertura contra `ofertas.cuilautor` antes de evaluar eliminarla.

## Decisiones humanas pendientes

- `chat_id` reales de Patricia y Yanina (Etapa 1).
- Regenerar token del bot (Etapa 1).
- Monetización y capa gratuita.
- Exclusiones puntuales de escuelas.
- Obleas 2027 cuando aplique el ciclo nuevo.

## Próximos pasos inmediatos

1. **Ítem 11 (rangos de fecha por docente)**: en curso; decisiones 2026-12-27: comparar contra la fecha de inicio de la oferta y ambos extremos inclusive.
2. **`mis.postulaciones`**: frenado en backlog; no implementar ni presentar como implementación hasta indicación explícita.
3. **Ítem 13 (ingesta unión de distritos)**: en backlog; el usuario debe analizarlo antes de implementarlo.
4. **Futuro**: eliminación de `postulantes.cuilautor` con migración y backup tras la auditoría SQL (requiere indicación explícita).
5. Pendientes abiertos: `chat_id` reales de Patricia y Yanina y regenerar token del bot.

## Referencias

- `docs/PLAN_UNIFICADO.md` — fusión original de mejoras y pendientes con disposiciones.
- `odd/tasks/normalizacion-fase3.md` — definición detallada de la fase 3 de normalización (T1-T6).
- `docs/DISENO_BLOQUE_B.md` — detalle de B2-B8.
- `docs/BACKLOG_*.md` — diseño de cada ítem de backlog.
- `odd/tasks/*.md` — specs y evidencia de cada feature.
- `docs/SESION_2026-12-27.md` — cierre de sesión y decisiones previas.
