# Plan unificado de mejoras y tareas pendientes

Fusión de `docs/ANALISIS_Y_MEJORAS.md` (plan 2025-05, casi todo ejecutado),
`docs/ESTADO_DEL_PROYECTO.md`, los `docs/BACKLOG_*.md` (2026-12) y
`docs/SESION_2026-12-27.md`, ordenada por prioridad recomendada.
Disposiciones del usuario registradas el 2026-12-27.

Leyenda de estado: ✅ hecho · 📋 backlog · ⏸ pospuesto · 🔍 aclaración pendiente.

## Bloque 0 — Cierres inmediatos

| # | Ítem | Estado |
|---|------|--------|
| 1 | Fix `output.directory` para PDFs del modo docentes | ✅ 2026-12-27 |
| 2 | `fetch_check_offer` en FakeScraper de simulación | ✅ ya estaba |
| 3 | Oblea REAL 2026 de docentes 3 y 4 | ✅ artefactos 2026/2027 cargados (commit 02aa87e) |
| 4 | `chat_id` reales de Patricia y Yanina | 📋 el usuario los pasa cuando los tenga |
| 5 | Entrega de la rama `feat/analisis-estructura-tecnica` | ✅ cerrado (mergeado en `origin/main`) |

## Bloque 1 — Seguridad

| # | Ítem | Estado |
|---|------|--------|
| 6 | Regenerar token de `@apd_informes_bot` | 📋 backlog — todavía son pruebas internas; al lanzar pruebas públicas |

## Bloque 2 — Corrida programada

| # | Ítem | Estado |
|---|------|--------|
| 7 | Persistencia y corrida diaria en GitHub Actions | 📋 backlog — en modo lectura no hay persistencia con la base de datos, como es hasta ahora |
| 8 | Entrega de informes al docente (Telegram + PDF) | ⏸ retomar luego |
| `mis.postulaciones` | Sesión del docente | ⏸ **frenado en backlog** — no implementar ni presentar como implementación hasta indicación explícita |
| 9 | CI/CD con tests en cada PR | ✅ 2026-12-27 — `.github/workflows/ci.yml`: `pytest --deselect tests/test_modular.py::test_scraper` en PRs/push a `main` (sin `schedule`), Python 3.11 y `fonts-dejavu-core` |
| 10 | VPS / alternativa gratuita | 📋 backlog |

## Bloque 3 — Características pedidas

| # | Ítem | Estado |
|---|------|--------|
| 11 | Rangos de fecha por docente | ✅ 2026-12-27 (`0aac4e5`) — vigencia contra `iniciooferta`, extremos inclusive |
| 12 | Informe de configuración + `/config` | ✅ solo por comando: cada docente que recibe informes ejecuta `/config` (`--escuchar`); `--informar-config` manual sigue disponible |
| 13 | Ingesta regular sobre unión de distritos de todos los docentes | 📋 backlog — insume mucho tiempo |
| 14 | Versión del proyecto visible en informes (PDF + copete + `--version`) | ✅ implementado (`v2.0.0` + hash corto) |
| 15 | Reintentos crecientes de la corrida completa con API caída | ✅ implementado (`0dc6287`, `494ccdd`); cierre documental en `docs/BACKLOG_VERSIONADO.md` |

## Bloque 4 — Calidad y datos

| # | Ítem | Estado |
|---|------|--------|
| 16 | Normalización de `ofertas` y `postulantes` | ✅ fases 0-2 + migración implementadas 2026-12-27; fase 3 con decisión registrada (mantener `observaciones`/`idsuna`; dejar de escribir `cuilautor` en `postulantes` y conservar histórico), pendiente implementar; fase 4 pendiente |
| 17 | Índices en base de datos | ✅ `idx_ofertas_distrito` e `idx_estado_historico_vigente` (`44b7ec0`, `cc52fd5`) |
| 18 | Cache de respuestas con TTL | 📋 backlog |
| 19 | Documentación de API con Sphinx | 📋 backlog |
| 20 | Dockerización | 📋 backlog |
| 21 | Dashboard de estadísticas (Streamlit) | 📋 backlog |

## Bloque B — Auditoría de diseño (cerrado 2026-12-27)

Hallazgos B2-B8 de `docs/DISENO_BLOQUE_B.md` cerrados en `main`:
B8 (`d2603e4`), B2 (`fac9153`), B4 (`309646b`), B5 (`b31796c`), B6 (`396add3`),
B3 (`951e858`) y B7 (`2501275`). Detalle y estado por etapa en
`docs/PLAN_ETAPAS.md`.

## Bloque 5 — Decisiones humanas

- **Monetización y capa gratuita**: borrador, decisión pendiente del usuario.
- **Exclusiones puntuales**: solo cuando el usuario las indique.
- **Obleas 2027** de docentes 3 y 4: cuando aplique el ciclo nuevo.

## Plan de ejecución por etapas (acordado 2026-12-27)

Estrategia de ramas: una rama por etapa desde `main` actualizado, commits por
unidad (~400 líneas), revisión RDD por candidato chico y merge a `main` antes
de abrir la etapa siguiente. Al cerrar cada etapa se informa lo realizado,
las verificaciones y lo que se hará en la siguiente.

| Etapa | Contenido | Rama sugerida | Estado |
|-------|-----------|---------------|--------|
| A | Datos humanos y decisiones: 4 chat_ids, 6 token, exclusiones puntuales, obleas 2027, monetización, periodicidad informe config | según aporte | ⏳ según aporte del usuario |
| B | Calidad, CI y cierres documentales: advisories de CI, primera corrida real del workflow, cierre ítem 8, docs de estado | `chore/calidad-ci` | ⏳ primera a ejecutar |
| C | Rendimiento y empaquetado: 18 cache TTL, 20 Docker, 19 Sphinx | `perf/cache-ttl`, `build/docker`, `docs/sphinx` | ⏳ pendiente |
| D | Dashboard: 21 Streamlit | `feat/dashboard` | ⏳ pendiente |
| E | Ingesta unión de distritos: 13 (`--docentes-ingesta` + dumps/`apd_remota.db`) | `feat/ingesta-union` | ⏳ requiere decisión del usuario |
| F | Normalización fase 4 (FKs reales) | `feat/normalizacion-fase4` | ⏳ bloqueada por producción |

Frenados/decididos: `mis.postulaciones` (frenado en backlog); eliminar
`postulantes.cuilautor` (tras auditoría y backup, indicación explícita); 7 y 10
decididos (homeserver systemd + CI en PRs, sin Actions schedules ni VPS).
Detalle completo del plan redefinido 2026-12-27 (orden y fundamentos) en
`docs/PLAN_ETAPAS.md`. Ejecución cancelada por el usuario hasta nueva indicación.

Decisiones humanas: monetización, exclusiones puntuales y obleas 2027.
Scheduler de Etapa 3 decidido el 2026-12-27: homeserver con timers systemd +
CI en PRs (sin migrar a GitHub Actions schedules ni VPS). Fase 3 de normalización decidida el 2026-12-27:
`observaciones` e `idsuna` se mantienen; `cuilautor` en `postulantes` deja de
escribirse y se conserva el histórico.

## Referencias

- `docs/ANALISIS_Y_MEJORAS.md` — plan original (ítems ejecutados y los `[plan]`).
- `docs/BACKLOG_*.md` — diseño y decisiones de cada ítem.
- `docs/SESION_2026-12-27.md` — cierres y pendientes de la sesión.

## Entrega de esta sesión

Rama `feat/siguientes-caracteristicas` (pusheada a origin, 2026-12-27):
- `c10f165` fix(docentes): PDFs del modo docentes bajo output.directory
- `ab2d28c` feat(bot): /config, /help y menú de comandos; id del docente en informe; chat_id duplicado
- `cc7e232` docs(odd): plan unificado, disposiciones de backlogs y cierre de sesión
- `5c0c6bf` docs(odd): registrar entrega y slice de la rama
- `1849d57` feat(database): catálogos y docentes/postulaciones normalizados con escritura dual
- `92b0812` feat(scripts): migración no destructiva de normalización de BD
- `da80fa4` docs(odd): normalización fases 0-2 implementada y aplicada
- `a947659` style(test): formato de tests de normalización

Slice acumulado: ~1.500 líneas en 8 commits sobre `origin/main`. Separar en
PR chained si se integra a main por partes.
