# Plan de trabajo por etapas — apd-scrap

Documento vivo de seguimiento del plan acordado el 2026-12-27.
Última actualización: 2026-12-27 (Etapa 2 cerrada; plan PAUSADO antes de Etapa 3).

## Reglas de trabajo

- Una rama por etapa o unidad temática, creada desde `main` actualizado.
- Commits por unidad de trabajo (~400 líneas), con tests y docs junto al código.
- Revisión RDD por candidato chico; merge a `main` antes de abrir la rama siguiente.
- Al cerrar cada etapa se informa: lo realizado, verificaciones y lo que sigue.
- Delegar en subagentes las tareas acotadas para preservar el contexto principal.
- Los cambios de etapa se registran en este documento y en `docs/PLAN_UNIFICADO.md`.

## Estado al corte

- `main`: al día con `origin/main` (`c5b240d`; B7 en `2501275` y `c5b240d`).
- Ramas de trabajo activas: ninguna.
- Plan de implementación: **Etapa 2 cerrada; PAUSADO antes de iniciar Etapa 3** por indicación del usuario.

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
| 16 Normalización fase 3 (columnas muertas) | 📋 definida, pendiente implementar | Spec detallada en `odd/tasks/normalizacion-fase3.md` (T1-T6): `observaciones` e `idsuna` se mantienen (test de regresión); `cuilautor` en `postulantes` deja de escribirse en altas nuevas y el histórico se conserva vía UPSERT sin tocar la columna; sin migración destructiva. |
| 16 Normalización fase 4 (FKs reales) | ⏳ después de producción | Solo tras verificar fases 1-3 en producción. |

### Etapa 3 — Automatización y entrega — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 9 CI con tests en cada PR | ⏳ | Backlog. |
| 7 Persistencia y corrida diaria en GitHub Actions | ⏳ | Backlog; disposición actual: modo lectura sin persistencia de BD. |
| 10 VPS / alternativa gratuita | ⏳ decisión humana | Decidir scheduler y proveedor. |

### Etapa 4 — Características pedidas — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 8 Entrega de informes al docente (Telegram + PDF) | ⏳ | Retomar. |
| 11 Rangos de fecha por docente | ⏳ | Backlog; hoy elección manual. |
| `mis.postulaciones` con sesión del docente | ⏳ | Pendiente en `odd/tasks/multi-docente-fase2.md` (T7.3). |
| 13 Ingesta regular sobre unión de distritos | ⏳ | Backlog; es la más pesada. |

### Etapa 5 — Calidad y extras — ⏳ PENDIENTE

| Ítem | Estado | Detalle |
|------|--------|---------|
| 18 Cache de respuestas con TTL | ⏳ | Backlog. |
| 19 Documentación de API con Sphinx | ⏳ | Backlog. |
| 20 Dockerización | ⏳ | Backlog. |
| 21 Dashboard Streamlit | ⏳ | Backlog. |

## Observaciones operativas pendientes

- **Verificar envío multi-docente al docente 2** (chat `1239394691`): el bot tiene acceso al chat (`getChat` OK), pero el último envío al docente 2 es del 24/12; el informe manual y el timer del homeserver usan `-d merlo` con el chat único `942975546` (JORIZA), no `--docentes`. Pendiente confirmar si el reporte programado debe cubrir a los cuatro docentes o si se envía aparte.

## Decisiones registradas (fase 3 normalización, 2026-12-27)

- `observaciones`: **mantener como está** (usuario: «mantener como está, aveces tiene dato importante»).
- `idsuna`: **mantener tal como está**.
- `cuilautor` en `postulantes`: **dejar de escribir y conservar histórico**; validar cobertura contra `ofertas.cuilautor` antes de evaluar eliminarla.

## Decisiones humanas pendientes

- `chat_id` reales de Patricia y Yanina (Etapa 1).
- Regenerar token del bot (Etapa 1).
- Scheduler: GitHub Actions vs VPS (Etapa 3).
- Monetización y capa gratuita.
- Exclusiones puntuales de escuelas.
- Obleas 2027 cuando aplique el ciclo nuevo.

## Próximos pasos inmediatos

1. **Pausa vigente**: no iniciar la Etapa 3 hasta indicación del usuario.
2. Cuando se reanude: arrancar Etapa 3 por el ítem 9 (CI con tests en cada PR), luego ítem 7 (Actions) y ítem 10 (decisión VPS/alternativa).
3. Pendientes abiertos: `chat_id` reales, regenerar token del bot, verificación del envío multi-docente al docente 2 y la implementación de la fase 3 de normalización con las decisiones registradas.

## Referencias

- `docs/PLAN_UNIFICADO.md` — fusión original de mejoras y pendientes con disposiciones.
- `odd/tasks/normalizacion-fase3.md` — definición detallada de la fase 3 de normalización (T1-T6).
- `docs/DISENO_BLOQUE_B.md` — detalle de B2-B8.
- `docs/BACKLOG_*.md` — diseño de cada ítem de backlog.
- `odd/tasks/*.md` — specs y evidencia de cada feature.
- `docs/SESION_2026-12-27.md` — cierre de sesión y decisiones previas.
