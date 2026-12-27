# Tareas programadas y automatizaciones

Todo lo que corre solo en este proyecto, dónde se registra y cómo operarlo.
Última actualización: 2026-12-24.

## Home server (secundario): acceso y administración

El agente (Pi) **configuró y administra el home server en sesiones
anteriores** (despliegue setiembre 2026: clon `~/apd-scrap-repo` + symlink,
timers systemd de usuario `apd-update.timer` cada 15 min `--ff-only` y
`apd-reporte.timer`; `.env` con credenciales preservado) y **tiene acceso
SSH sin clave desde esta PC**:

- Conexión: `ssh javier@192.168.1.200` (IP fija definida por el usuario;
  usuario Linux `javier`; hostname `homeserver`). Otros usuarios (root,
  jorge, etc.) NO autentican.
- Distribución: Ubuntu mínima — sin CLI `sqlite3` ni cron; usar
  `python3` (sqlite3 incluido) y systemd timers.
- El proyecto NO está expuesto por Samba (solo `media` y `public`).
- Sincronización de BD al server (modo (b) del diseño, dump + scp +
  restauración en `~/apd_remota.db`): procedimiento validado el
  2026-12-24 (ver memoria `homeserver-sincronizacion-bd`), pendiente de
  formalizarse como comando `--restaurar` (backlog).

## Resumen

| Qué | Dónde | Cuándo | Log |
|---|---|---|---|
| Reporte PDF diario (respaldo) | Windows: tarea **"APD reporte diario local"** | Todos los días **22:00 AR** (o al encender la PC) | `reporte_diario_local.log` |
| Reporte PDF diario (principal) | GitHub Actions: **reporte-diario.yml** | Todos los días **21:17 AR** (cron 00:17 UTC) | pestaña Actions del repo |
| Backup de la BD | Windows: tarea **"APD backup semanal"** | **Sábados 09:00** (o al encender la PC) | `backups/rutina.log` |
| Validador de consistencia | manual, tras cada ingesta de ofertas | — | salida por log |

Ambos reportes diarios mandan el mismo PDF por Telegram (Merlo, Publicadas,
elegibles con tus incumbencias). Es redundancia intencional: si el cron de
GitHub se confirma confiable, se puede pausar la tarea de Windows (ver abajo).

## Detección de API caída vs. cero real

- Respuesta HTTP no-200, HTTP no-JSON, body vacío o estructura inválida → `FetchError`.
  Si se pidieron filas y `numFound > 0` con `docs` vacío → `FetchError`.
- Cero amplio de ofertas (`numFound: 0`, sin `ige_minimo`) → se corrobora con
  facetas Solr `rows=0` de distrito, área (`descripcionarea` scoped al distrito)
  y provincia. Si alguna contradice → `ApiConsistencyError`; si una faceta
  responde inválida → `FetchError`.
- En modo lectura (simple y multi-docente), `FetchError`/`ApiConsistencyError`
  reintentan según `lectura.reintentos_corrida_min` y, al agotar, avisan por
  Telegram "API no respondió".
- Solo si las tres vistas dan cero consistente se acepta como vacío real; se
  notifica con un mensaje distinto ("cero consistente") para que quede visible.
- En ingesta (`pipeline_run`), una anomalía aborta antes de guardar JSON/BD o
  cambiar estados. El modo incremental (`ige_minimo`) puede dar cero normal.

## 1. Reporte diario local (Windows)

Tarea: **"APD reporte diario local"**, script `scripts/reporte_diario.bat`.

- Ejecuta `python main.py --lectura --enviar -d merlo`: trae las Publicadas,
  evalúa el embudo en memoria, genera el PDF y lo envía por Telegram.
- **No persiste nada** en la base de datos.
- `StartWhenAvailable = True`: si la PC estaba apagada a las 22:00, corre al
  encenderla.
- Las credenciales de Telegram salen de `.env` (las carga `Config` con
  dotenv automáticamente).

Operaciones:

```bat
:: Pausar (cuando el cron de GitHub se confirme confiable)
schtasks /Change /TN "APD reporte diario local" /DISABLE

:: Reactivar
schtasks /Change /TN "APD reporte diario local" /ENABLE

:: Ejecutar ahora (prueba manual)
schtasks /Run /TN "APD reporte diario local"

:: Ver estado y último resultado (0 = éxito)
schtasks /Query /TN "APD reporte diario local" /V /FO LIST
```

Verificación 2026-12-21: ejecución manual OK, PDF generado y enviado a
Telegram (`261221-0258-Ofertas-APD.pdf`, último resultado 0).

## 2. Reporte diario por GitHub Actions

Workflow: `.github/workflows/reporte-diario.yml` en `main`.

- Cron `00:17 UTC` = **21:17 AR** (minuto impar para esquivar congestión del
  scheduler; ventana definida por el usuario: 18:00–22:30 AR).
- Además tiene momentos TEMPORALES de prueba del scheduler (04:07, 09:17,
  11:17, 13:17, 15:17, 16:47 AR) que **deben quitarse** una vez verificado
  cuál horario funciona de forma confiable.
- Requiere los secrets `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`.

Consulta de corridas programadas:

```bash
gh run list --repo joriza/apd-scrap --workflow=reporte-diario.yml --limit 15
```

Nota conocida: el scheduler de GitHub demora o descarta corridas (problema
documentado del proyecto); las corridas manuales (`workflow_dispatch`)
funcionan siempre.

## 3. Backup semanal de la base de datos

Tarea: **"APD backup semanal"**, script `scripts/backup_semanal.bat`.

- **Sábados 09:00**: genera dump SQL comprimido de `apd.db`
  (62 MB → ~12 MB) y lo pushea al repo **privado**
  `https://github.com/joriza/apd-backup.git`.
- **Solo pushea si la BD cambió** desde el último backup (SHA-256 del
  contenido del dump contra `.ultimo_hash` dentro del repo).
- `StartWhenAvailable = True`: si la PC estaba apagada, corre al encenderla.
- Log de cada corrida: `backups/rutina.log`.

Manual:

```bash
python main.py --backup                                   # solo dump local
python -m apd_scrap.database.backup --push                # dump + push si cambió
```

Restaurar: descargar el `.sql.gz` del repo privado, descomprimir y ejecutar
el SQL contra un archivo nuevo:

```bash
gzip -dc backups/apd-YYYYMMDD-HHMM.sql.gz | sqlite3 apd_restaurada.db
```

Los backups **jamás** deben subirse al repo público: contienen datos
personales (CUIL, teléfonos, emails).

## 4. Actualización de la base de datos (manual, semanal)

Ofertas nuevas primero, postulantes después:

```bash
# 1. Solo ofertas con ige nuevo (eficiente, server-side)
python main.py -d merlo --incremental

# 2. Postulantes de las ofertas que no tengan datos
python actualizar_postulantes.py -d merlo --ige-minimo 0 --solo-sin-postulantes
```

Reglas implementadas:

- La lista de postulantes **solo crece mientras la oferta está Publicada**;
  al cerrar basta **una pasada final** y la oferta se **congela** (tabla
  `postulantes_congelado`): nunca se vuelve a consultar.
- Si una oferta cambia de estado **y ya tiene designado**, se congela sin
  consultar la API (caso raro el de revisar).

### Flujo de puesta al día de un mes cerrado (verificado 2026-12-21)

Para completar postulantes y designados de las ofertas con fecha fin de un
mes ya vencido (ejemplo probado con octubre, noviembre y diciembre 2026):

```bash
# 1. Generar la lista de IGEs del mes (filtrar por finoferta)
python - <<'EOF'
import sqlite3
c = sqlite3.connect('apd.db')
iges = [r[0] for r in c.execute(
    "select ige from ofertas where descdistrito='MERLO' "
    "and finoferta >= '2026-10-01' and finoferta < '2026-11-01' order by ige")]
open('pendientes_mes.txt', 'w').write('\n'.join(map(str, iges)))
print(len(iges), 'ofertas')
EOF

# 2. Pasada de postulantes de todo el mes (lotes + pausas anti-baneo,
#    congela automáticamente las cerradas que ya tienen pasada final;
#    sincroniza designado con el fix R3-005)
python actualizar_postulantes.py -d merlo --lista-iges pendientes_mes.txt --lote 100

# 3. REFRESCAR ESTADOS (clave: los estados cambian con el tiempo y la
#    pasada de postulantes NO actualiza encabezados). Refresca todos los
#    encabezados, congela las cambiadas con designado y deja en
#    pendientes_cambio_estado.txt solo las que cambiaron sin designado
python main.py -d merlo --detectar-cambios

# 4. Pasada final de las que cambiaron de estado sin designado
python actualizar_postulantes.py -d merlo --lista-iges pendientes_cambio_estado.txt
```

Orden obligatorio: **postulantes primero, estados después** — el paso 3
puede revelar ofertas que cambiaron de estado después de la pasada de
postulantes (ej. Publicada → Designada sin designado expuesto aún), y el
paso 4 las cierra. Al terminar, validar:

```bash
# RENUNCIADA/DESIGNADA del mes deben tener 1 designado; revisar excepciones
python -c "import sqlite3; c=sqlite3.connect('apd.db'); print(c.execute(
    \"select estado, count(*), sum(cuil_ganador is not null) from ofertas \
    where descdistrito='MERLO' and finoferta >= '2026-10-01' \
    and finoferta < '2026-11-01' group by estado\").fetchall())"
```

Resultados verificados con este flujo: diciembre 2026 (246 ofertas, 207
designados), noviembre (694 ofertas, 0 errores), RENUNCIADA desde 01/11:
41/41 con designado. Recupera los designados que la API deja de exponer
gracias al fix R3-005 (`f2e6184`).

Refresco periódico con detección de cambios:

```bash
python main.py -d merlo --detectar-cambios
python actualizar_postulantes.py -d merlo --lista-iges pendientes_cambio_estado.txt
```

`--detectar-cambios` refresca todos los encabezados, congela las cambiadas
con designado y deja en `pendientes_cambio_estado.txt` solo las que hay que
revisar (cambiaron y no tienen designado).

## 5. Deudas conocidas

- 3 tests de `tests/test_database.py` (`save_ofertas`) fallan en `main` desde
  antes de 2026-12-21 (fallo de Mocks): diagnosticar aparte.
- Momentos temporales del scheduler en el workflow: quitar tras la verificación.
