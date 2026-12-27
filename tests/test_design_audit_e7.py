"""Tests de stage E7 (S7): observabilidad e informe."""

import logging

from apd_scrap.docentes import Docente
from apd_scrap.pipeline import ScrapingPipeline
from apd_scrap.reporte import texto_ejecucion
from apd_scrap.scrapers.apd_scraper import APDScraper


class _ScraperExplota(APDScraper):
    def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
        raise ValueError("fallo inesperado del scraper")


def test_loggers_de_modulo_usan_namespace_apd_scrap():
    import apd_scrap.docentes as docentes
    import apd_scrap.reporte as reporte
    import apd_scrap.traslados as traslados

    assert docentes.logger.name == "apd_scrap"
    assert reporte.logger.name == "apd_scrap"
    assert traslados.logger.name == "apd_scrap"


def test_texto_ejecucion_usa_contexto_inyectado_independiente_del_entorno(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")

    local = texto_ejecucion(env={})
    assert local.startswith("ejecución manual local")

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_EVENT_NAME", raising=False)

    programada = texto_ejecucion(env={"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "schedule"})
    assert "ejecución automática programada (GitHub Actions)" in programada


def test_lectura_catch_all_registra_exc_info(caplog):
    logger = logging.getLogger("test_e7_lectura")
    logger.setLevel(logging.CRITICAL)
    pipeline = ScrapingPipeline(logger=logger, scraper=_ScraperExplota())

    with caplog.at_level(logging.CRITICAL, logger="test_e7_lectura"):
        codigo = pipeline.run_lectura("MERLO")

    assert codigo == 1
    records = [r for r in caplog.records if "Error inesperado en modo lectura:" in r.getMessage()]
    assert len(records) == 1
    assert records[0].exc_info is not None


def test_docentes_catch_all_registra_exc_info(caplog):
    logger = logging.getLogger("test_e7_docentes")
    logger.setLevel(logging.CRITICAL)
    pipeline = ScrapingPipeline(logger=logger, scraper=_ScraperExplota())
    docente = Docente(nombre="Test Docente", distritos=["MERLO"])

    with caplog.at_level(logging.CRITICAL, logger="test_e7_docentes"):
        codigo = pipeline.run_lectura_docentes([docente])

    assert codigo == 1
    records = [
        r
        for r in caplog.records
        if "Error inesperado en modo lectura multi-docente:" in r.getMessage()
    ]
    assert len(records) == 1
    assert records[0].exc_info is not None
