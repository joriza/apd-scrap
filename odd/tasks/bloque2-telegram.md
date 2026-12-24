# bloque2-telegram

Bloque 2 del plan de mejoras (2026-12-26): informe de configuración al
docente + listener de Telegram. Fuente: docs/BACKLOG_INFORME_CONFIGURACION.md
(diseño aprobado; decisión de long polling tomada por el usuario).

## Specs

- S1: Generador ÚNICO de mensaje de configuración por docente (lo usan la
  CLI y el bot): distritos activos, asignaturas autorizadas de la oblea
  (conteo del artefacto JSON si existe), materias excluidas (modo excluir),
  escuelas excluidas (—: feature futura), horarios ocupados (3 formatos
  soportados), otras reglas (traslados on/off, gap 30 min, ≥12 hs).
  Fecha de generación en el copete. Privacidad: SIN CUIL ni chat_id.
- S2: CLI `--informar-config [DIR]` con `--docente NOMBRE` para elegir
  destino (evita envíos accidentales); envío vía Notificador al chat_id
  del docente; docentes sin chat_id se omiten con warning (no son fallo).
- S3: Listener long polling `getUpdates` (CGNAT: solo salientes):
  whitelist por chat_id de los YAML; `/configuracion` responde SOLO la
  configuración del docente de ese chat; texto libre ignorado; chat
  desconocido logueado con chat_id y nombre (alta desde el log);
  excepciones por ciclo con backoff; un único consumidor de getUpdates.
- S4: Retrocompatibilidad: sin las opciones nuevas, CLI idéntica.

## Tasks

- T1 (S1): generador mensaje_configuracion + tests. commit:
- T2 (S2): CLI --informar-config + tests. commit:
- T3 (S3): listener long polling /configuracion + tests. commit:
- T4 (S4): diferencial CLI + docs (IMPLEMENTACION_INFORME_CONFIG.md). commit:

## Log

- L1 (usuario, verbatim): «ejecute el plan con pausa en cada bloque»
  (Bloque 2 = este feature) + «aporto un pdf de ejemplo
  c:\Users\USER\Downloads\261224-0307-pendiente-SIM.pdf» — referencia de
  estilo del informe; el prefijo "Reemplaza a: " que mostraba ya fue
  eliminado (b7135f8) y verificado en PDF regenerado.
