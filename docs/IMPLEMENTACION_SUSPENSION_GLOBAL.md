# Implementación: suspensión global de envíos

Feature `suspension-global-envios` (ODD: `odd/tasks/suspension-global-envios.md`).

## Decisión de precedencia

**La global pisa a la particular** (decisión del usuario 2026-12-27): si
`envios_suspendidos: true`, no se envía ninguna notificación a ningún
docente, aunque el docente tenga `activo: true`. La condición más
restrictiva gana: solo se envía si la global está habilitada (no suspendida)
Y el docente está activo.

La suspensión particular (`activo: false` en `docentes/*.yaml`) conserva
exactamente su comportamiento actual: el docente inactivo se omite al
cargar los docentes.

## Configuración

En `config.yaml` (default `false`):

```yaml
envios_suspendidos: false
```

Se valida como booleano estricto en `Config.validate()`, siguiendo el
patrón de `traslados_activos`:

```text
ConfigError: Errores de configuración: envios_suspendidos debe ser booleano
```

## Comportamiento

- El gate se aplica al inicio de cada corrida en los modos con envío
  (`run_lectura` y `run_lectura_docentes`): con la global activa, los
  envíos quedan deshabilitados para toda la corrida (incluidos avisos de
  API caída, sin ofertas, timeout y reportes), sin afectar la generación
  local de PDFs.
- Se registra **un único aviso por corrida** en el log (no uno por
  docente): `Envíos globalmente suspendidos (envios_suspendidos: true)...`.
- Con el default `false`, el comportamiento es idéntico al anterior.

## Tests

`tests/test_suspension_global_envios.py` cubre S2-S6 vía interfaces
públicas (`Config`, `cargar_docentes`, `ScrapingPipeline`).
