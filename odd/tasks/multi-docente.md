# multi-docente

Implementación de la opción A del análisis (docentes/*.yaml): modo lectura multi-docente con ingesta una vez por distrito y embudo/informe/envío por docente.

## Specs

- S1: "ok. comience el punto 1" — punto 1 del reporte: decisión tomada «Arrancar ahora» la implementación multi-docente (docentes/*.yaml) siguiendo docs/ANALISIS_MULTIDOCENTE.md.
- S2: Loader `apd_scrap/docentes.py`: lee `docentes/*.yaml` (uno por docente). Esquema: `nombre` (obligatorio), `chat_id` (obligatorio, int), `distritos` (1 a 3, obligatorio), `materias` (opcional, [] = todas), `activo` (default true), y campos reservados para el futuro: `horarios_ocupados`, `domicilio`, `puntajes` (con vigencia por ciclo lectivo, `vigente_desde`). Sin directorio docentes/ o sin YAMLs → lista vacía.
- S3: Ingesta una vez por distrito: la unión de los distritos de los docentes activos se consulta UNA sola vez por distrito (deshabilitar el cacheo de ofertas entre docentes; sin llamadas repetidas a la API para el mismo distrito).
- S4: Embudo por docente: `evaluar()` corre sobre el conjunto de docs de los distritos de ese docente (1 a 3 como una sola unidad de búsqueda); un solo informe por docente que agrega sus distritos (no uno por distrito).
- S5: Envío por docente con fallo suave: cada docente activo recibe su informe en SU chat_id (caption personalizado con el nombre); un docente cuyo envío falla no corta el envío a los demás ni rompe la corrida (mismo contrato actual de send_document).
- S6: Retrocompatibilidad: sin la nueva opción, el comportamiento actual es idéntico (distrito único desde .env, salida stdout/stderr/código 0). La nueva funcionalidad entra por una opción CLI `--docentes [DIR]` usada con `--lectura --enviar`.

## Tasks

- T1 (S2): loader docentes/*.yaml + tests RED→GREEN. commit: 708b89c
- T2 (S3): unión de distritos + ingesta una vez por distrito en modo lectura. commit: 82cb84b
- T3 (S4+S5): embudo/informe/envío por docente (fallo suave, caption con nombre). commit: 82cb84b
- T4 (S6): CLI --docentes + retrocompatibilidad verificada (diferencial). commit: 82cb84b
- T5: docs (IMPLEMENTACION_MULTIDOCENTE.md) + ejemplo docentes/ejemplo.yaml.example. commit: 867dcbd

## Log

- L1 (usuario, verbatim): "ok. comience el punto 1" — punto 1 = decisiones: «Cerrar: solo documentados» (H7/H9), «No publicar por ahora» (LICENSE), «Arrancar ahora» (multi-docente).
- L2: Slice de 3 commits (708b89c, 82cb84b, 5dd5dc7), 776 líneas acumuladas: corte de slice. Suite 403 passed; retrocompatibilidad diferencial verificada vs origin/main (help/parseo/CLI sin cambios salvo opción aditiva).
- L3: Feature completa (T1-T5). Push/PR: decisión del usuario.
