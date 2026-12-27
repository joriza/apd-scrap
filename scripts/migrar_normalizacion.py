"""Migración no destructiva de normalización de la BD (Fases 0-2).

Crea (si no existen) las tablas catálogo (`materias`, `escuelas`,
`operadores`, `niveles`) y las tablas `docentes` y `postulaciones`, y las
puebla desde `ofertas` y `postulantes` con claves canónicas. NO borra ni
modifica `ofertas` ni `postulantes`: son idempotentes y se pueden re-ejecutar.

Uso:
    python scripts/migrar_normalizacion.py [--db data/apd.db]  # default: Config/APD_DB_PATH

Backup previo recomendado: `python main.py --backup`.
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from apd_scrap.database.canonical import (  # noqa: E402
    canonical_descripcion,
    canonical_key,
    canonical_texto,
)
from apd_scrap.database.schema import (  # noqa: E402
    CREATE_TABLE_DOCENTES_SQL,
    CREATE_TABLE_ESCUELAS_SQL,
    CREATE_TABLE_MATERIAS_SQL,
    CREATE_TABLE_NIVELES_SQL,
    CREATE_TABLE_OPERADORES_SQL,
    CREATE_TABLE_POSTULACIONES_SQL,
)


def _upsert_descripcion(cursor: sqlite3.Cursor, tabla: str, filas: list[tuple]) -> None:
    """Upsert codigo->descripcion_canonica; repara una descripción rota."""
    col = "codigo"
    cursor.executemany(
        f"""INSERT INTO {tabla} ({col}, descripcion_canonica) VALUES (?, ?)
            ON CONFLICT({col}) DO UPDATE SET descripcion_canonica =
              CASE WHEN ({tabla}.descripcion_canonica IS NULL
                         OR {tabla}.descripcion_canonica = ''
                         OR instr({tabla}.descripcion_canonica, char(65533)) > 0)
                        AND excluded.descripcion_canonica IS NOT NULL
                        AND excluded.descripcion_canonica != ''
                   THEN excluded.descripcion_canonica
                   ELSE {tabla}.descripcion_canonica END""",
        filas,
    )


def migrar(db_path: str | Path | None = None) -> dict[str, int]:
    """Aplica la migración de normalización y devuelve conteos por tabla."""
    if db_path is None:
        from apd_scrap.config import resolve_db_path

        db_path = resolve_db_path()
    con = sqlite3.connect(db_path)
    try:
        cur = con.cursor()
        for ddl in (
            CREATE_TABLE_MATERIAS_SQL,
            CREATE_TABLE_ESCUELAS_SQL,
            CREATE_TABLE_OPERADORES_SQL,
            CREATE_TABLE_NIVELES_SQL,
            CREATE_TABLE_DOCENTES_SQL,
            CREATE_TABLE_POSTULACIONES_SQL,
        ):
            cur.execute(ddl)

        # --- Fase 1: catálogos desde ofertas ---
        materias: dict[str, list[object]] = {}
        escuelas: dict[str, tuple[object, object]] = {}
        operadores: set[str] = set()
        niveles: dict[str, list[object]] = {}
        for row in cur.execute(
            "SELECT areaincumbencia, descripcioncargo, descripcionarea, escuela, "
            "domiciliodesempeno, descdistrito, cuilautor, nivelmodalidad, "
            "descnivelmodalidad FROM ofertas"
        ):
            (area, desc_cargo, desc_area, esc, dom, dist, cuilaut, niv, desc_niv) = row
            cod = canonical_key(area)
            if cod:
                materias.setdefault(cod, []).append(desc_cargo or desc_area)
            cue = canonical_key(esc)
            if cue and cue not in escuelas:
                escuelas[cue] = (
                    canonical_texto(dom) or None,
                    canonical_texto(dist) or None,
                )
            cuil_autor = canonical_texto(cuilaut)
            if cuil_autor:
                operadores.add(cuil_autor)
            cod_niv = canonical_key(niv)
            if cod_niv:
                niveles.setdefault(cod_niv, []).append(desc_niv)

        _upsert_descripcion(
            cur, "materias",
            [(c, canonical_descripcion(vs)) for c, vs in sorted(materias.items())],
        )
        for cue, (dom, dist) in sorted(escuelas.items()):
            cur.execute(
                """INSERT INTO escuelas (cue, domicilio_canonico, distrito) VALUES (?, ?, ?)
                   ON CONFLICT(cue) DO UPDATE SET
                     domicilio_canonico = COALESCE(
                       escuelas.domicilio_canonico, excluded.domicilio_canonico),
                     distrito = COALESCE(escuelas.distrito, excluded.distrito)""",
                (cue, dom, dist),
            )
        cur.executemany(
            "INSERT OR IGNORE INTO operadores (cuil) VALUES (?)",
            [(c,) for c in sorted(operadores)],
        )
        _upsert_descripcion(
            cur, "niveles",
            [(c, canonical_descripcion(vs)) for c, vs in sorted(niveles.items())],
        )

        # --- Fase 2: docentes (registro más reciente por cuil) y postulaciones ---
        docentes: dict[str, tuple] = {}
        columnas_doc = (
            "nombres", "telefono", "email", "fechanacimiento", "tienehojaruta",
            "TieneCargoTitular", "pun_titu", "pun_res", "recalificadoart",
        )
        for row in cur.execute(
            "SELECT cuil, nombres, telefono, email, fechanacimiento, tienehojaruta, "
            "TieneCargoTitular, pun_titu, pun_res, recalificadoart "
            "FROM postulantes ORDER BY rowid"
        ):
            cuil = canonical_texto(row[0])
            if not cuil:
                continue
            previo = docentes.get(cuil, (cuil,) + (None,) * len(columnas_doc))
            # el registro más reciente (mayor rowid) pisa cuando trae dato
            merged = [cuil]
            for i, valor in enumerate(row[1:]):
                prev = previo[i + 1]
                if isinstance(valor, str):
                    merged.append(canonical_texto(valor) or prev)
                else:
                    merged.append(valor if valor is not None else prev)
            docentes[cuil] = tuple(merged)
        cur.executemany(
            """INSERT INTO docentes (
                   cuil, nombres, telefono, email, fechanacimiento,
                   tienehojaruta, tiene_cargo_titular, pun_titu, pun_res,
                   recalificadoart
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(cuil) DO UPDATE SET
                 nombres = COALESCE(NULLIF(excluded.nombres, ''), docentes.nombres),
                 telefono = COALESCE(NULLIF(excluded.telefono, ''), docentes.telefono),
                 email = COALESCE(NULLIF(excluded.email, ''), docentes.email),
                 fechanacimiento = COALESCE(
                   NULLIF(excluded.fechanacimiento, ''), docentes.fechanacimiento),
                 tienehojaruta = COALESCE(
                   NULLIF(excluded.tienehojaruta, ''), docentes.tienehojaruta),
                 tiene_cargo_titular = COALESCE(
                   NULLIF(excluded.tiene_cargo_titular, ''), docentes.tiene_cargo_titular),
                 pun_titu = COALESCE(excluded.pun_titu, docentes.pun_titu),
                 pun_res = COALESCE(excluded.pun_res, docentes.pun_res),
                 recalificadoart = COALESCE(
                   NULLIF(excluded.recalificadoart, ''), docentes.recalificadoart)""",
            list(docentes.values()),
        )
        postulaciones = cur.execute(
            "SELECT idpostulacion, ige, cuil, designado, puntaje, prioridad, "
            "estadopostulacion, listadoorigen, cupof FROM postulantes "
            "WHERE idpostulacion IS NOT NULL"
        ).fetchall()
        cur.executemany(
            """INSERT INTO postulaciones (
                   idpostulacion, ige, cuil, designado, puntaje, prioridad,
                   estadopostulacion, listadoorigen, cupof
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(idpostulacion) DO UPDATE SET
                 ige = excluded.ige,
                 cuil = COALESCE(excluded.cuil, postulaciones.cuil),
                 designado = COALESCE(excluded.designado, postulaciones.designado),
                 puntaje = COALESCE(excluded.puntaje, postulaciones.puntaje),
                 prioridad = COALESCE(excluded.prioridad, postulaciones.prioridad),
                 estadopostulacion = COALESCE(
                   excluded.estadopostulacion, postulaciones.estadopostulacion),
                 listadoorigen = COALESCE(excluded.listadoorigen, postulaciones.listadoorigen),
                 cupof = COALESCE(excluded.cupof, postulaciones.cupof)""",
            postulaciones,
        )
        con.commit()
        return {
            "materias": conn_count(cur, "materias"),
            "escuelas": conn_count(cur, "escuelas"),
            "operadores": conn_count(cur, "operadores"),
            "niveles": conn_count(cur, "niveles"),
            "docentes": conn_count(cur, "docentes"),
            "postulaciones": conn_count(cur, "postulaciones"),
        }
    finally:
        con.close()


def conn_count(cursor: sqlite3.Cursor, tabla: str) -> int:
    return int(cursor.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0])


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--db",
        default=None,
        help="Ruta de la BD (default: la resuelta por Config, data/apd.db)",
    )
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logger = logging.getLogger("migrar_normalizacion")
    from apd_scrap.config import resolve_db_path

    conteos = migrar(resolve_db_path(args.db))
    logger.info("Migración de normalización aplicada (no destructiva):")
    for tabla, n in conteos.items():
        logger.info("  %s: %d filas", tabla, n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
