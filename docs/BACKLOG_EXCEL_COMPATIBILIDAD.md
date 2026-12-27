# Backlog: compatibilidad con Excel — analizar si se conserva o se elimina

**Fecha**: 2026-12-27
**Estado**: pendiente de análisis
**Prioridad**: baja (no bloquea ninguna función activa)

## Pedido (verbatim del usuario)

> Anote en el backlog, analizar si vale la pena seguir guardando compatibilidad con excel y si no, eliminarlo.

## Contexto

- El PDF que se envía por Telegram se genera con `fpdf` desde `apd_scrap/reporte.py` y
  toma los datos de la BD directamente: **no depende del Excel**.
- El Excel es un export opcional al final del modo corrida completa
  (`apd_scrap/pipeline_run.py:128`, solo con `export_excel=True` / opción de CLI).

## Qué analizar

1. Uso real: si el Excel sigue siendo un reporte de consulta útil para el operador
   (frecuencia de generación, si se abre/consume) o si el PDF + BD alcanzan.
2. Alcance de la eliminación, si se decide quitar: `apd_scrap/exporters/excel_exporter.py`,
   `apd_scrap/exporters/formatters.py`, `export_excel`/`output_file` en `pipeline_run.py`
   y `cli/commands.py`, dependencia `openpyxl` en `requirements*.txt`, tests y docs
   asociados (incluido `docs/ARCHIVO_RAIZ.md` si referencia la salida).
3. Alternativa intermedia: mantener solo un formato de reporte (PDF) y quitar el resto.

## Decisión pendiente

Sin definir: conservar (con o sin simplificación) o eliminar la compatibilidad con Excel.
