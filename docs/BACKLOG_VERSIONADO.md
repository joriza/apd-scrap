# Backlog: versión del proyecto y reintentos crecientes con API caída

> Estado (2026-12-27): **Pendiente 1 HECHO** — `v2.0.0` + hash corto en pie
> del PDF, copete de Telegram y `--version` (commit `4804227`; tests
> `tests/test_version.py`). **Pendiente 2 HECHO** — reintentos crecientes de
> la corrida completa (commits `0dc6287`/`494ccdd`; tests
> `tests/test_lectura.py` y `tests/test_config.py`).

## Pendiente 1 (pedido del usuario, 2026-12-21)

> necesito tener un numero de version en el proyecto, suele tener muchos
> cambios y no se a que version pertenecen los reportes, así mismo es
> posible versionarlo en git?

### Análisis a realizar

1. **Número de versión visible en los reportes**: que el PDF y el copete
   de Telegram indiquen la versión (ej. `v1.4.2`) para saber a qué código
   corresponde cada reporte.
2. **Fuente de verdad de la versión**: alternativas a evaluar —
   - `__version__` en el paquete + CHANGELOG.md manual.
   - Versionado por tags de git (`git describe --tags` o `setuptools-scm`):
     la versión sale del último tag + hash corto del commit, sin tocar
     archivos en cada release.
   - Incluir también el hash corto del commit en el pie del PDF
     (`Generado: ... — v... (commit abc1234)`) para trazabilidad exacta.
3. **Dónde inyectarlo**: `apd_scrap/__init__.py` → lo lee `reporte.py`
   (pie del PDF), `utils/telegram.py` (copete) y `--version` en la CLI.
4. **Convención**: SemVer (MAJOR.MINOR.PATCH) y tags `vX.Y.Z` en main;
   el deploy automático del homeserver (apd-update.timer) queda vinculado
   al commit/tag en el log de cada corrida.

## Pendiente 2 (pedido del usuario, 2026-12-21) — HECHO

> El reporte es al momento de ejecucion, es stateless. Solo queda
> implementar reintentos crecientes hasta cierto limite cuando la api
> este caída.

### Contexto

- Hoy el scraper ya reintenta con backoff fijo dentro de una misma corrida
  (`apd_scrap` tiene mecanismo de reintentos, ver docs/IMPLEMENTACION_REINTENTOS.md).
- El aviso por Telegram de "API no respondió tras reintentos" ya está
  implementado (commit `4210a5b`).
- Los timers del homeserver disparan a horas fijas (13:00, 17:00, 22:00 AR);
  si la API está caída en ese momento, la corrida avisa y termina.

### Análisis a realizar

1. **Reintentos crecientes**: cuando la API no responde, volver a intentar
   la corrida completa con espera creciente (ej. 5 min → 15 min → 30 min)
   hasta un límite total (ej. 60-90 min), no solo los reintentos internos
   de HTTP que ya existen.
2. **Dónde implementarlo**: opciones —
   - En el servicio systemd (`Restart=` con `RestartSec` creciente no es
     nativo: systemd repite el mismo delay).
   - En el propio flujo (`main.py --lectura`): bucle con sleeps crecientes
     alrededor de la corrida, con límite configurado en `config.yaml`.
   - Con un timer adicional de reintento que se activa si la corrida primaria
     falla (systemd `OnFailure=`).
3. **Interacción con el aviso de Telegram**: el aviso "API no respondió"
   debe salir solo al agotar TODOS los reintentos crecientes (no en cada
   intento fallido), y cada reintento que progresó debería loguearse para
   no confundir corridas.
4. **Cupo**: sin límite práctico (es ejecución local en el homeserver), el
   límite es solo por tiempo total razonable para no solapar la corrida
   siguiente del timer.
