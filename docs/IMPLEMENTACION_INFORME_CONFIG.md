# Implementación: informe de configuración al docente + listener Telegram

Bloque 2 del plan de mejoras (2026-12-26). Fuente del diseño:
`docs/BACKLOG_INFORME_CONFIGURACION.md`. Especificación y tareas:
`odd/tasks/bloque2-telegram.md`.

## Qué se implementó

### T1 — Generador único de mensaje de configuración (`apd_scrap/config_informe.py`)

Una única función `mensaje_configuracion(docente)` genera el mensaje; la usan
la CLI y el bot (S1). Contenido por docente:

- Distritos activos.
- Asignaturas autorizadas de la oblea (conteo del artefacto JSON del ciclo
  configurado; "oblea no cargada" si no hay artefacto).
- Materias excluidas (solo modo `excluir`).
- Escuelas excluidas: `—` (feature futura,
  `docs/BACKLOG_EXCLUSION_ESCUELAS.md`).
- Horarios ocupados (soporta los 3 formatos del loader v2).
- Otras reglas: traslados por distancia on/off, gap mínimo 30 min,
  requisito de ≥12 hs de publicada.
- Fecha de generación en el copete.

**Privacidad**: el mensaje NO incluye CUIL ni chat_id.

### T2 — CLI `--informar-config` (envío a pedido, manual)

```
python main.py --informar-config [DIR_DOCENTES] [--docente NOMBRE]
```

- Envía vía `Notificador` al chat_id de cada docente (S2).
- `--docente NOMBRE` selecciona un solo docente (nombre exacto sin
  distinguir mayúsculas, o slug) para evitar envíos accidentales — caso
  especial del docente id 1 de pruebas.
- Docentes sin alta en el bot (chat_id ausente o 0) se omiten con warning,
  sin fallar la corrida.
- Nunca corre en las corridas regulares: es siempre un comando explícito.

### T3 — Listener long polling `/config` (`apd_scrap/listener.py`)

```
python main.py --escuchar [DIR_DOCENTES]
```

- Long polling `getUpdates` (compatible con CGNAT: solo conexiones
  salientes). Requiere `TELEGRAM_BOT_TOKEN` en `.env`.
- Whitelist por chat_id de los YAML de docentes: un chat conocido recibe
  SOLO su propia configuración por `/config`.
- `/help`: responde el menú de comandos (`/config`, `/help`). También pasa
  por la whitelist (chat desconocido se ignora y se loguea).
- Al arrancar, `main.py --escuchar` registra el menú con `setMyCommands`
  (botón Menú de Telegram); es best-effort y no impide escuchar si falla.
- Comando viejo `/configuracion`: ignorado (renombrado a `/config`).
- chat_id duplicado entre docentes (caso real: chat provisorio compartido
  por ids 1/3/4): gana el PRIMER docente del orden de carga y se loguea
  WARNING; nunca se entrega la configuración de un docente a otro.
- Texto libre y comandos desconocidos se ignoran.
- Chat desconocido: se loguea con chat_id y nombre (el alta sale de ese
  log); no se responde.
- Excepciones por ciclo con backoff; un único consumidor de `getUpdates`
  (proceso único: correr un solo `--escuchar` a la vez).

### T4 — Retrocompatibilidad verificada (diferencial)

Comparación contra `e32da8b~1` (pre-bloque 2) en clon de descarte:
`--help`, `--export-format invalido` y corrida real `--lectura --docentes`.
Resultado: stdout/stderr/exit idénticos; las únicas diferencias son las
opciones nuevas aditivas en el `--help` (permitidas por S4) y los
timestamps de cada corrida. Suite: 582 passed; ruff/mypy limpios.

## Commits

- T1: `e32da8b` feat(config-informe): generador único de mensaje de
  configuración.
- T2+T3: `c8f6c84` feat(bloque2): CLI `--informar-config`/`--escuchar` y
  listener Telegram.
- T4 (docs + diferencial): este documento y el cierre del ODD.

## Cómo se usa (resumen operativo)

1. Verificar qué datos tiene cargado un docente: `--informar-config
   --docente <NOMBRE>` (envía a ese docente) o `--informar-config` (a todos
   los que tienen chat_id).
2. Levantar el bot: `--escuchar` en una terminal dedicada. Los docentes
   dados de alta consultan con `/config`.
3. Dar de alta un chat nuevo: el docente manda `/start` al bot; el chat_id
   aparece en el log de `--escuchar`; se agrega al YAML del docente.
4. El mensaje incluye en el encabezado el `docente id` (prefijo numérico
   del archivo YAML, ej. `3-soliz_patricia.yaml` → `docente id 3`); no
   incluye CUIL ni chat_id. La regla `ofertas ≥ 12 hs de publicadas` ya no
   se muestra (pedido del usuario 2026-12-27).

## Pendientes conocidos

- Escuelas excluidas: cuando se implemente
  (`docs/BACKLOG_EXCLUSION_ESCUELAS.md`), el generador debe reemplazar el
  `—` por la lista.
- Periodicidad: el envío sigue siendo manual a pedido; si algún día se
  define periódico, reutilizar el mismo generador (regla S1: un solo
  generador para CLI y bot).
