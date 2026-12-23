# Preparación para publicar el proyecto en GitHub

Registrado: 2026-12-20 · Rama: `261220-preparacion-publicacion` · Estado: **limpieza de historial ejecutada** (2026-12-20) — ver sección "Régimen de la base de datos"

## Objetivo

Publicar apd-scrap como repositorio público en GitHub, ejecutable también
por GitHub Actions (ver `docs/BACKLOG_GITHUB_ACTIONS.md`).

## Régimen de la base de datos (2026-12-20, ejecutado)

Limpieza de historial realizada en tres partes:

1. **Ramas antiguas eliminadas** (8 locales + sus pares remotas, incluida
   `feat/show-latest-offers-*`) + `gc --prune=now --aggressive`:
   `.git` 3,0 GB → 47 MB.
2. **`git filter-repo --path apd.db --invert-paths`**: 0 versiones de la
   BD en todo el historial (antes 12 blobs / 523 MB). `.git` final: **19 MB**.
   Remoto re-alineado por el usuario con push `--force` (filter-repo
   des-configura `origin`; volver a agregar y pushear a mano).
3. **Régimen vigente**: `apd.db` vive SOLO local, ignorada (`*.db` en
   `.gitignore`). Respaldo/versionado por **dump SQL comprimido**:
   ```bash
   python -c "import sqlite3;open('apd_dump.sql','w',encoding='utf-8').write('\n'.join(sqlite3.connect('apd.db').iterdump()))"
   # luego comprimir: apd_dump.sql.gz (11,5 MB con gzip -9; la BD es 60 MB)
   # restaurar: leer el dump y ejecutar con executescript sobre una BD vacia
   ```
   El dump de texto delta-comprime bien en Git/Actions; el binario SQLite no.
   Referencia: `docs/BACKLOG_GITHUB_ACTIONS.md` (artefactos de la corrida
   diaria).

## Checklist antes de publicar (decisión y acción del usuario)

### 1. Datos personales: `apd.db` NO debe publicarse

- **RESUELTO (2026-12-20)**: la BD y sus 12 versiones históricas fueron
  retiradas de todo el historial con `git filter-repo`; `*.db` ignorado.
  El punto queda como registro de la decisión.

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

## Licencia (aclaración 2026-12-22)

Sin archivo LICENSE, el código público queda bajo "todos los derechos
reservados" implícitos: nadie puede legalmente reutilizarlo, aunque puede
leerlo. Opciones:

- **MIT (recomendada)**: texto corto, permite usar/copiar/modificar con
  atribución. Adecuada para una herramienta pública de un docente.
- Apache-2.0: igual que MIT más cláusula explícita de patentes y NOTICE;
  más texto, útil si hay riesgo de patentes (no es el caso).
- GPL-3.0: copyleft — quien reutilice debe publicar derivados con la misma
  licencia. Elegir solo si se quiere forzar eso.

La licencia de CÓDIGO no cubre los DATOS: `apd.db` contiene datos públicos
de ABC (Provincia de Buenos Aires); si se publica la BD, conviene citar la
fuente y no imputarle al repo derechos sobre esos datos.

Decisión pendiente del usuario: crear LICENSE (MIT sugerido) en el momento
de publicar el repo.
  (hoy no hay).

## Estado de las ramas al 2026-12-20 (post-rewritura)

- `main` → `cb14d0f` (L13) — reescrita sin apd.db, forzada al remoto.
- `261220-informe-pdf-telegram` → mismo árbol que main, sin apd.db.
- `261220-preparacion-publicacion` → esta documentación (rama actual).
- Remoto: solo estas 3 ramas; el resto eliminado del histórico.
- Sin commitear por decisión: `apd.db` (solo local), `.env.example`,
  PDF/Excel de prueba locales.

## Próximos pasos sugeridos

1. Usuario ejecuta la limpieza (punto 1 y 3).
2. Validar corrida limpia en un clon fresco: `pip install -r
   requirements-prod.txt` + `python main.py`.
3. Primera corrida en GitHub Actions según backlog (validar TLS legacy en
   el runner ubuntu).
