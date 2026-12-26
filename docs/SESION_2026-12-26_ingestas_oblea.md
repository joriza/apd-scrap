# Sesión 2026-12-26 — Ingestas completas, postulantes y oblea real docentes 3 y 4

Trabajo de la sesión sobre la rama `feat/siguientes-caracteristicas`: ingesta
regular de los 4 distritos declarados por el conjunto de docentes,
actualización de postulantes de ofertas Publicadas, cierre de cambios de
estado por distrito, obtención de las obleas reales 2026 de docentes 3 y 4 y
validación de la ventana de disponibilidad del endpoint de oblea.

## 1. Ingesta regular de ofertas (4 distritos)

Distritos declarados por el conjunto de docentes (`docentes/*.yaml`):
- Activos: **MERLO**, **MORENO**, **ITUZAINGO**.
- Declarado inactivo: **MORÓN** (en docentes 3 y 4, `activo: false`).

Comando ejecutado por distrito:

```bash
venv/Scripts/python.exe main.py --distrito <merlo|moreno|ituzaingo|moron>
```

Resultados (todos exit 0):

| Distrito | Registros API | Guardados/actualizados BD | Duplicados IGE | Validador |
|---|---:|---:|---:|---|
| MERLO | 13 538 | 12 269 | 1 269 | 12 431 verif. · 12 196 OK · 0 err · 235 revisar · 11 055 no verif. |
| MORENO | 15 785 | 15 785 | — | 1 028 verif. · 1 028 OK · 0 err · 0 revisar · 14 757 no verif. |
| ITUZAINGO | 3 399 | 3 169 | 230 | 1 956 verif. · 1 878 OK · 0 err · 78 revisar · 4 281 no verif. |
| MORÓN | 7 152 | 6 694 | 458 | 3 968 verif. · 3 596 OK · 1 err · 371 revisar · 8 530 no verif. |

- Único error del validador: `IGE 3802530` en MORÓN (`Desierta: 1 designado`).
- Los warnings de validador en MERLO/ITUZAINGO/MORÓN son `DESIGNADA` o
  `RENUNCIADA: sin designado` (revisar).

## 2. Postulantes de ofertas Publicadas (4 distritos)

Comando base (importante el `PYTHONPATH=.` y los nombres exactos de flags):

```bash
PYTHONPATH=. venv/Scripts/python.exe scripts/actualizar_postulantes.py \
  --distrito <d> --ige-minimo 0 --estado Publicada --solo-sin-postulantes
```

Gotchas detectados:
- Ejecutar el script directo sin `PYTHONPATH=.` falla con
  `ModuleNotFoundError: apd_scrap` (Python agrega `scripts/` al `sys.path`).
- El script usa `--distrito`, **no** `-d`.
- El default `--ige-minimo` es `4097270`; con `--ige-minimo 0` se incluyen
  todas las Publicadas históricas.
- El stdout del script está bufferizado (descarga en bloques), útil tenerlo en
  cuenta si se monitorea el progreso por log.
- En el resumen final, `Ofertas procesadas` cuenta solo ofertas con
  documentos devueltos por la API; las ofertas "sin postulantes" también se
  recorrieron.

Resultado (335 ofertas Publicadas recorridas, 0 errores):

| Distrito | Recorridas | Con postulantes | Sin postulantes | Registros guardados |
|---|---:|---:|---:|---:|
| MERLO | 237 | 55 | 182 | 366 |
| MORÓN | 57 | 13 | 44 | 161 |
| ITUZAINGO | 24 | 4 | 20 | 43 |
| MORENO | 17 | 17 | 0 | 41 |
| **Total** | **335** | **89** | **246** | **611** |

Quedaron Publicadas sin postulantes devueltos por la API: 182 MERLO,
44 MORÓN, 20 ITUZAINGO, 0 MORENO.

## 3. Detectar cambios + pasada final por distrito

Flujo por distrito, en secuencia (el archivo `pendientes_cambio_estado.txt` en
la raíz se sobrescribe en cada `--detectar-cambios`):

```bash
venv/Scripts/python.exe main.py -d <d> --detectar-cambios
PYTHONPATH=. venv/Scripts/python.exe scripts/actualizar_postulantes.py \
  --distrito <d> --ige-minimo 0 --lista-iges pendientes_cambio_estado.txt
```

Nota: el log de `--detectar-cambios` informa `a revisar postulantes: N`; el
`wc -l pendientes_cambio_estado.txt` puede dar N-1 si el archivo no termina en
salto de línea.

| Distrito | Cambios de estado | Congeladas con designado | A revisar | Pasada final | Con postulantes | Sin postulantes | Registros guardados | Errores |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MERLO | 271 | 71 | 200 | 200/200 | 120 | 80 | 404 | 0 |
| MORENO | 740 | 108 | 632 | 632/632 | 266 | 366 | 758 | 0 |
| ITUZAINGO | 73 | 13 | 60 | 60/60 | 23 | 37 | 40 | 0 |
| MORÓN | 106 | 11 | 95 | 95/95 | 39 | 56 | 68 | 0 |
| **Total** | **919** | **132** | **787** | **787/787** | **328** | **459** | **866** | **0** |

Con esto los 4 distritos quedaron con encabezados, postulantes y estados
cerrados sin errores.

## 4. Oblea ServaDDo: disponibilidad, obleas reales y multi-listado

### 4.1 Ventana de disponibilidad observada (hora Argentina, 2026-12-26)

- **05:22–05:26**: el endpoint devolvía el shell/form anti-bot
  (`name="formu"`, ~24,5 KB, 0 filas) incluso para el docente 1 (oblea
  conocida con datos) y para 2026 y 2027; probado GET con cookie
  `z31tst3mp3l`, POST a `redirector.cfm` y User-Agent de navegador.
  Esto contradice la ventana documentada `01:00–05:00`: el cierre se extiende
  más allá de las 05:26.
- **05:48:58**: el endpoint respondió y se obtuvieron las obleas reales 2026
  (listado `oficial`) de docentes 3 y 4:
  - Patricia Soliz: **98 filas**, 86 códigos de materia.
  - Yanina Duran: **41 filas**, 29 códigos de materia.
  - Guardadas en `docentes/obleas/patricia-soliz-2026.json` y
    `yanina-duran-2026.json` (reemplazaron los artefactos provisionales; el
    directorio está fuera de git por datos personales).
- **06:04 en adelante**: el endpoint empezó a devolver **HTTP 503** incluso
  para la raíz y para el docente 1. Se mantuvo caído al cierre de la sesión.

### 4.2 Diferencia con las materias postuladas y regla multi-listado

Al cruzar la oblea `oficial` con `materias` del YAML:
- Patricia: 15/19; faltaban `WCO`, `WEC`, `WEE`, `WPC` en el listado oficial.
- Yanina: 7/8; faltaba `J4W` en el listado oficial.

El usuario aclaró que esos códigos **no están fuera de la oblea**: pertenecen
a **otro listado** del mismo año, como ocurre con el docente 1. Regla
multi-listado ya documentada en `docs/SESION_2026-12-24.md` y
`docs/ALTA_DOCENTE_TELEGRAM.md`: el techo de incumbencias por año es la
**UNIÓN de todos los listados** en que esté inscripto el docente (los códigos
`W*` son de `fines`, los `J*` de `encierro`); detectar por sondeo del endpoint
con el DNI, listado por listado.

Al sondear los 17 listados seguidos para docentes 3 y 4, el servicio pasó a
503 (caída/rate-limit). Cuando volvió el servicio se completó la **unión
multi-listado** (solo JSON parseado, guardado incremental en disco):

| Docente | oficial | encierro | fines | Unión (filas / códigos) |
|---|---:|---:|---:|---:|
| Patricia Soliz | 98 filas / 86 códigos | 39 / 39 | 24 / 24 | **161 / 149** |
| Yanina Duran | 41 / 29 | 19 / 19 | 12 / 12 | **72 / 60** |

- Los únicos listados con datos fueron los 3 principales (`oficial`,
  `encierro`, `fines`); el resto (108a/108b/s108*/formacionProfesional*)
  devolvió 0 filas.
- Verificado contra los YAML: las 19 materias postuladas de Patricia y las 8
  de Yanina están presentes en la unión (`faltan = []`), incluidas
  `WCO/WEC/WEE/WPC` y `J4W`.
- Regla del usuario (2026-12-26): alcanza con sondear **Oficial, fines y
  encierro** en la gran mayoría de los casos; otro listado se consulta solo
  si se pide puntualmente.
- También se completó la unión con esos 3 listados para los docentes 1 y 2:
  - `1-izaguirre_jorge-2026` y `-2027`: oficial 239 + fines 10 + encierro 23
    → unión **272 filas / 253 códigos** (J=23, W=10).
  - `2-miranda_elias-2027`: oficial 113 + fines 0 + encierro 1 → unión
    **114 filas / 110 códigos** (J=1, W=0).
  - Las copias por listado y unión quedaron en `backups/obleas/{2026,2027}/`.
- Docentes 3 y 4: además del histórico 2026 se cargó la oblea vigente **2027**
  (mismos valores): Patricia 161 filas / 149 códigos (J=39, W=24); Yanina
  72 filas / 60 códigos (J=19, W=12). `config.yaml` → `oblea_anio: 2027`
  (año vigente hasta indicación distinta del usuario).
- Copias en disco: `docentes/obleas/{slug}-{anio}.json` (artefacto),
  `backups/obleas/{anio}/{slug}/{listado}.json` (cache por listado),
  `backups/obleas/{anio}/{slug}-{anio}-union.json` (unión) y snapshot en
  `backups/obleas/snapshot-20261226-061338/`. Nunca se persiste HTML crudo.

### 4.3 Estado de servicios ABC (durante la sesión)

| Servicio | Estado observado |
|---|---|
| API de ofertas (`servicios3.abc.gob.ar/valoracion.docente/api/.../select`) | **HTTP 200**, responde datos (691.743 docs) |
| Frontend de ofertas (`misservicios.abc.gob.ar/actos.publicos.digitales/`) | **302** a login SSO (`login.abc.gob.ar`, HTTP 200) — comportamiento normal sin sesión |
| Servicios/ServaDDo (`servicios.abc.gob.ar`, oblea) | **HTTP 503** entre ~06:04 y ~06:07; volvió a responder ~06:12 y se completaron todas las consultas. Operativo al cierre |

Conclusión: no fue una caída total de ABC; el backend de ofertas y el login
respondieron siempre, y la caída del host de oblea fue temporal.

### 4.4 Catálogo verificado de listados del endpoint de oblea

Valores reales del `<select name="listado">` (17 opciones), con su nombre
completo y comportamiento:

| `listado` | Nombre completo |
|---|---|
| `oficial` | Listado Oficial |
| `108a` | Listado 108 a |
| `fines` | Listado FINES 1 (UNO) |
| `108bfines` | Listado FINES 2 (DOS) |
| `108b` | Listado 108 b |
| `s108a` | Listado 108 a Terciario |
| `s108b` | Listado 108 b Terciario |
| `108ainfine` | Listado 108 a In Fine |
| `108binfine` | Listado 108 b In Fine |
| `encierro` | Listado Contextos de Encierro |
| `108bEncierro` | Listado 108 b Contextos de Encierro |
| `formacionProfesionalPrincipalPreceptores` | Listado FP PRINCIPAL PRECEPTORES |
| `formacionProfesionalComplementoPreceptores` | Listado Formacion FP Complementario Preceptores |
| `formacionProfesionalPrincipalPanol` | Listado FP Principal Pañol |
| `formacionProfesionalComplementarioPanol` | Listado FP Complementario Pañol |
| `formacionProfesionalPrincipalFp` | Listado Principal Formación Profesional |
| `formacionProfesionalComplementarioFp` | Listado Complementario Formación Profesional |

Comportamiento verificado del endpoint:
- El parámetro `listado` viaja en base64 junto a `documento` y `anio`; cada
  consulta trae **solo las filas de ese listado**.
- Es **case-insensitive** (`Oficial` = `oficial` → mismas 98 filas de Patricia).
- Listado válido sin inscripción: HTTP 200, ~24–25 KB, 0 filas. Valor inválido
  o `formacionProfesional` a secas (aparece solo en comentarios del JS, no es
  opción): HTTP 200, ~20,9 KB, 0 filas.
- Los únicos listados con datos para los 4 docentes fueron `oficial`, `fines`
  y `encierro`; el resto devolvió 0 filas.
- `js/filtroListado.js` tiene los `disabled` para 2027 comentados; hoy no
  bloquea ningún listado.

## 5. Pendientes

1. **Re-simular/evaluar docentes 3 y 4** con la oblea real (unión
   multi-listado ya cargada) y la regla de techo vigente (p. ej.
   `scripts/simular_fecha_pasada.py 2026-04-16 --docente ...`) y revisar el
   impacto de las materias postuladas.
2. **Oblea multi-listado ya completada** para docentes 3 y 4 (ver §4.2);
   ante nuevas consultas, sondeo por defecto solo de Oficial + fines +
   encierro.
3. Revisión nativa RDD del candidato completo (`04774d8..HEAD`, 59 archivos)
   bloqueada en preflight por `lens_context_budget_exceeded`: dividir en
   commits chicos y revisar con `--base-ref HEAD~1 --committed-only`.
4. Siguen abiertos del backlog previo: chat_id reales de docentes 3 y 4,
   etc. (ver `docs/SESION_2026-12-27.md`).
