# Preparación para publicar el proyecto en GitHub

Registrado: 2026-12-20 · Rama: `261220-preparacion-publicacion` · Estado: checklist para la limpieza previa al hosteo

## Objetivo

Publicar apd-scrap como repositorio público en GitHub, ejecutable también
por GitHub Actions (ver `docs/BACKLOG_GITHUB_ACTIONS.md`).

## Checklist antes de publicar (decisión y acción del usuario)

### 1. Datos personales: `apd.db` NO debe publicarse

- `apd.db` está **trackeada** en el repo y contiene datos reales de
  postulantes y docentes (CUIL, apellidos y nombres, puntajes). Publicarla
  en un repo público expone datos personales — **retirarla del repo**:
  ```bash
  git rm --cached apd.db          # la des-trackea, conserva el archivo local
  ```
  y descomentar `*.db` en `.gitignore` (línea 37, hoy `#*.db`).
- La BD se preserva localmente; para Actions, el commit-back semanal de la
  BD (backlog) requiere **repo privado** o un almacenamiento externo —
  decisión ya anotada como abierta en el backlog.
- Nota: retirar el archivo del HEAD no borra el historial: en commits
  anteriores sigue la BD con esos datos. Si eso es inaceptable, la opción
  es arrancar el repo público sin historial (nuevo repo) o limpiar el
  historial (git filter-repo). Decisión del usuario.

### 2. Secretos

- `.env` ya está ignorado (nunca commitear: contiene `TELEGRAM_BOT_TOKEN`).
- El token del bot quedó expuesto en chat durante pruebas — tarea
  "renovar token" anotada en el backlog (riesgo bajo mientras sea uso
  personal; obligatorio antes de producción).
- En Actions, los secretos van en **Settings → Secrets** (`TELEGRAM_BOT_TOKEN`,
  `TELEGRAM_CHAT_ID`), nunca en el repo.

### 3. Archivos generados

- Los Excel/PDF de salida (`*Ofertas-APD.xlsx/.pdf`) ya están cubiertos por
  `.gitignore` (`*.xlsx`) — agregar `*.pdf` de salida si se generan en la
  raíz. Los PDFs de prueba locales (`261220-*.pdf`) se pueden borrar.
- Logs (`*.log`, `test_*.log`) ya ignorados.
- `zz-no-utilizados/` contiene los scripts de simulación oficiales
  (Excel/PDF/embudo): **se publican**; los archivos históricos (`output*.json`,
  logs viejos) pueden limpiarse a criterio del usuario — el Log L10 aclara
  que los Excel históricos no deben eliminarse de local.

### 4. Documentación para quien llegue al repo

- `README.md` ya cubre instalación, uso, exportación y formato de salida
  (sección "Simulación del embudo — formato de salida default").
- Docs de reglas y backlog: `docs/RELACION_ACTOSPUBLICOS.md` (Log L1–L13),
  `docs/BACKLOG_GITHUB_ACTIONS.md` (hosteo + entrega de informes).
- Pendiente cuando se publique: LICENSE si se quiere licencia formal
  (hoy no hay).

## Estado de las ramas al 2026-12-20

- `main` → `71a1db6` (L13: sincronización embudo_actos v3 exacta).
- `261220-informe-pdf-telegram` → notificador Telegram + PDF + parser v3
  (merged a main).
- `261220-preparacion-publicacion` → esta documentación (rama actual).
- Sin commitear por decisión: `apd.db` (datos personales), `.env.example`
  (bloqueado por política de seguridad), PDFs de prueba locales.

## Próximos pasos sugeridos

1. Usuario ejecuta la limpieza (punto 1 y 3).
2. Validar corrida limpia en un clon fresco: `pip install -r
   requirements-prod.txt` + `python main.py`.
3. Primera corrida en GitHub Actions según backlog (validar TLS legacy en
   el runner ubuntu).
