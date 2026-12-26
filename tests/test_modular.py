"""
Script de prueba para la estructura modular de APD-Scrap.

Este script verifica que todos los componentes funcionen correctamente
después de la refactorización.
"""

import logging
import sys

import pytest

from apd_scrap import APDScraper, Config, DatabaseConnection
from apd_scrap.cli.commands import create_parser
from apd_scrap.database.schema import get_insert_sql
from apd_scrap.utils.logging import setup_logging


@pytest.fixture(autouse=True)
def _aislar_escrituras_bd(tmp_path, monkeypatch):
    """Aísla las escrituras de BD/logs del módulo en un directorio temporal."""
    monkeypatch.chdir(tmp_path)


# Configurar logging para pruebas (solo consola, sin archivo)
setup_logging(log_level=logging.INFO, log_file=None, console_output=False)


def test_imports():
    """Verifica que todas las importaciones funcionen."""

    try:
        from apd_scrap.cli.commands import (
            create_parser,  # noqa: F401 - la importación ES la verificación
        )
        from apd_scrap.config import Config  # noqa: F401
        from apd_scrap.database.connection import DatabaseConnection  # noqa: F401
        from apd_scrap.database.schema import (  # noqa: F401
            COLUMNAS,
            CREATE_TABLE_SQL,
            get_insert_sql,
        )
        from apd_scrap.scrapers.apd_scraper import APDScraper  # noqa: F401
        from apd_scrap.utils.ssl_adapter import CIPHERS, CustomHttpAdapter  # noqa: F401

    except ImportError as e:
        raise AssertionError(f"Importación fallida: {e}") from e


def test_config():
    """Verifica la configuración."""

    config = Config()

    config.get_api_query_params("merlo", rows=10)

    config.get_output_filename("merlo")


def test_database_schema():
    """Verifica el esquema de base de datos."""

    get_insert_sql()


def test_database_operations():
    """Verifica operaciones de base de datos."""

    try:
        with DatabaseConnection() as db:
            # Inicializar esquema
            db.initialize_schema()

            # Obtener conteo
            db.get_count()

            # Obtener conteo por distrito
            db.get_distrito_count("merlo")
    except Exception as e:
        raise AssertionError(f"Operación de BD fallida: {e}") from e


def test_scraper():
    """Verifica el scraper (sin descargar datos reales)."""

    try:
        scraper = APDScraper()

        # Obtener total (solicitud real pero pequeña)
        scraper.get_total_records("merlo")

        scraper.close()
    except Exception as e:
        raise AssertionError(f"Operación del scraper fallida: {e}") from e


def test_cli():
    """Verifica la línea de comandos."""

    parser = create_parser()

    # Test default
    parser.parse_args([])

    # Test con argumento
    parser.parse_args(["--distrito", "moreno"])


def run_all_tests():
    """Ejecuta todas las pruebas."""

    tests = [
        test_imports,
        test_config,
        test_database_schema,
        test_database_operations,
        test_scraper,
        test_cli,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception:
            results.append(False)

    # Resumen
    passed = sum(results)
    total = len(results)

    if passed == total:
        return 0
    else:
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())


class TestScrapingPipeline:
    """Verifica el pipeline de scraping con dependencias inyectadas."""

    def test_run_guarda_json_y_ofertas(self, tmp_path):
        """El pipeline con scraper fake persiste ofertas y devuelve 0."""
        import json as _json
        from unittest.mock import MagicMock

        from apd_scrap.pipeline import ScrapingPipeline

        api_data = {"response": {"docs": [{"ige": 1, "estado": "Publicada"}]}}
        json_path = tmp_path / "out.json"
        json_path.write_text(_json.dumps(api_data), encoding="utf-8")

        scraper = MagicMock()
        scraper.fetch_all_records.return_value = api_data
        scraper.save_to_json.return_value = str(json_path)
        scraper.__enter__ = MagicMock(return_value=scraper)
        scraper.__exit__ = MagicMock(return_value=None)

        logging.getLogger("apd_scrap").disabled = True
        try:
            pipeline = ScrapingPipeline(
                logger=logging.getLogger("apd_scrap"),
                scraper=scraper,
                db_path=str(tmp_path / "test.db"),
            )
            exit_code = pipeline.run("MERLO")
        finally:
            logging.getLogger("apd_scrap").disabled = False

        assert exit_code == 0
        db = DatabaseConnection(str(tmp_path / "test.db"))
        with db:
            assert db.get_count("ofertas") == 1

    def test_run_incremental_sin_novedades_es_exito(self, tmp_path):
        """Corrida incremental sin ofertas nuevas no es un fallo (exit 0).

        Con ige_minimo igual al maximo guardado, la API devuelve 0 registros:
        es un resultado normal de ingesta incremental, no un error de red.
        """
        from unittest.mock import MagicMock

        from apd_scrap.pipeline import ScrapingPipeline

        scraper = MagicMock()
        scraper.fetch_all_records.return_value = None
        scraper.__enter__ = MagicMock(return_value=scraper)
        scraper.__exit__ = MagicMock(return_value=None)

        # En produccion la BD ya existe con esquema: replicarlo para que
        # la consulta de ige_minimo no falle por tabla ausente.
        db_path = str(tmp_path / "test.db")
        with DatabaseConnection(db_path) as db:
            db.initialize_schema()

        logging.getLogger("apd_scrap").disabled = True
        try:
            pipeline = ScrapingPipeline(
                logger=logging.getLogger("apd_scrap"),
                scraper=scraper,
                db_path=db_path,
            )
            exit_code = pipeline.run("MERLO", incremental=True)
        finally:
            logging.getLogger("apd_scrap").disabled = False

        assert exit_code == 0

    def test_run_completo_sin_registros_sigue_siendo_error(self, tmp_path):
        """Corrida completa sin registros para un distrito sigue devolviendo 1.

        Una corrida completa que no encuentra nada es anomala (distrito
        inexistente o API vacia): se conserva el comportamiento previo.
        """
        from unittest.mock import MagicMock

        from apd_scrap.pipeline import ScrapingPipeline

        scraper = MagicMock()
        scraper.fetch_all_records.return_value = None
        scraper.__enter__ = MagicMock(return_value=scraper)
        scraper.__exit__ = MagicMock(return_value=None)

        logging.getLogger("apd_scrap").disabled = True
        try:
            pipeline = ScrapingPipeline(
                logger=logging.getLogger("apd_scrap"),
                scraper=scraper,
                db_path=str(tmp_path / "test.db"),
            )
            exit_code = pipeline.run("MERLO")
        finally:
            logging.getLogger("apd_scrap").disabled = False

        assert exit_code == 1
