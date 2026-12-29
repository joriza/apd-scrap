# Relación con ActosPublicos y paquete común del embudo

Fecha: 2026-12-20 · Decisión y análisis completos en el repo ActosPublicos: `analisis_relacion_apd.md` (rama `261219-analisis-relacion-fusion`). Este documento registra, del lado de apd-scrap, lo acordado y lo que implica para este proyecto.

## Decisión

**Dos proyectos con dominio común**: el embudo de elegibilidad (P0-P3, franjas/solapes, traslados/bandas, combinaciones) se extrae como subpaquete instalable `embudo_actos/` **dentro del repo ActosPublicos**, que es donde ya vive testeado y estable. apd-scrap lo consume mediante **instalación editable**:

```
pip install -e D:/Desarrollo/ActosPublicos
```

Consecuencia clave pedida por el usuario: **si el embudo cambia, ambos proyectos lo usan de la nueva forma al instante**, sin versión intermedia (editable en la máquina de desarrollo; `git+…@vX` con tag solo si hubiera máquina remota).

## Contexto de negocio (por qué existe el punto de contacto)

- **ActosPublicos** procesa los actos de titularización con origen hoja Google: **Destino Definitivo (DD)**, fin de año (2ª etapa) y **Titular Interino (TI)**, pre-ciclo lectivo (1ª etapa). Mismo embudo, misma fuente.
- **apd-scrap (este proyecto) es APD**: ofertas **durante todo el año**, origen **API REST** de ABC (`apd.oferta.encabezado`), con datos adicionales (p. ej. **fecha de finalización variable por curso**) y **historial obligatorio por ingesta** (SQLite `ofertas`/`estados`/`postulantes`) porque atributos de fechas anteriores pueden cambiar y requerir tratamiento distinto.
- El **punto de contacto** es el embudo: el criterio de selección de elegibles es el mismo; lo que difiere es origen, cadencia y presentación.

## Implicaciones para apd-scrap

1. **Dependencia unidireccional**: apd-scrap → `embudo_actos`. Este proyecto **nunca** será importado por ActosPublicos.
2. El embudo es un paquete **puro** (sin I/O, sin Excel, sin SQLite): la ingesta API y el historial SQLite quedan íntegramente aquí; el paquete recibe datos normalizados y devuelve elegibles + caídas con causa + combinaciones.
3. El `Curso` de entrada admite **campos extra opcionales** (passthrough, p. ej. `fecha_fin`): lo que el embudo no usa no se pierde.
4. Las causas de caída son **tipadas** (enum); alineado con el refactor de excepciones de este repo.
5. Los tests del embudo (`prueba_regla_ocupacion`, `prueba_sesiones_celda`) viajan con el paquete y corren para ambos consumidores.

## Contenido del paquete común

| Módulo | Fuente actual | Nota |
|---|---|---|
| `modelo` | NamedTuples del pipeline de ActosPublicos | `Curso` con passthrough de extras |
| `franjas` | `horarios.py` | sesiones, solapes, hueco, separación mínima |
| `traslados` | lógica de `coords.py` | haversine, bandas, anclas — **datos inyectados**, no empaquetados |
| `filtro` | P2/P3 + política de ocupación | causas tipadas |
| `combinaciones` | compat/par_viable/catalogo | determinista, sin openpyxl |
| `correcciones` | mecanismo de `correcciones.py` | datos por proyecto |

El embudo es **determinista** (misma entrada → misma salida, sin aleatoriedad; verificado con regeneración desde cero idéntica celda a celda el 2026-12-20). La variabilidad proviene solo de los datos de entrada (web/API).


### Ingesta histórica y filtrado en lectura (2026-12-20)

- **Toda la ingesta va a la base a modo de histórico**: no se descarta nada por no ser elegible. Muchas ofertas no pasan el filtro de elegibles — eso las excluye solo de la *vista de elegibles*, nunca de la base.
- **El filtro de elegibles es de lectura, no de ingesta**: se aplica al consultar (asignatura autorizada + estado Publicada + fecha_fin vigente), nunca al guardar. La base conserva la verdad completa; los criterios pueden cambiar sin re-ingestar.

### Pendientes futuros registrados

- **Histórico de cambios en la tabla `ofertas`** (pendiente, aún no implementar): versionar por ingesta los cambios de estado/atributos (hoy `INSERT OR REPLACE` conserva solo el último valor conocido). Por ahora solo importan las ofertas `Publicadas` — la necesidad real de versionado aparece cuando se quiera saber el estado anterior y cuándo cambió.

### Proceso principal APD (diseño, 2026-12-20)

- **Flujo**: consultar activas de UN distrito (primero solo el default, MERLO) → filtrar autorizadas → mandar al embudo. Las demás llamadas a la API (historial completo) quedan para después.
- **Escala**: temporada alta puede tener ~6000 ofertas solo en Publicada, más el resto de estados. Dos riesgos: respuesta truncada y memoria.
- **Estrategia acordada (a implementar)**: filtrar server-side por estado (`fq=descdistrito:X AND estado:Publicada`); paginar con `start`/`rows` en lotes (dato empirico del usuario: hasta ~5000 filas sin problemas; punto de partida sugerido: 2000 por llamada, tamano exacto a evaluar/testear despues) procesando cada lote antes de pedir el siguiente (memoria acotada); verificar `len(docs)` por lote contra `numFound` y error tipado si difiere; el rate limiter y los reintentos existentes cubren el aumento de llamadas. `cursorMark` solo si la escala creciera.
- **Estado actual (problema)**: `fetch_all_records` pide TODO en una sola llamada (`rows=total`, hoy sin paginación) y solo loguea en debug la diferencia entre docs recibidos y numFound.

### Regla de ocupacion ajustada (2026-12-20)

- **Solape de horarios es excluyente SIEMPRE**, incluso contra franja ocupada de la misma escuela.
- **Misma escuela = sin traslado**: terminar y empezar a la misma hora es viable (empalme); no se exige gap.
- **Escuela distinta**: gap >= 30 min (traslado uniforme; luego real por par de sedes).
- Pendiente de sincronizar en `ActosPublicos/horarios_ocupados.md` (fuente unica de la regla) al extraer `embudo_actos`.

### Prueba de simulacion del embudo (2026-12-20)

- Caso: fecha_fin 2026-03-16T07:30Z, 294 ofertas simuladas como Publicadas, 45 con asignatura autorizada (19 codigos).
- Resultado con regla ajustada: **13 elegibles, 32 caidas** (20 solape escuela distinta, 9 traslado < 30 min, 3 solape misma escuela, 1 horario ilegible "17:10 a 16:10").
- Parser de horarios: tolero variantes reales (9_.20, 12.50 sin "a", Hs/HS, tabulaciones); solo 1/45 ilegible. Evidencia para `embudo_actos`.

### Simulaciones del embudo con datos reales (2026-12-20, cierre)

7 corridas sobre la BD (fecha_fin x distrito Merlo, ofertas simuladas como Publicadas, filtro de autorizadas antes del embudo, reglas vigentes aplicadas manualmente):

| Fecha fin | Autorizadas | Elegibles | Caidas |
|---|---|---|---|
| 2026-03-16 | 19 | 2 | 17 |
| 2026-03-30 | 22 | 6 | 16 |
| 2026-03-17 | 17 | 7 | 10 |
| 2026-03-27 | 32 | 10 | 22 |
| 2025-03-28 | 22 | 10 | 12 |
| 2025-03-21 | 10 | 1 | 9 |
| 2025-08-06 | 6 | 1 | 5 |
| **Total** | **128** | **27** | **91** |

Hallazgos para `embudo_actos` (corpus de tests):
- Casos cubiertos: empalme misma escuela viable, cadena de 3 cursos (PCT-FQA/LTE-APE en MT0002, 2026-03-27), par viable misma escuela (IAF+FCM MS0084, 2026-03-17), traslados marginales (gaps 0-25 min), full-time excluyentes, ambos ciclos (2025/2026).
- Datos sucios detectados: horario invertido ("17:10 a 16:10", ige 3886934) y hora invalida ("12:00-45:00", ige 3184141) -> deben caer como CAUSA_ILEGIBLE.
- Parser de horarios: tolera variantes reales (9_.20, "12.50" sin "a", Hs/HS, tabulaciones); solo 2/128 ilegibles reales.
- Requisito: reportar TODAS las causas de caida por oferta, no solo la primera (caso MME 3157155 con dos causas).
- Patron general: franjas matinales LUN/MAR (MS0005) y vespertinas MIE/JUE/VIE (MT0003) concentran las caidas; sobreviven huecos de la grilla.

## Orden de migración acordado

1. Terminar el refactor de apd-scrap (separación de responsabilidades) — en curso.
2. Extraer `embudo_actos/` con sus tests dentro de ActosPublicos; ActosPublicos se vuelve instalable (pyproject).
3. ActosPublicos consume su propio paquete con **verificación diferencial 0 diff** contra los vivos vigentes.
4. apd-scrap consume el paquete sobre la ingesta API, con historial.

## Lista de asignaturas APD

Pendiente: el usuario aportará la lista de asignaturas a revisar (mucho más amplia que la de DD).

### Semántica de filtrado decidida (2026-12-20)

- **ige ≡ número de referencia de ActosPublicos**: mismo concepto, entero; en APD los valores son de mayor tamaño.
- **CUPOF = clave de continuidad (hallazgo 2026-12-29, ver L14)**: la trayectoria completa de un cargo entre APD y el acto público se cruza por `cupof` (misma asignatura en ambas columnas). Nunca por ige (efímero por oferta diaria) ni escuela+materia (ambigua entre cargos). "Desierta" no es terminal: el cargo se república. Caso verificado: ELI/MS0005, CUPOF 409713 y 409603, de suplencias 2025 (ART) a vacantes permanentes del acto TI (tipo "Fallecimiento").
- **Filtro duro ANTES del embudo**: al embudo no ingresan materias no autorizadas, nunca. No es preferencia: en varios casos el usuario no está autorizado a elegirlas, por lo que no compiten realmente por celda/ocupación — excluirlas es la semántica correcta, no una pérdida de contexto.
- **Prioridad de las listas**: primero *asignaturas autorizadas* (conjunto de códigos que el usuario aportará), luego *preferencia* (marcar las que le gustan o al menos no le disgustan). La autorización decide qué entra al embudo; la preferencia ordena/destaca dentro de los elegibles.
- **Condición necesaria de elegibilidad (2026-12-20)**: el estado actual de la oferta debe ser `Publicada`; una oferta con otro estado no es elegible aunque pase todos los filtros (asignatura autorizada, etc.). La autorización filtra el universo; el estado decide la vigencia.
- **Semántica de fecha_fin**: indica hasta qué fecha hay tiempo de solicitar la oferta — es plazo de solicitud, no atributo de ocupación. En los datos de APD los candidatos a mapear son `finoferta` (fin de vigencia) y `supl_hasta` (teórico 9999-12-30); a confirmar con más casos, el patrón observado apunta a `finoferta`.
- **Estado de la preferencia (2026-12-20)**: temporalmente toda la lista autorizada cuenta también como "me gusta" (simplificación del usuario); las que no le gustan quedaron fuera del listado pasado. Cuando aporte las marcas reales, se separan en `asignaturas_preferidas`.
- **Lista recibida (2026-12-20)**: 246 códigos autorizados, persistidos en `apd_scrap/database/schema.py` (constante `ASIGNATURAS_AUTORIZADAS`, fuente de verdad) y sincronizados a la tabla `asignaturas_autorizadas` (SQLite, `codigo TEXT PRIMARY KEY`) por `populate_asignaturas()`. Cambia ~1 vez al año; actualizar la constante y repoblar. Verificado: EIN ∈ lista, CCD ∉ lista.

## Log

- L1 (2026-12-20): decisión registrada — dominio común, embudo alojado en ActosPublicos, consumo editable desde apd-scrap (revisión del usuario sobre la propuesta inicial de alojarlo en apd-scrap).
- L2 (2026-12-20): aclaraciones del usuario — ige ≡ número de referencia (entero, mayor tamaño); filtro duro previo al embudo por asignaturas autorizadas (no autorizadas nunca ingresan, no compiten); luego marcado de preferencia (gustan/no disgustan). Agrupamiento por fecha_fin con varias asignaturas de interés por fecha es compatible: la unidad del embudo es el Curso (ige), fecha_fin es atributo passthrough, no clave.
- L3 (2026-12-20): listado de 246 códigos autorizados recibido y persistido (constante + tabla asignaturas_autorizadas, commit b82dffe). La lista también vale como "me gusta" temporalmente (simplificación). Pendiente: marcas de preferencia reales y wiring del filtro al consumir embudo_actos.
- L4 (2026-12-20): condición de elegibilidad — estado actual = Publicada es necesario, además de asignatura autorizada. fecha_fin = plazo hasta el cual se puede solicitar la oferta (no atributo de ocupación).
- L5 (2026-12-20): toda la ingesta se guarda como histórico; el filtro de elegibles aplica en lectura (consulta), no en ingesta — no descartar nada por no ser elegible.
- L6 (2026-12-20): anotado para el futuro — histórico de cambios en la tabla ofertas (versionado por ingesta); por ahora solo importan las ofertas Publicadas.
- L7 (2026-12-20): diseño (lote inicial sugerido: 2000, empírico: hasta ~5000 sin problemas; punto dulce a testear) del proceso principal (distrito default, filtrar autorizadas, embudo) con estrategia de paginación y verificación de truncado; sin implementar aún (modo análisis).
- L8 (2026-12-20): regla ajustada por el usuario — solape excluyente SIEMPRE (misma escuela incluida); misma escuela sin traslado; escuelas distintas gap >= 30 min. Simulación con 45 autorizadas de una fecha: 13 elegibles, 32 caídas.
- L9 (2026-12-20): cierre de validación — 7 simulaciones del embudo con datos reales (128 autorizadas, 27 elegibles, 91 caídas), corpus de tests documentado para embudo_actos. Modo análisis; sin cambios de código en esta fase.
- L10 (2026-12-20): re-simulación scripted de la fecha 2026-03-27 (Merlo, ofertas simuladas Publicadas) con `zz-no-utilizados/simulacion_embudo.py` — resultado 34 autorizadas, 5 elegibles, 29 caídas (solape distinta 20, traslado < 30 min 7, ilegible 2) vs corrida manual 32/10/22. Hallazgo: las corridas manuales aplicaron juicio humano no capturado por las reglas documentadas (probadas variantes greedy por ige → 5, corto→largo → 6, viabilidad individual → 2; ninguna llega a 10). Matices codificados: conflicto/traslado solo entre cursos del MISMO día (días distintos nunca conflictan); horario invertido o inválido → CAUSA_ILEGIBLE; causas completas por oferta. Los Excel de salida (`YYMMDD-HHMM-Ofertas-APD.xlsx`, columnas S.Rev./ige/Materia/Escuela/Domicilio/Horario/Motivo) son históricos del usuario: no eliminar versiones previas.
- L11 (2026-12-20): formato de salida Excel default — a pedido del usuario, `zz-no-utilizados/simulacion_excel.py` es el generador oficial de la planilla de salida del embudo. Uso: `PYTHONPATH=. python zz-no-utilizados/simulacion_excel.py <fecha_fin YYYY-MM-DD>` → `YYMMDD-HHMM-Ofertas-APD.xlsx`. Formato validado por el usuario contra la planilla manual 2026-03-27: hoja `Simulacion <fecha>`; fila 1 título, fila 2 resumen (`N ofertas → N autorizadas → N elegibles, N caídas · orden: situación de revista (alfabético), ige`); secciones ELEGIBLES y `CAÍDAS (verificación manual)` en negrita; encabezados de tabla con fondo azul #4472C4 y fuente blanca; filas de caídas con fondo rosa #FCE4EC (todas, incluida la última); columnas S.Rev./ige/Materia/Escuela/Domicilio/Horario/Motivo con anchos 8/12/10/14/42/48/28; orden Prov. antes que Supl. y luego ige; un solo Motivo por caída con precedencia solape > traslado > ilegible; resumen final Motivo/Cantidad sin negrita. La lógica del embudo se reutiliza de `simulacion_embudo.py` (misma corrida scripted). Los Excel previos siguen siendo históricos: no eliminar versiones.
- L12 (2026-12-20): corrección del parser de horarios en `simulacion_embudo.py` — detectada por el usuario en la simulación 2026-08-14 (ige 4220695 caía por ilegible siendo legible). Los horarios con hora SIN minutos a un lado (`20 A 20:50`, `18 A 21.30 HS`, `13 A 16:20Hs.`) ahora se parsean (minutos opcionales en cada lado de la regex) y la hora compacta de 4 dígitos (`0940` = 09:40) se normaliza antes de parsear. Los ilegibles genuinos se mantienen: invertido (`17:10 a 16:10`), inválido (`45:00`), y rango sin conector (`11:40  12:40` sin 'a'). Efecto verificado: 2026-08-14 pasa de 8 elegibles/17 caídas a 9/16; 2026-03-18 sin cambios (3/17).
- L13 (2026-12-20): entrega de `embudo_actos` 3.0.0 (repo ActosPublicos, rama 261220-embudo-actos-v3): paquete puro con parser de horarios v3 y embudo APD v2, instalable editable (`pip install -e D:/Desarrollo/ActosPublicos`). Verificación de sincronización EXACTA ige por ige contra `simulacion_embudo.py` (fecha 2026-08-14, Merlo: 130→25→9/16; el desglose 10/3/3 del issue era de un snapshot viejo de la BD, la referencia viva da 12/4/0 y se reproduce exactamente). Dato técnico: `simulacion_embudo.py` reporta por stderr. Próximo paso: wiring de apd-scrap como consumidor real (reemplazar la lógica duplicada de `simulacion_embudo.py`).
- L14 (2026-12-29): **HALLAZGO — CUPOF como clave de continuidad entre sistemas** (verificación cruzada con ActosPublicos, reglas.md): las vacantes ELI de MS0005 del acto Titular Interino (refs 5254/5255, ActosPublicos) tienen los MISMOS CUPOF (409713 mañana, 409603 tarde) que APD publicó como suplencias en 2025 — mayo: desierta/anulada sin postulantes; junio: DESIGNADA por licencia médica ART114 del titular CORONEL Juan Carlos (toma de posesión 2025-06-12). El Tipo de Vacante "Fallecimiento" en la planilla del acto TI cierra el ciclo: el titular falleció y los cargos pasaron a vacantes permanentes. Lecciones para búsquedas en la base: (1) cruzar APD ↔ acto SIEMPRE por `cupof`, nunca por ige (efímero) ni escuela+materia (ambiguo entre cargos); (2) "Desierta" NO es terminal — el cargo se república hasta designarse (verificado con los mismos CUPOF); (3) en los datos de esa época el designado NO quedó registrado (`cuil_ganador`/`nombre_ganador` vacíos, `postulaciones` sin filas para esas ige) — confirmable solo vía CUPOF en el sistema oficial; (4) tras una DESIGNADA con suplencia vencida, 18 meses sin republicación = continuidad del suplente plausible (no confirmable en la base). Cobertura APD sin huecos estructurales desde ago 2025 (valles jul/nov-dic estacionales; última captura 2026-12-26).
