# Feature: suspension-global-envios

Suspensión global de envíos, adicional a la suspensión por docente.

## Specs

S1. Pedido del usuario (verbatim): «Que la suspension de envios pueda ser global, adicional al qu elija cada docente.»

S2. Nueva opción global de configuración `envios_suspendidos` (default `false`) en `config.yaml`, validada como booleano estricto siguiendo el patrón existente de `traslados_activos` en `apd_scrap/config.py` (error claro si no es booleano).

S3. Cuando `envios_suspendidos` es `true`, NO se envía ninguna notificación a ningún docente, aunque el docente tenga `activo: true`. La global pisa a la particular (decisión del usuario 2026-12-27: «La global pisa a la particular»). La condición más restrictiva gana: solo se envía si la global está habilitada Y el docente está activo.

S4. Cuando la global está activa, el log registra un único aviso claro por corrida indicando que los envíos están globalmente suspendidos (no un aviso por docente).

S5. La suspensión por docente (`activo: false` en `docentes/*.yaml`) conserva exactamente su comportamiento actual.

S6. Tests que cubren: (a) default `false` funciona igual que hoy; (b) valor no booleano produce error de validación con mensaje claro; (c) global `true` + docente `activo: true` = sin envío; (d) global `false` + docente `activo: false` = sin envío; (e) global `false` + docente `activo: true` = envío normal; (f) con global activa se registra el aviso único en el log. Verificar a través de la interfaz pública (pipeline/notificador), no de storage interno.

S7. Documentación: actualizar la ayuda/docs que describen la configuración (`docs/IMPLEMENTACION_CONFIGURACION.md` o el doc de configuración vigente) y un nuevo `docs/IMPLEMENTACION_SUSPENSION_GLOBAL.md` breve con decisión de precedencia.

## Tasks

- T1 (S2, S6b): validación de `envios_suspendidos` en Config + test de error no-booleano y default. Commit: feat(config).
- T2 (S3, S4, S5, S6): gate de envíos en el pipeline/notificador con precedencia global-pisa-particular + aviso único en log + tests. Commit: feat(envios).
- T3 (S7): documentación de configuración y feature. Commit: docs.

## Log

L1. 2026-12-27 — Usuario: «Agregue al backlog. Que la suspension de envios pueda ser global, adicional al qu elija cada docente. Lo que no tengo claro para este caso, cual debe pesar mas, si la general o la particular.»
L2. 2026-12-27 — Decisión de precedencia elegida por el usuario: «La global pisa a la particular» (gana la más restrictiva).
L3. 2026-12-27 — Usuario: «inicie con … 3. Seguir con la cola de features pendientes … recuerde realizar todo lo posible en sub agentes para preservar el contexto principal, y crear ramas por tarea». Rama de trabajo: `feat/suspension-global-envios`.
