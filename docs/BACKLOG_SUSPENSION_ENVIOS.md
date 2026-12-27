# Backlog: suspensión global de envíos

**Fecha**: 2026-12-27
**Estado**: aprobado para implementación (feature `suspension-global-envios`)

## Pedido (verbatim del usuario)

> Que la suspensión de envios pueda ser global, adicional al que elija cada docente.

## Decisión de precedencia (2026-12-27, elegida por el usuario)

**La global pisa a la particular.** Si la suspensión global está activa, ningún docente
recibe envíos, aunque su `activo` sea `true`. Gana la condición más restrictiva.

La suspensión particular (por docente) sigue funcionando de forma independiente dentro
de la operación normal.

## Mecanismo propuesto

- Nueva opción global en `config.yaml` (ej. `envios_suspendidos: false`, default `false`),
  validada como booleano estricto siguiendo el patrón existente (`traslados_activos`,
  `apd_scrap/config.py`).
- Cuando está activa, el pipeline de notificaciones omite todos los envíos y lo registra
  claramente en el log (un aviso por corrida, no por docente).
- `activo` por docente (`docentes/*.yaml`) conserva su comportamiento actual.

## Referencias

- Feature ODD: `odd/tasks/suspension-global-envios.md`
- Config actual: `apd_scrap/config.py` (validación booleano estricto)
- Docentes: `apd_scrap/docentes.py` (`activo` por docente)
