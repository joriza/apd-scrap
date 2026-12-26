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
| 3 | Oblea REAL 2026 de docentes 3 y 4 | ⏸ pospuesto hasta ventana del endpoint |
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
| 9 | CI/CD con tests en cada PR | 📋 backlog |
| 10 | VPS / alternativa gratuita | 📋 backlog |

## Bloque 3 — Características pedidas

| # | Ítem | Estado |
|---|------|--------|
| 11 | Rangos de fecha por docente | 📋 backlog — por ahora es elección manual según las pruebas |
| 12 | Informe de configuración + `/config` | ✅ solo por comando: cada docente que recibe informes ejecuta `/config` (`--escuchar`); `--informar-config` manual sigue disponible |
| 13 | Ingesta regular sobre unión de distritos de todos los docentes | 📋 backlog — insume mucho tiempo |
| 14 | Versión del proyecto visible en informes (PDF + copete + `--version`) | ✅ implementado (`v2.0.0` + hash corto) |
| 15 | Reintentos crecientes de la corrida completa con API caída | 📋 backlog |

## Bloque 4 — Calidad y datos

| # | Ítem | Estado |
|---|------|--------|
| 16 | Normalización de `ofertas` y `postulantes` | ✅ fases 0-2 + migración implementadas 2026-12-27 (fases 3-4 pendientes) |
| 17 | Índices en base de datos | 📋 backlog |
| 18 | Cache de respuestas con TTL | 📋 backlog |
| 19 | Documentación de API con Sphinx | 📋 backlog |
| 20 | Dockerización | 📋 backlog |
| 21 | Dashboard de estadísticas (Streamlit) | 📋 backlog |

## Bloque 5 — Decisiones humanas

- **Monetización y capa gratuita**: borrador, decisión pendiente del usuario.
- **Exclusiones puntuales**: solo cuando el usuario las indique.
- **Obleas 2027** de docentes 3 y 4: cuando aplique el ciclo nuevo.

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
