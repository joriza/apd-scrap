# Backlog: Alojamiento en GitHub Actions (corrida diaria)

Registrado: 2026-12-20 · Estado: **intención confirmada por el usuario** ("seguro que lo hacemos") · Pendiente de implementar

> Disposición del usuario (2026-12-27): al backlog. En modo lectura no hay
> persistencia con la base de datos, como es hasta ahora.

> Alternativa en evaluación ante la no ejecución programada de Actions: `docs/BACKLOG_VPS_GRATUITO.md`.

## Objetivo

Ejecutar apd-scrap una vez por día en GitHub Actions (capa gratuita), con persistencia del estado entre corridas para conservar el historial completo de la base de datos.

## Contexto verificado

- El proyecto es **totalmente programático** por corrida: `main.py` ejecuta API → JSON → BD → Excel opcional, con códigos de salida y sin intervención humana; solo falta la capa de agendamiento.
- Sin secretos ni autenticación: la API de ABC (`servicios3.abc.gob.ar`) es pública.
- **El TLS custom es indispensable y favorable**: la API rechaza el handshake TLS estándar (verificado en sesión); requiere los adaptadores de `apd_scrap/utils/ssl_adapter.py`. Como la corrida es Python, debería funcionar en el runner ubuntu — **validar en la primera corrida de Actions**.
- `apd.db` pesa hoy **59,4 MB**.

## Diseño acordado

1. Workflow con `schedule: cron` (UTC; 3:00 UTC = 00:00 AR) + `concurrency` (una corrida a la vez).
2. Corrida diaria: checkout (trayendo la última BD commiteada) → `pip install -r requirements.txt` → `python main.py` → **artifact diario** (JSON + apd.db, retención 90 días).
3. **Persistencia de estado**: commit-back de la BD al repo, pero **semanal/mensual** (no diario: el binario SQLite delta-comprime mal, ~20-40 MB/commit ≈ 8-14 GB/año). Commit condicional: solo si la BD cambió.
4. Cuando la BD se acerque a 100 MB (bloqueo de GitHub para archivos sueltos) o si se quisiera commit diario: migrar el artefacto versionado a **dump SQL comprimido** (texto delta-comprime bien). Git LFS NO viable en free (1 GB/mes de bandwidth < ~1,8 GB/mes necesario).
5. `actions/cache` NO sirve para persistencia (evicción a 7 días); solo como acelerador opcional de dependencias.

## Consideraciones abiertas (decisión del usuario)

- **Privacidad**: si el repo es público, la lista de 246 asignaturas autorizadas y las franjas ocupadas quedan visibles (en `schema.py` y en ActosPublicos). Alternativa: repo privado (sigue dentro de 2.000 min/mes gratis) o mover datos sensibles a config no versionada.
- Consumo responsable de la API pública provincial: cron diario + paginación (lote 2000) + rate limiter existente es un uso respetuoso.
- Notificaciones opcionales (Telegram/email) como step extra.

## Criterio de arranque

Implementar cuando: (a) el flujo del proceso principal esté operativo (paginación incluida), y (b) se decida repo público vs privado.

---

## Entrega de informes al docente (Telegram + PDF)

Registrado: 2026-12-20 · Estado: **decisión del usuario confirmada** · Pendiente de implementar

## Decisiones del usuario (2026-12-20)

- **Repo público** por ahora; **un solo docente** (el usuario). El diseño debe admitir varios docentes en el futuro sin reescribir.
- **Canal de entrega: Telegram** (descartado email como canal principal: pocos proveedores habilitan SMTP sin segundo factor; WhatsApp descartado por API paga y frágil).
- **Formato del informe: PDF** (en la docencia el informe estándar es PDF — al adjudicar una materia llega por email un PDF). Sin instalar nada del lado del docente.
- El Excel validado (`simulacion_excel.py`, Log L11 en `docs/RELACION_ACTOSPUBLICOS.md`) sigue siendo el artefacto de trabajo/análisis del usuario; el PDF es el informe de entrega.
- El proyecto es determinista y solo corre por orden del usuario: la entrega se dispara siempre como paso final de una corrida (manual u Actions), nunca por su cuenta.

## Modelo de configuración por docente (futuro, diseñar ahora)

- Perfil de docente = los parámetros del embudo: **materias autorizadas** (hoy `ASIGNATURAS_AUTORIZADAS` global), **franjas ocupadas** (días/horarios que bloquean por solape) y **traslado mínimo** (hoy `GAP_MIN = 30`).
- Estructura sugerida: `docentes/*.yaml` (uno por perfil) — declarativo y editable a mano. Con un solo docente, un único archivo (o `docentes/usuario.yaml`).
- **Privacidad con repo público**: las franjas ocupadas de un docente son dato personal — el archivo NO se versiona; vive como secret/artifact en Actions o config local no commiteada. Las materias autorizadas ya están públicas en el repo (`schema.py`), no agregan riesgo.
- Multi-usuario Telegram: la Bot API soporta N chat_ids sin costo — basta una lista `chat_ids` en la config; el bot debe recibir un mensaje inicial de cada destinatario para conocer su chat_id (proceso manual simple, documentarlo). Hoy: un solo chat_id (el del usuario).

## Diseño de entrega por Telegram

1. **Bot**: creado una vez con @BotFather; token guardado como secret de Actions (`TELEGRAM_BOT_TOKEN`) y/o en config local. El usuario inicia conversación con el bot y obtiene su chat_id (comando `/start`; el chat_id se anota en la config, no es secreto pero es personal).
2. **Envío**: un POST a `https://api.telegram.org/bot<token>/sendDocument` con el PDF adjunto + caption breve (fecha_fin, distrito, N elegibles / N caídas). Sin dependencias nuevas: `requests` ya está en el proyecto.
3. **Fallo del envío**: la corrida registra el error y termina con código de salida correspondiente; el PDF queda igual en el directorio de salida (la entrega es un extra, no sustituye el artefacto local).
4. **Aviso sin adjunto** (opcional, futuro): `sendMessage` con resumen cuando el PDF sea pesado o se use otro medio de distribución.

## Diseño del informe PDF

- **Librería candidata**: `fpdf2` (pure Python, ligera, sin binarios, tablas simples) — preferente sobre `reportlab` (más pesada, más potente de lo necesario) y `weasyprint` (dependencias nativas pesadas). A confirmar soporte de acentos/eñe: fpdf2 requiere fuente TTF con Latin-1/Unicode (usar fuente embebida, ej. DejaVu, no la helvetica core que rompe Ñ/á).
- **Contenido** (replicando la planilla validada):
  1. Encabezado: título (embudo APD), fecha_fin, distrito, fecha de generación.
  2. Resumen del embudo: ofertas → autorizadas → elegibles / caídas.
  3. Tabla ELEGIBLES: S.Rev. / ige / Materia / Escuela / Domicilio / Horario.
  4. Tabla CAÍDAS: misma tabla + columna Motivo (un motivo por caída, precedencia solape > traslado > ilegible).
  5. Resumen de causas: Motivo / Cantidad.
  6. Pie: generación automática, corrida determinista, fecha/hora.
- **Fuente de datos**: mismo `simular()` de `simulacion_embudo.py`; el PDF y el Excel comparten el resultado de una sola corrida (no duplicar lógica del embudo).
- **Nombre de salida**: `YYMMDD-HHMM-Ofertas-APD.pdf` (análogo al Excel).
- **Orientación**: horizontal (la tabla Horario es ancha); A4.

## Modo lectura para Actions (2026-12-20): diseño decidido

**Objetivo**: corrida diaria stateless en Actions — sin persistencia de BD,
sin commit-back, sin artefactos pesados. La BD (`apd.db`) queda exclusivamente
local, actualizada manualmente por el usuario en forma periódica.

**Decisiones del usuario:**
1. **Snapshot completo**: cada corrida trae TODAS las ofertas Publicadas
   abiertas en ese momento (no solo las nuevas del día). El reporte es
   autocontenido: incluye ofertas abiertas de días previos y evalúa solape/
   traslado contra todas. El estado real (qué está abierta) lo tiene la API.
2. **Trazabilidad: solo log** de la corrida (efímero ~90 días). Sin artifacts.
3. **Telegram automático por corrida**: envío del PDF a chat del usuario,
   token/chat_id en Secrets de Actions.
4. **Cron 23:00 AR** (02:00 UTC): reporte válido hasta el cierre 7:30 del
   día siguiente.

**Implicancias de implementación (2026-12-20):**
- [x] Migrar embudo v3 de los prototipos (`zz-no-utilizados/`) a producción
  (`apd_scrap/`): módulo embudo (`apd_scrap/embudo.py`) + entrypoint de lectura
  (`--lectura`) en el pipeline (`apd_scrap/pipeline.py:run_lectura`), con reporte
  (`apd_scrap/reporte.py`): API → filtro Publicadas server-side → embudo en
  memoria → PDF/Excel efímero → Telegram → log. Nada se persiste.
- [x] Endpoint acepta filtro server-side `estado:publicada` (menos tráfico):
  verificado en vivo 2026-12-20 (`fq='descdistrito:MERLO AND estado:publicada'`
  → 6 resultados); implementado en `apd_scrap/config.get_api_query_params`.
- [x] Workflow Actions creado: `.github/workflows/reporte-diario.yml` — checkout
  sin BD, pip install, corrida con `--lectura --enviar`, Secrets
  `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`, cron 02:00 UTC.
- [x] Los informes diarios no se conservan salvo el log: decidido por el usuario.
- [x] Validar la primera corrida del workflow en el runner ubuntu-latest
  — ejecutada manualmente el 2026-12-20 con éxito: 6 Publicadas →
  1 elegible, PDF con DejaVu en ubuntu, envío Telegram OK tras configurar
  los Secrets. Validación completa del modo lectura en el runner.
- Nota operativa (2026-12-21): GitHub desactiva los workflows programados
  tras 60 días de inactividad del repo, con email de aviso ~7 días antes
  al propietario. Re-habilitación: Actions → «Reporte diario» → ⋯ →
  Enable workflow; cualquier push o corrida manual reinicia el contador.
  El usuario considera razonable ese aviso por email.

## Criterio de arranque (esta parte)

Implementar cuando se autorice: (1) `docentes/usuario.yaml` con materias autorizadas + franjas ocupadas + gap + chat_id; (2) módulo `informe_pdf` con fuente TTF embebida; (3) módulo `notificador_telegram` (sendDocument + manejo de error); (4) wiring como paso final opcional de la corrida (`--entregar` o config). Primera validación: PDF de 2026-03-18 revisado por el usuario antes de habilitar el envío automático.

## Estado (2026-12-20)

- **PDF validado por el usuario** («conforme»): prototipo funcional en `zz-no-utilizados/simulacion_pdf.py` — A4 horizontal, fuente TTF embebida (ARIALUNI/DejaVu), replica la planilla validada (resumen, ELEGIBLES, CAÍDAS con un Motivo por fila, resumen Motivo/Cantidad, pie con fecha de generación). Uso: `PYTHONPATH=. python zz-no-utilizados/simulacion_pdf.py <fecha_fin>`. Verificado programáticamente contra el Excel de la misma corrida (mismos elegibles/caídas/motivos). Corrección aplicada: columna Motivo del resumen final 28→45 mm (pisa la columna Cantidad). `fpdf2>=2.9.0` agregado a `requirements-prod.txt`.
- **Notificador Telegram implementado y validado end-to-end**: `apd_scrap/utils/telegram.py` (`send_document` con token desde `TELEGRAM_BOT_TOKEN` y `construir_caption` con el copete validado); tests `tests/test_telegram.py` (7/7, mock HTTP). Envío opcional desde la simulación: `PYTHONPATH=. python zz-no-utilizados/simulacion_pdf.py <fecha> --enviar` (carga `.env` de la raíz: `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`). Envíos reales exitosos al chat del usuario (chat_id 942975546, bot `@apd_informes_bot`). El envío nunca rompe la corrida: devuelve True/False y loguea. **Tarea: renovar token** (usuario anota: hacer `/revoke` en BotFather y generar nuevo) — riesgo bajo mientras las pruebas sean solo del usuario; el producto ni siquiera llega a beta, así que sin urgencia. Renovar igualmente antes de producción/multi-docente.
- **Pendiente**: configuración por docente (`docentes/*.yaml`, no versionada con repo público) y wiring del notificador al flujo principal (`main.py`/pipeline); la migración del prototipo PDF a módulo de producción (`apd_scrap/`) se hace junto con ese wiring.
