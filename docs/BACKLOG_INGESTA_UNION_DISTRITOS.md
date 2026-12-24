# Backlog: ingesta regular sobre la unión de distritos de todos los docentes

> Pedido del usuario (2026-12-26): la ingesta regular debería tomar en cuenta
> los distritos que suman todos los docentes registrados, **aunque estén
> como inactivos** — todos los distritos declarados de los docentes.

## Regla de negocio

- La unión de `distritos_declarados` de todos los YAML activos en
  `docentes/` define el set de distritos a ingestar en la corrida regular.
- Se incluyen los distritos **inactivos** (declarados en la oblea pero
  desactivados en el YAML): la historia de estados es irrecuperable si no se
  ingesta desde el día uno; reactivar un distrito después no reconstruye el
  pasado (caso real: IGE 4450020/4450016, cuya etapa Publicada anterior al
  2026-12-21 no quedó registrada en `estado_historico`).
- NO se incluyen distritos que ningún docente tenga declarado (los otros
  ~120 de la provincia): consumo innecesario de la API sin aporte al servicio.

## Justificación

1. Costo marginal despreciable: ingesta incremental por distrito, segundos.
2. Los "inactivos" son transitorios (oblea = techo); sin huecos al reactivar.
3. Enriquecimiento y análisis (ganadores, postulantes) dependen de la
   completitud de `estado_historico` por distrito.
4. Coherente con la regla de alta: distritos vienen de la oblea (techo del
   docente); la ingesta cubre el techo de todos los docentes registrados.

## Diseño propuesto

### Estructura de niveles de la ingesta (definida 2026-12-26)

1. **Ofertas nuevas**: primer registro de ofertas no vistas — fija el inicio
   de su ventana en `estado_historico` (irrecuperable si se pierde). Hoy:
   `--incremental`.
2. **Ofertas existentes**: refresco de encabezado/estado de lo ya registrado
   (+ ganador si cambió). Hoy: `--detectar-cambios` →
   `pendientes_cambio_estado.txt`.
3. **Postulantes**: actualización por IGE con pausas anti-baneo. Hoy:
   `actualizar_postulantes.py --lista-iges`.

**Tiempos medidos/estimados** (unión de 3 distritos):

| Nivel | Estimado |
|---|---|
| 1. nuevas | ~1-3 s |
| 2. existentes | ~4-6 s (refresco completo MERLO medido: 3,0 s / 13.538 ofertas) |
| 3. postulantes | 0 s (sin pendientes) a ~5-15 min (pico, proporcional a IGE cambiados, ~2 s/IGE por pausas anti-baneo) |

**Decisión**: niveles 1+2 en UNA sola corrida (la misma respuesta de API
alimenta ambos; separarlas duplica llamadas y crea el estado intermedio
peligroso "existentes actualizadas sin registrar nuevas"). La separación es
solo conceptual/métrica (nuevas vs cambiadas vs postulantes: tres números
que alimentan la validación E). Nivel 3 encadenado: corre solo si el archivo
de pendientes tiene IGE a revisar.

### Modo `--docentes-ingesta`
   - Lee `docentes/*.yaml`, calcula la unión de `distritos_declarados`
     (activos + inactivos, código normalizado a mayúsculas).
   - Corre la ingesta incremental por cada distrito de la unión
     (reutiliza el loop de `pipeline.run()` con `--incremental`).
   - Log de arranque: `"Ingesta regular: distritos MERLO, MORENO,
     ITUZAINGO (unión de 2 docentes)"`.
2. Complementa la tarea programada (cron/tarea Windows) discutida en
   `docs/BACKLOG_SEGURIDAD_TELEGRAM.md` (token) y el plan VPS: la
   programación diaria queda amarrada a los YAML — alta un docente nuevo →
   su distrito entra a la ingesta siguiente sin tocar la tarea.
3. Interacción con la programación: mientras el sistema corra en la PC
   local, tarea de Windows diaria con `--docentes-ingesta`; al migrar a VPS,
   cron con el mismo comando.
4. Consideración estacional: durante el pico (marzo-abril) evaluar dos
   corridas diarias alineadas con los cierres APD (7:30 y 10:30); en temporada
   baja, una basta.

## Tests

- Unión correcta con docentes activos + distritos inactivos.
- Distrito duplicado entre docentes se ingesta una sola vez.
- YAML sin `distritos_declarados` no rompe la unión.
- Corrida incremental por distrito (no re-descarga lo existente).

## Relacionado

- `docs/ALTA_DOCENTE_TELEGRAM.md` (alta por oblea: distritos = techo).
- Memoria: `oblea-fuente-verdad-materias`, `oblea-anio-listado-manual`.
- La lectura multi-docente (`--docentes --lectura`) sigue usando solo los
  distritos ACTIVOS de cada docente para los informes — esta feature es solo
  para la INGESTA (historia), no cambia los envíos.
