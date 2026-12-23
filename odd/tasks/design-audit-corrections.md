# design-audit-corrections

Correcciones derivadas de la auditoría de diseño (SOLID/GRASP, acoplamiento, errores, consistencia) del 2026-12-23. Implementación por etapas con pausa entre etapas.

## Specs

- S1: H2 — La capa de scraping distingue sin ambigüedad "error" (excepción) de "vacío" (retorno); una corrida incremental sin ofertas nuevas no se reporta como fallo (código 0).
- S2: H1 — La detección de cambios de estado y el congelado de postulantes viven en `OfertaRepository`; el pipeline no escribe SQL de dominio.
- S3: H4 — `ExcelExporter` y el pipeline dependen de los repositorios (o `DatabaseLike`), no de la fachada duplicada de `DatabaseConnection`.
- S4: H3 — Lógica de notificación Telegram centralizada en un único componente (una sola lectura de credenciales, mensajes y retornos consistentes).
- S5: H5 — `lectura.reintentos_corrida_min` se carga desde `Config`; el pipeline recibe los valores inyectados y no lee `config.yaml` directamente.
- S6: H6 — `fetch_postulantes` reutiliza sesión HTTP (cerrada en `close()`), con rate limiting; sin `Session` por llamada.
- S7: H8 — Código muerto eliminado (`APIResponse`); artefactos/logs de raíz excluidos vía `.gitignore` + documentación; estado de scripts raíz documentado.
- S8: H7 y H9 — Solo se documentan (no implementan) salvo decisión contraria del usuario.

## Tasks

- T1 (S1): etapa H2 — scraper/pipeline error vs vacío. commit:feat
- T2 (S2): etapa H1 — mover detección/congelado a repositorio. commit:refactor
- T3 (S3): etapa H4 — dependencias por repositorios. commit:refactor
- T4 (S4): etapa H3 — Notifier. commit:refactor
- T5 (S5): etapa H5 — config de reintentos en Config. commit:refactor
- T6 (S6): etapa H6 — sesión reutilizada en fetch_postulantes. commit:fix
- T7 (S7): etapa H8 — limpieza de muertos y raíz. commit:chore

## Log

- L1 (usuario, verbatim): «Auditá el diseño de software (principios SOLID/GRASP, arquitectura y acoplamiento, manejo de errores, testabilidad, consistencia). Entregá hallazgos ordenados por impacto con evidencia y, para cada uno, indicá si conviene implementarlo, descartarlo con justificación o solo documentarlo — igual que las rondas DRY anteriores. Sin tocar código hasta que confirme etapas.»
- L2 (usuario): «implemente plan de correciones, pause en cada etapa e indique lo realizado en esa etapa y lo que va a realizar en la siguiente.» — orden: H2 → H1+H4 → H3 → H5 → H6 → H8. H7/H9 documentados.
- L3: árbol de trabajo tenía reformateo preexistente (black) en 7 archivos; no se toca ni se incluye en los commits de esta feature.
