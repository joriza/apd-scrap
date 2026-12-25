# escuelas-excluidas

Exclusión de escuelas por docente (`escuelas_excluidas` en docentes/*.yaml).
Fuente: docs/BACKLOG_EXCLUSION_ESCUELAS.md (diseño aprobado; default
aplicado tras confirmación del usuario: la oferta excluida aparece en
CAÍDAS con motivo explícito).

## Specs

- S1: "Implemente el punto 4, para mi configuracion excluya las escuelas
  DM0457, MS0002 y MS0015" — implementar `escuelas_excluidas` y sembrar
  esas 3 escuelas en el YAML del docente 1 (Jorge Izaguirre).
- S2 (backlog): campo YAML `escuelas_excluidas: list[str]` opcional, default
  []; normalización a mayúsculas; validación: strings no vacíos, sin
  duplicados (ValueError). Invariante: solo restringe, nunca amplía.
- S3 (backlog, default elegido): filtro DENTRO de `evaluar` como causa
  nueva `CAUSA_ESCUELA_EXCLUIDA`, con precedencia máxima en `motivo_de`
  ("Escuela excluida"); la oferta queda en autorizadas/caídas del informe.
- S4 (backlog): comparación por la clave de escuela del embudo
  (`_clave_escuela`, últimas 6 letras): "0071MS0002" y "MS0002" son la
  misma escuela.
- S5 (backlog): una escuela excluida NO compite por solape/traslado (sale
  del embudo antes del bloqueo de ocupación).
- S6: pipeline pasa `escuelas_excluidas` del docente en ambos call sites
  (multi-docente; el legacy mono-docente no cambia — sin YAML no hay lista).
- S7: retrocompatibilidad: sin la clave en el YAML o lista vacía,
  comportamiento idéntico.

## Tasks

- T1 (S2): loader `escuelas_excluidas` + validación + tests RED→GREEN. commit: 62946c2
- T2 (S3-S5): `evaluar` con causa `CAUSA_ESCUELA_EXCLUIDA` + `motivo_de`
  + tests.
- T3 (S6): pipeline pasa la lista por docente (multi-docente). commit: 62946c2
- T4 (S1): seed docentes/1-izaguirre_jorge.yaml con las 3 escuelas. commit: dc64343
- T5: docs (cabecera docentes.py, ejemplo.yaml.example, backlog marcado
  implementado) + diferencial.

## Log

- L1 (usuario, verbatim): "Implemente el punto 4, para mi configuracion
  excluya las escuelas DM0457, MS0002 y MS0015".
- L2: fuentes de la lista de escuelas: ActosPublicos (EXCL congelada
  2026-12-18), domicilios de DD-consolidado/Adultos 2026. Default de
  diseño (caídas con motivo) confirmado por el usuario al aprobar el
  punto 4 sin objeción.
