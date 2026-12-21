# Backlog: versionado del proyecto

## Pendiente (pedido del usuario, 2026-12-21)

> necesito tener un numero de version en el proyecto, suele tener muchos
> cambios y no se a que version pertenecen los reportes, así mismo es
> posible versionarlo en git?

## Análisis a realizar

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
