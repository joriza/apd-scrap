# design-block-b — documentación de hallazgos B2–B8

Documentación de los hallazgos B2–B8 de la auditoría de diseño del 2026-12-27, con disposición "solo documentar" (sin cambios de código). B1 queda pendiente de decisión del usuario.

## Specs

- S1: «pase a B2-B8» — documentar B2–B8 con evidencia actual y acción recomendada, sin modificar código de producción.
- S2: B2–B8 quedan en `docs/DISENO_BLOQUE_B.md` con evidencia `path:línea`; B1 y Bloque C se referencian como fuera de alcance.

## Tasks

- T1 [S1, S2] docs/DISENO_BLOQUE_B.md con B2–B8 (evidencia actual tras Bloque A) → commit pendiente
- T2 [S2] verificación: sin cambios de código; suite no requerida (solo docs)

## Log

- L1 (usuario, verbatim): «pase a B2-B8»
- L2: Sin cambios de código: solo `docs/DISENO_BLOQUE_B.md` y este documento. B1 (`ingesta.py`/`stateful.py` sin cablear) sigue pendiente de decisión.
- L3: Cierre de sesión documentado en `docs/SESION_2026-12-26_bloques_ab.md`. Commit `5bc35ac`. Revisión nativa `review-250b1c754c1ffd92` (target `sha256:0c84fd5f…20982`) quedó en `reviewing` bloqueada por 429 code 1308 del revisor `zai/glm-5.3-flash`; retomar con STATUS fresco cuando haya cuota o se cambie el perfil de revisores. B1 sigue pendiente de decisión del usuario.
