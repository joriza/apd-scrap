# Archivos y scripts en la raíz del repositorio

Estado al 2026-12-23, tras la auditoría de diseño (H8). La raíz mezcla el
paquete con artefactos generados y utilidades sueltas; este documento deja
asentado qué es cada cosa y qué queda pendiente.

## Artefactos generados (no versionados)

Los siguientes se generan por corrida y dejaron de versionarse (fueron
removidos del índice; las copias locales quedan en disco, ahora cubiertas
por `.gitignore`):

- `pendientes_*.txt` — listas de IGEs para `--lista-iges`, escritas por
  `--detectar-cambios` y por los flujos de puesta al día de cada mes.
- `iges_*.txt` — listas de reparación (flujo U+FFFD).
- `output_*.json` — descargas crudas de la API (`save_to_json`).
- `*.log`, `*.xlsx`, PDFs `*-Ofertas-APD.*` — logs, exportaciones y reportes.

Borrarlos es seguro: se regeneran. No confundir `apd.db` (persistente) ni
`backups/` (versionado por el flujo semanal al repo privado).

## Scripts sueltos en la raíz

| Script | Estado |
|---|---|
| `main.py` | Entrypoint del paquete (adapter de CLI). Vive en la raíz por convención del proyecto. |
| `actualizar_postulantes.py` | Utilidad de lotes de postulantes (usada por los flujos de puesta al día de `docs/TAREAS_PROGRAMADAS.md`). Código vivo, en uso. |
| `reparar_ufffd_ventana.py` | Reparación one-off de la ventana U+FFFD (2026-12-20). Su flujo quedó documentado en `docs/MAPA_REPARACION_UFFFD.md`; el script se conserva como herramienta de contingencia. |
| `setup_dev.py` | Preparación de entorno de desarrollo. |

Deuda conocida: mover los scripts reutilizables a `scripts/` y dejar en la
raíz solo `main.py`. Pendiente de decisión para no romper rutas de los docs
y tareas programadas que los invocan por ruta relativa.
