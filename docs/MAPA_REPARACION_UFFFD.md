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
  - Resultado MERLO: filas U+FFFD con ige >= 3794000 → 0.
  - Estado restante (no reparado, por decisión del usuario): fuera de
    ventana (irreparable por API): MERLO 9.049, ITUZAINGO 2.773,
    MORON 4.124; otros distritos dentro de ventana: MORON 158,
    ITUZAINGO 99. Postulantes: sin tocar (35.279 filas históricas;
    los campos dañados son descriptivos).
