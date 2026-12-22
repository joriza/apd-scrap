# Backlog: VPS / alternativa gratuita para la corrida programada

Registrado: 2026-12-22 · Estado: **evaluación confirmada por el usuario** · Pendiente de decidir y migrar

## Objetivo

Sustituir (o respaldar) el scheduler de GitHub Actions —que sufre no ejecución programada esporádica— por un VPS o servicio gratuito con recursos suficientes para la corrida diaria de `apd-scrap` y puesta en marcha sencilla.

## Requisitos de la carga de trabajo (de `reporte-diario.yml` y la BD)

- **Cron diario confiable** (ventana 18:00–22:30 AR) + corridas manuales.
- Python 3.11 + dependencias livianas (`requests`, `pandas`, `reportlab`); el TLS custom del proyecto corre a nivel aplicación, no requiere red especial.
- **Disco persistente**: `apd.db` pesa hoy 59,4 MB; el estado debe sobrevivir entre corridas (descarta servicios efímeros salvo volumen montable).
- **Salida de red**: API pública de ABC + Bot API de Telegram. Tráfico saliente total por corrida: unos pocos MB/día.
- Sin tráfico entrante ni exposición web → no hace falta IP pública usada como servicio, aunque ayuda para SSH.
- RAM/Disco holgados: la corrida carga pandas + genera PDF; 1 GB de RAM es suficiente, 2 GB es cómodo.

## Matriz comparativa

| # | Opción | Recursos free | Duración | Tarjeta | Aptitud para este caso | Riesgos |
|---|--------|--------------|----------|---------|------------------------|---------|
| 1 | **Oracle Cloud Always Free** | 2 OCPU ARM + 12 GB RAM, 2× micro AMD, 200 GB disco, 10 TB/mes | Permanente | Sí (física, no prepaga/virtual) | ⭐⭐⭐ **Ideal**: sobra todo; cron nativo + disco persistente | Sin stock ARM en regiones populares; posible reclamación de instancia inactiva (el cron diario la mantiene activa); sin soporte humano |
| 2 | **GCP e2-micro Always Free** | 2 vCPU compartidas, 1 GB RAM, 30 GB, 1 GB/mes egreso | Permanente | Sí | ⭐⭐⭐ **Adecuada**: RAM justa pero suficiente (corrida ≈ 200-300 MB); egreso ~50 MB/mes ≪ 1 GB | Solo 3 regiones de EE. UU. (latencia a Argentina/ABC mayor, no crítica); 1 GB RAM exige no acumular logs/otros servicios |
| 3 | **Azure B1s/B2ats v2** | 750 h/mes cada instancia + USD 200 (vence a 30 días) | 12 meses | Sí | ⭐⭐ **Temporal**: funciona, pero al año vence a tarifa estándar | Costo sorpresa al vencer; requiere recordar el vencimiento |
| 4 | **AWS (créditos)** | USD 200 (100 + 100) | 6 meses | Variable | ⭐ **Insuficiente**: puente temporal, no solución | Sin free tier EC2 permanente; mismo riesgo de vencimiento |
| 5 | **Render (PaaS)** | Web service 512 MB, 750 h/mes | Permanente | No | ⭐ **No apto como VPS**: duerme a los 15 min y no ofrece cron de proceso largo con disco persistente | El suspension/cold-start y la ausencia de disco persistente para `apd.db` rompen el modelo de corrida con estado; los "cron jobs" de Render tienen límites de free tier |
| 6 | **Fly.io** | USD 5/mes (3 machines, 5 GB volumen) | Permanente | Sí (tras 7 días) | ⭐⭐ **Posible pero frágil**: volumen persistente sí existe; hay que dockerizar y vigilar consumo | Si se pasa de USD 5 se factura el mes completo; requiere Dockerfile + `fly.toml`; RAM/escala limitada en free |
| 7 | **GCP Cloud Run (serverless)** | 2 M requests, 180k vCPU-s/mes, 1 GB egreso | Permanente | Sí | ⭐⭐ **Apto técnicamente** para "corrida a demanda" (job con trigger HTTP/scheduler), no como VPS | Requiere contenerizar; disco efímero por ejecución → habría que cambiar SQLite por Cloud SQL (no free) o subir la BD a un artefacto/bucket; egreso free muy bajo |

## Recomendación (orden de prueba)

1. **Oracle Cloud A1 (ARM)** — primera opción: recursos sobrados, permanente, cron nativo (`systemd timer`/`crontab`) y disco persistente sin cambios al proyecto. Mitigación del stock: probar varias regiones ("home region" se elige al crear la tenancy y no se puede cambiar; elegir una menos concurrida). El cron diario evita el reclaim por inactividad.
2. **GCP e2-micro** — plan B si no hay stock Oracle: permanente, tarjeta directa, puesta en marcha guiada muy simple. Cuidado con la RAM (1 GB): correr solo el scraper, logs con rotación.
3. **Fly.io** — tercer lugar si se prefiere PaaS y se acepta Docker: volumen persistente para la BD + `fly machine run` por cron o `supercronic` en el contenedor.
4. **Azure/AWS** — solo como puente temporal con fecha de vencimiento anotada.
5. **Render / Cloud Run** — descartados para este modelo de trabajo con estado (Render: sleep + sin disco; Cloud Run: disco efímero obliga a rediseñar la persistencia).

## Plan de migración propuesto (cuando se elija)

1. Instalar Python 3.11 + `requirements-prod.txt` + fuente del PDF (`fonts-dejavu-core` o equivalente).
2. Clonar el repo en el VPS; colocar `apd.db` (desde el último commit/artifact) en su ruta de trabajo.
3. `systemd` timer o crontab replicando la ventana actual (18:00–22:30 AR), con `journalctl` como reemplazo de logs de Actions.
4. Secretos: `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en un env file con permisos 600, fuera del repo.
5. Backup de la BD al repo (commit-back semanal/mensual, igual que el diseño de Actions) o a un artifact remoto, para no perder historial si el VPS muere.
6. Mantener el workflow de Actions como respaldo manual (`workflow_dispatch`) durante la primera semana de paralelo.

## Criterio de arranque

Decidir opción al confirmarse que Actions sigue sin ejecutarse de forma fiable tras la depuración del scheduler (ver `BACKLOG_GITHUB_ACTIONS.md`); la migración es independiente del diseño de persistencia acordado allí.

---

## Nota de revisión posterior (2026-12-22): escenario "solo enviar a Telegram"

Reevaluación si el uso del VPS se acota a la corrida diaria + envío del informe (sin Excel, sin exposición web):

- El egreso cae a ~15 MB/mes → la limitación de 1 GB/mes de GCP deja de importar: **GCP e2-micro sube a co-líder** con Oracle (RAM ya no es apretada sin pandas/Excel).
- **Cloud Run mejora mucho** en ese escenario (egreso liviano, proceso corto que muere), pero solo si la BD no vive en el VPS; el filtro principal sigue siendo la persistencia de `apd.db`.
- Render sigue descartado por estado; Fly/Azure/AWS sin cambios (sus riesgos son de cobro/vencimiento/Docker).
- Conclusión: ranking Oracle → GCP e2-micro se mantiene; solo cambiaría si se decide separar la BD del envío.

**Estado**: pendiente de revisión posterior, sin fecha definida.

---

## Decisión (2026-12-22): sin necesidad de VPS externo por ahora

El homeserver (192.168.1.200) viene ejecutando todos los reportes **al horario
exacto** (systemd timers 13:00/17:00/22:00 AR, verificado en `journalctl`) y el
equipo no tiene carga de trabajo relevante. Con eso:

- La migración a Oracle/GCP/Fly **queda en espera**: no hay motivación operativa
  actual (el problema a resolver era la falta de ejecución de Actions, ya
  resuelta por el homeserver como primario).
- Acciones queda reducido a cron único 21:17 AR + manual, como último respaldo
  (commit `a940702`).
- El backlog VPS se reabre solo si: el homeserver deja de estar disponible
  24/7, crece la carga (más distritos/docentes), o se necesita exposición
  externa. En ese caso la recomendación vigente sigue siendo Oracle A1 →
  GCP e2-micro.
