"""Simulación de fecha pasada (replay histórico) para el modo docentes.

Herramienta de desarrollo: sirve ofertas de la BD activas en una fecha
elegida como si fueran el snapshot "Publicadas" de hoy, para comprobar
cambios del proyecto con datos reales de una fecha pasada. Corre el modo
lectura multi-docente real (`run_lectura_docentes`): el PDF queda fechado
por la fecha del contenido (la fecha simulada) y, con envío, sale por
Telegram igual que en producción.

Uso:
    python scripts/simular_fecha_pasada.py 2026-04-16
    python scripts/simular_fecha_pasada.py 2026-04-16 --docente soliz
    python scripts/simular_fecha_pasada.py 2026-04-16 --no-enviar
    python scripts/simular_fecha_pasada.py 2026-04-16 --db data/apd.db

- Sin --docente: todos los docentes activos de docentes/*.yaml.
- --docente NOMBRE|slug: filtra por nombre parcial (case-insensitive) o
  slug; repetible.
- --no-enviar: corre el embudo y genera el PDF sin tocar Telegram.
No persiste nada en la BD (modo lectura stateless).
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))



class FakeScraperFecha:
    """Scraper fake: ofertas de la BD activas en `fecha` como Publicadas."""

    def __init__(self, fecha: str, db_path: str | Path | None = None) -> None:
        self.fecha = fecha  # YYYY-MM-DD
        if db_path is None:
            from apd_scrap.config import resolve_db_path

            db_path = resolve_db_path()
        self.db_path = Path(db_path)
        self.con = sqlite3.connect(self.db_path)
        self.con.row_factory = sqlite3.Row

    def __enter__(self) -> FakeScraperFecha:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.con.close()

    def fetch_all_records(self, distrito: str, estado: str | None = None, **_: Any) -> dict:
        rows = self.con.execute(
            """select * from ofertas
               where descdistrito=? and iniciooferta is not null and finoferta is not null
                 and substr(iniciooferta,1,10) <= ? and substr(finoferta,1,10) >= ?""",
            (distrito, self.fecha, self.fecha),
        ).fetchall()
        docs = []
        for r in rows:
            d = dict(r)
            d["estado"] = "Publicada"
            # fecha_label del informe = fecha máxima de timestamp (contenido)
            d["timestamp"] = f"{self.fecha}T12:00:00Z"
            docs.append(d)
        return {"response": {"docs": docs}}

    def fetch_postulantes(self, ige: int) -> dict:
        rows = self.con.execute(
            "select puntaje from postulantes where ige=? and puntaje is not null", (ige,)
        ).fetchall()
        return {"response": {"numFound": len(rows), "docs": [dict(r) for r in rows]}}

    def fetch_check_offer(self, iddetalles: list[int]) -> list[dict]:
        out = []
        for idd in iddetalles:
            r = self.con.execute(
                "select iddetalle, nombre_ganador from ofertas where iddetalle=?", (idd,)
            ).fetchone()
            if r and r["nombre_ganador"]:
                out.append({"iddetalle": r["iddetalle"], "nombreganador": r["nombre_ganador"]})
        return out


def filtrar_docentes(docentes: list[Any], filtros: list[str]) -> list[Any]:
    """Filtra docentes por nombre parcial o slug; sin filtros devuelve todos."""
    if not filtros:
        return list(docentes)
    deseados = [f.strip().lower() for f in filtros if f.strip()]
    out = []
    for d in docentes:
        nombre = str(d.nombre).lower()
        if any(f in nombre or f in nombre.replace(" ", "-") for f in deseados):
            out.append(d)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("fecha", help="Fecha del snapshot a simular, YYYY-MM-DD")
    ap.add_argument(
        "--docente",
        action="append",
        dest="docentes",
        default=[],
        help="Nombre parcial o slug (repetible); default: todos los activos",
    )
    ap.add_argument("--no-enviar", action="store_true", help="No enviar por Telegram")
    ap.add_argument(
        "--db",
        default=None,
        help="Ruta de la BD (default: la resuelta por Config, data/apd.db)",
    )
    args = ap.parse_args()

    from apd_scrap.config import Config
    from apd_scrap.docentes import cargar_docentes
    from apd_scrap.pipeline import ScrapingPipeline
    from apd_scrap.utils.logging import setup_logging

    config = Config()
    logger = setup_logging(
        name=config.LOG_NAME,
        log_level=config.LOG_LEVEL,
        log_file=config.LOG_FILE,
        max_bytes=config.LOG_MAX_BYTES,
        backup_count=config.LOG_BACKUP_COUNT,
        console_output=True,
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    docentes = filtrar_docentes(cargar_docentes(ROOT / "docentes"), args.docentes)
    if not docentes:
        logger.error("No se encontraron docentes para el filtro %s", args.docentes)
        return 1
    logger.info(
        "Simulación fecha %s para: %s (enviar=%s)",
        args.fecha,
        [d.nombre for d in docentes],
        not args.no_enviar,
    )

    pipeline = ScrapingPipeline(
        logger=logger,
        scraper=cast("Any", FakeScraperFecha(args.fecha, db_path=args.db or config.DB_PATH)),
    )
    return pipeline.run_lectura_docentes(docentes, enviar=not args.no_enviar)


if __name__ == "__main__":
    sys.exit(main())
