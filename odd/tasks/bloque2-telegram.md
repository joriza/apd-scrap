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
- T2 (S2): generador + CLI --informar-config/--docente, Notificador;
  18 tests. commit: c8f6c84
- T3 (S3): apd_scrap/listener.py long polling /configuracion; CLI
  --escuchar; 13 tests. commit: c8f6c84
- T4 (S4): diferencial CLI + docs (IMPLEMENTACION_INFORME_CONFIG.md). commit:
  8db2ec6

## Log

- L4 (usuario, verbatim): «detenga el plan de mejoras y pendientes» —
  PARADA DEL PLAN (2026-12-26). El plan de mejoras y pendientes queda
  detenido por decisión del usuario. Bloque 2 queda: T1/T2/T3
  implementadas y commiteadas; T4 (docs + diferencial) sin hacer;
  Bloques 3-5 sin iniciar. Todo lo entregado está commiteado en
  feat/plan-mejoras (9 commits) con suite 582 passed.
- L2 (usuario, 2026-12-26): regla segunda vuelta — suplencias que ya
  llegaron a fecha fin (supl_hasta vencida) NO computan al tope de
  módulos por rama; detección SOLO manual para casos puntuales (no
  feature automática); posición estimada del informe queda por puntaje
  puro (dato instantáneo). Registrado en memoria (apd-segunda-vuelta-regla).
- L3: worker delegado para T2+T3 cancelado a mitad; trabajo completado
  y arreglado inline: hang del test test_escuchar_sin_token_es_error
  (Config cargaba .env con token real → listener real en loop; fix:
  stub de Config sin dotenv). Suite 582 passed; ruff/mypy limpios.
- L1 (usuario, verbatim): «ejecute el plan con pausa en cada bloque»
  (Bloque 2 = este feature) + «aporto un pdf de ejemplo
  c:\Users\USER\Downloads\261224-0307-pendiente-SIM.pdf» — referencia de
  estilo del informe; el prefijo "Reemplaza a: " que mostraba ya fue
  eliminado (b7135f8) y verificado en PDF regenerado.
