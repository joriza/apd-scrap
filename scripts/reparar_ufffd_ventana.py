"""
Reparación U+FFFD parte 1: re-ingesta de ofertas dentro de la ventana API.

Reutiliza la ruta del pipeline (APDScraper + DatabaseConnection.save_ofertas)
para sobrescribir los campos descriptivos dañados por el bug cp1252 de las
ofertas con ige >= 3794000 (finoferta 2026), que la API aún sirve.

Uso: python reparar_ufffd_ventana.py [distrito] [ige_minimo] [db_path]
Backup previo de apd.db requerido (ver docs/MAPA_REPARACION_UFFFD.md).
"""

import logging
import sys

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.scrapers.apd_scraper import APDScraper

DISTRITO = "MERLO"
IGE_MINIMO = 3793999

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("reparar_ufffd")


def main() -> int:
    distrito = sys.argv[1] if len(sys.argv) > 1 else DISTRITO
    ige_minimo = int(sys.argv[2]) if len(sys.argv) > 2 else IGE_MINIMO
    db_path = sys.argv[3] if len(sys.argv) > 3 else None
    from apd_scrap.config import resolve_db_path

    with APDScraper() as scraper:
        api_data = scraper.fetch_all_records(distrito, ige_minimo=ige_minimo)
        if not api_data:
            logger.error("La API no devolvió datos para %s con ige > %d", distrito, ige_minimo)
            return 1
        docs = api_data.get("response", {}).get("docs", [])
        logger.info("Descargados %d documentos de encabezados", len(docs))

        with DatabaseConnection(resolve_db_path(db_path)) as db:
            guardadas = db.save_ofertas(docs, distrito)
            logger.info("save_ofertas: %d registros procesados", guardadas)
    return 0


if __name__ == "__main__":
    sys.exit(main())
