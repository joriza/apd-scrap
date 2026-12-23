# Mapa de reparación de filas históricas U+FFFD

Levantado el 2026-12-22 sobre `apd.db` (42.107 ofertas, 136.583 postulantes).

## Origen

La API de ABC envía bytes cp1252 sin charset en el `Content-Type`. Las
ingestas previas al fix (commit del fix cp1252, `json_desde_content()`)
decodificaban con `response.json()` / UTF-8 estricto con `errors=replace`,
dejando U+FFFD donde había bytes cp1252 no válidos en UTF-8. **Los bytes
originales se perdieron en la BD**: un U+FFFD no se puede "re-crear", solo
reemplazar volviendo a pedir los datos a la API con el decodificador
correcto.

## Alcance medido (filas con al menos un campo afectado)

| Tabla | Filas afectadas | Campos principales |
| --- | --- | --- |
| `ofertas` | 20.349 (48%) | cursodivision 15.815, descripcionarea/cargo 6.775/6.766, observaciones 2.499, domiciliodesempeno 3.339, reemp_apeynom 848, nombre_ganador 793, días 7 |
| `postulantes` | 35.279 (26%) | cargo 27.952, nombres 9.673, listadoorigen 45 |
| `estado_historico` / `postulantes_congelado` | 0 | — |

Total: 55.628 filas. Los campos críticos para el embudo (`ige`, `estado`,
`supl_revista`, `areaincumbencia`, CUILs) **no aparecen afectados**; lo
dañado es descriptivo. La columna `nombres` de postulantes sí impacta
reportes legibles por el usuario.

## Ventana de reparabilidad vía API

| Grupo | Cantidad | ¿Reparable? |
| --- | --- | --- |
| Ofertas con `ige >= 3794000` (dentro de ventana API) | 4.403 (finoferta 2026) | Sí: re-ingesta de encabezados con el decodificador corregido |
| Ofertas con `ige < 3794000` (fuera de ventana) | 15.946 (finoferta 2025) | No vía encabezados: la API ya no las expone; los ganadores activos ya fueron rescatados por el sincronizador R3-005 (cf68844), que cubre `nombre_ganador` |
| Postulantes | 35.279 | Solo los de ofertas dentro de la ventana; el listado de postulantes de ofertas viejas ya no lo sirve la API (comprobado 2026-12-21) |

## Estrategia de reparación (por partes)

1. **Ofertas dentro de ventana (4.403)**: lista de IGEs afectados →
   re-ingesta de encabezados con `--lista-iges` (el pipeline actual ya
   decodifica bien) → `save_ofertas` pisa los campos descriptivos con los
   valores correctos. Verificar después con el mismo scan que quedaron 0
   filas U+FFFD en ese grupo.
2. **Postulantes de ofertas en ventana**: misma re-ingesta trae
   postulantes solo de ofertas aún listadas; correr
   `actualizar_postulantes.py --lista-iges` con esos IGEs.
3. **Ofertas fuera de ventana (15.946)**: irreparable desde la API.
   Opciones: (a) dejarlo documentado — los campos dañados son descriptivos
   y no afectan embudo ni estados; (b) intentar descarga del PDF oficial
   del acto público como fuente alternativa (costo alto, opcional).
   Recomendación: (a).
4. **Barreira preventiva**: el fix cp1252 ya está en producción desde el
   fix; verificar con el scan periódico que filas nuevas (post-fix) tienen
   0 U+FFFD. Si aparecieran, es regreso del bug.

## Scripts de verificación

Scan rápido (todo el patrón del mapa):

```bash
python - <<'PY'
import sqlite3
con = sqlite3.connect('apd.db'); cur = con.cursor(); BAD = '\ufffd'
for t in ["ofertas", "postulantes"]:
    cols = [r[1] for r in cur.execute(f'pragma table_info("{t}")').fetchall()]
    sel = ", ".join(f'"{c}"' for c in cols)
    n = 0
    for row in cur.execute(f'select {sel} from "{t}"'):
        if any(isinstance(v, str) and BAD in v for v in row): n += 1
    print(t, n)
PY
```

Resultado esperado tras la reparación de la parte 1: `ofertas` baja de
20.349 a ~15.946; `postulantes` baja según las ofertas aún listadas.

## Log

- 2026-12-22: mapa inicial levantado; sin reparación ejecutada todavía.
- 2026-12-22 (misma sesión): reparación parte 1 EJECUTADA para MERLO
  (pivót; otros distritos solo bajo pedido explícito del usuario).
  - Backup previo: backups/apd_261222-2206_pre_reparacion_ufffd.db
    (quick_check ok).
  - Re-ingesta de encabezados con `reparar_ufffd_ventana.py` (ruta
    idéntica al pipeline: APDScraper + save_ofertas).
  - Hallazgo durante la reparación: las filas DESIGNADA/RENUNCIADA con
    cuil ya registrado conservaban `nombre_ganador` dañado porque el
    sincronizador de ganador salta filas con cuil. Fix: ahora repara
    nombre/puntaje cuando el nombre está dañado (U+FFFD) o vacío, sin
    tocar el cuil (tests/test_reparacion_ganador.py).
  - Resultado MERLO ofertas: filas U+FFFD con ige >= 3794000 → 0.
- 2026-12-22 (misma sesión): reparación parte 2 (postulantes de MERLO)
  EJECUTADA con actualizar_postulantes --lista-iges, en 3 pasadas.
  - Backup previo: backups/apd_261222-2340_pre_reparacion_postulantes.db
    (quick_check ok).
  - Pasadas 1-2 repararon las primeras 10 filas por oferta. Hallazgo:
    fetch_postulantes NO paginaba — sin 'rows' el server trae solo los
    primeros 10 docs (default Solr) aunque numFound sea mayor, así que
    las filas 11+ nunca se re-fetched. Fix: paginar hasta numFound
    (commit posterior, tests/test_fetch_postulantes_paginado.py).
  - Pasada 3 con paginación: 34.360 postulantes guardados, 0 errores.
  - RESULTADO FINAL postulantes: 35.247 filas dañadas → quedan
    15.606 filas, TODAS de ofertas que hoy son MORON (2.125 IGEs) e
    ITUZAINGO (1.035 IGEs) o fuera de ventana irreparable
    (2 IGEs Merlo históricos: 3184344, 3615563). MERLO pivót: 0 filas
    reparables pendientes. Nota: varios IGEs listados antes como Merlo
    hoy son MORON/ITUZAINGO en ofertas (la re-ingesta de encabezados
    trajo el distrito actual de la API; mismos idoferta).
- Regla del usuario: tareas retroactivas para otros distritos SOLO bajo
  pedido explícito; Merlo es el pivót.
