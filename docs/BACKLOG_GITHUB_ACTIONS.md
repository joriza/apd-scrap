# Backlog: Alojamiento en GitHub Actions (corrida diaria)

Registrado: 2026-12-20 · Estado: **intención confirmada por el usuario** ("seguro que lo hacemos") · Pendiente de implementar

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
