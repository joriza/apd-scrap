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

- T1 (S1): etapa H2 — scraper/pipeline error vs vacío. commit:585d039 ✅
- T2 (S2): etapa H1 — mover detección/congelado a repositorio. commit:ba20bc8 ✅
- T3 (S3): etapa H4 — dependencias por repositorios. commit:ba20bc8 ✅ (exporter tipado contra Protocol ExportSource; la fachada DatabaseConnection queda como delegadora, sin eliminar: seguido de cerca)
- T4 (S4): etapa H3 — Notifier. commit:016a784 ✅ (apd_scrap/notificador.py; llamadas vía atributo de módulo para compatibilidad con tests existentes)
- T5 (S5): etapa H5 — config de reintentos en Config. commit:494ccdd ✅ (incluye fix de contaminación de DEFAULT_CONFIG y validación de max_retries/batch_size)
- T6 (S6): etapa H6 — sesión reutilizada en fetch_postulantes. commit:81a7827 ✅
- T7 (S7): etapa H8 — limpieza de muertos y raíz. commit:61699c3 ✅

## Log

- L1 (usuario, verbatim): «Auditá el diseño de software (principios SOLID/GRASP, arquitectura y acoplamiento, manejo de errores, testabilidad, consistencia). Entregá hallazgos ordenados por impacto con evidencia y, para cada uno, indicá si conviene implementarlo, descartarlo con justificación o solo documentarlo — igual que las rondas DRY anteriores. Sin tocar código hasta que confirme etapas.»
- L2 (usuario): «implemente plan de correciones, pause en cada etapa e indique lo realizado en esa etapa y lo que va a realizar en la siguiente.» — orden: H2 → H1+H4 → H3 → H5 → H6 → H8. H7/H9 documentados.
- L4: Etapas 1-2 completadas. Corte de slice en commit ba20bc8: 432 líneas cambiadas acumuladas (2 commits); el resto de la feature va en slices nuevos.
- L5: Protocol bodies: el par de reglas ast-grep del repo rechaza `...` y `raise NotImplementedError`; se usaron retornos vacíos (los métodos del Protocol no se invocan en runtime).
- L6: Corte de slice 2 en commit 016a784: 742 líneas acumuladas en 3 commits; etapas 4-6 (H5/H6/H8) irán en slices nuevos.
- L7: Corte de slice 3 en commit 494ccdd: 877 líneas acumuladas en 4 commits.
- L8: Hallazgo colateral H5: los tests test_validate_negative_max_retries/batch_size pasaban solo por el bug de contaminación de DEFAULT_CONFIG (shallow copy); se corrigió el bug (deepcopy) y se completó validate() para que la intención de esos tests sea real.
- L9: Corte de slice 4 en commit 81a7827: 983 líneas acumuladas en 5 commits; queda etapa 6 (H8).
- L10: Etapa 6 (H8, commit 61699c3): APIResponse eliminada (doc de estructura movida a json_desde_content); pendientes_*.txt/iges_*.txt des-versionados con .gitignore; docs/ARCHIVO_RAIZ.md documenta scripts de raíz. Verificación estructural: 0 referencias a APIResponse + suite 375 passed (sin test nuevo: eliminación de código muerto no admite RED).
- L11: Feature completa: 6 etapas (H2, H1+H4, H3, H5, H6, H8). Push/PR: decisión del usuario.
- L12 (usuario, 2026-12-23): decisión sobre S8 — «Cerrar: solo documentados». H7 y H9 quedan cerrados sin implementar. Feature cerrada definitivamente.
