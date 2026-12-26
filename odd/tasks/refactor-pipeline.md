# Refactor pipeline.py (C4)

## Specs

- S1: `pipeline.py` deja de ser un hub monolítico: los orquestadores por modo se extraen a módulos propios y `pipeline.py` queda como fachada fina que reexporta la API actual.
- S2: La API pública no cambia: `main.py` sigue importando `ScrapingPipeline`, `run`, `run_lectura`, `run_lectura_docentes` desde `apd_scrap.pipeline` (imports existentes intactos).
- S3: La suite completa (599 tests) pasa sin modificaciones de comportamiento; los tests que referencian símbolos movidos siguen pasando por la fachada.
- S4: Los logs/outputs de una corrida no cambian (mismos mensajes, mismos archivos).

## Tasks

- T1 [S1,S2] Mapear símbolos de pipeline.py y definir módulos destino (orquestadores por modo).
- T2 [S1,S2,S3] Extraer orquestador de lectura (`run_lectura`) a módulo propio.
- T3 [S1,S2,S3] Extraer orquestador docentes (`run_lectura_docentes`) a módulo propio.
- T4 [S1,S2,S3] Dejar `pipeline.py` como fachada (reexports) y verificar main.py sin cambios.
- T5 [S3,S4] Suite completa en verde + verificación funcional de paths (data/).

## Log

- L1 (2026-12-27): "ok. ejecute" el plan b/c; C4 pendiente. Plan acordado: extraer orquestadores por modo, pipeline como fachada fina, después de higiene y defecto de tests. Usuario aprobó continuar ("si. continue").
- L2 (2026-12-27): T1–T4 completadas. Evidencia commit `525ce2c`:
  - `pipeline.py` 873→37 líneas (fachada: reexports + composición de mixins).
  - Nuevos: `pipeline_core.py` (150, CoreMixin + `iges_con_cambio_estado` + `_NullContext`), `pipeline_lectura.py` (219), `pipeline_docentes.py` (381), `pipeline_run.py` (150).
  - Contrato preservado (S2): `main.py` sin cambios; re-exports deliberados de `Notificador`, `time`, `DatabaseConnection` como locus de parcheo de tests.
  - S3: 599 passed; LSP 0 diagnósticos en los 5 archivos; ruff limpio.
  - Notas de implementación: mixins heredan `CoreMixin` para resolución de atributos; `_log_validador` vive en CoreMixin (usado por lectura y run); `Notificador` se resuelve vía fachada en `_notificador_para` (tests lo parchean ahí).
- T5 (verificación funcional S4): raíz sin artefactos tras suite completa (defecto corregido antes, commit `3d86f73`); paths efectivos en `data/` verificados en la ronda de higiene.
