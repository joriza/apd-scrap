# Puesta al día de meses cerrados: marzo a agosto 2026 (Merlo)

Registrado: 2026-12-22 · Estado: **COMPLETA** · Flujo aplicado: `docs/TAREAS_PROGRAMADAS.md`
("Flujo de puesta al día de un mes cerrado"), un mes por vez en orden inverso.

## Resultado por mes (validación final)

| Mes | Ofertas | DESIGNADA | RENUNCIADA | Anulada | Desierta | Activos sin designado |
|---|---|---|---|---|---|---|
| Agosto | 1304 | 1132/1132 (100%) | 64/64 (100%) | 93 | 15 (2 con ganador) | **0** |
| Julio | 358 | 292/292 (100%) | 23/23 (100%) | 16 | 27 (6 con ganador) | **0** |
| Junio | 1112 | 951/951 (100%) | 62/62 (100%) | 69 | 30 | **0** |
| Mayo | 1122 | 931/931 (100%) | 65/65 (100%) | 80 | 44 (7 con ganador) | **0** |
| Abril | 1693 | 1484/1484 (100%) | 64/64 (100%) | 123 | 25 (4 con ganador) | **0** |
| Marzo | 2651 | 2278/2278 (100%) | 127/127 (100%) | 225 | 20 (4 con ganador) | **0** |

Los conteos de DESIGNADA/RENUNCIADA varían levemente respecto del relevamiento
inicial de cada mes porque `--detectar-cambios` movió ofertas a Desierta que ya
tenían ganador (comportamiento documentado: la oferta se desierta después de la
designación; el ganador se conserva).

## Ejecución

- Pasadas de faltantes por mes: la API ya no expone listados de postulantes para
  las ofertas viejas — todas devolvieron "sin postulantes" (0 registros nuevos,
  0 errores). Las activas sin listado tienen `cuil_ganador` recuperado desde
  encabezados por el sincronizador (fix R3-005).
- `--detectar-cambios` + pasada final sobre `pendientes_cambio_estado.txt` por
  mes (~3 min cada uno, 66–68 procesadas, 141–147 postulantes nuevos, 0 errores).
- `REVISAR sin designado` distrital: **0** al cierre.

## Logs y archivos generados

- Logs: `merlo_agosto_detectar.log`, `merlo_agosto_final.log`,
  `merlo_julio_faltantes.log`, `merlo_julio_detectar.log`, `merlo_julio_final.log`,
  `merlo_junio_*.log`, `merlo_mayo_*.log`, `merlo_abril_*.log`, `merlo_marzo_*.log`.
- Listas: `pendientes_agosto.txt`, `pendientes_<mes>_faltantes.txt` (junio–marzo).

## Casos para revisión humana (ninguno bloquea)

1. **Ofertas activas sin listado de postulantes**: la API dejó de exponer el
   listado pero conservan ganador desde encabezados. Verificados: agosto
   (4198830, 4195713, 4229868), julio (4168308, 4173447). Los designados son
   consistentes; solo interesa si se quisiera reconstruir el listado completo,
   lo cual ya no es posible desde la fuente.
2. **Desiertas con ganador** (agosto 2, julio 6, mayo 7, abril 4, marzo 4):
   ofertas que ya tenían designado y pasaron a Desierta en el refresco. Si el
   usuario quiere auditar alguna (¿por qué quedó desierta teniendo ganador?),
   filtrar `estado='Desierta' and cuil_ganador is not null` por mes.
3. **Anulada/Desierta sin postulantes**: esperado; la API nunca los expuso para
   esos estados.

## Pendiente relacionado (backlog)

- Alternativa al scheduler de GitHub Actions (que no ejecuta por schedule):
  `docs/BACKLOG_VPS_GRATUITO.md` — evaluado, pendiente de decisión.
- Homeserver ya corre `--detectar-cambios` no; solo reportes. Si se quiere el
  refresco de estados de meses viejos en forma periódica, agregar un timer
  (ver `docs/SESION_2026-12-21.md` §2).
