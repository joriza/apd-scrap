"""fetch_postulantes reutiliza sesion HTTP legacy y respeta rate limiting (H6).

Antes: una requests.Session nueva por llamada, sin cerrar, sin rate
limiter. Ahora: sesion legacy cacheada en la instancia (cerrada por
close()) y espera del rate limiter antes de cada pedido.
"""

from typing import cast
from unittest.mock import MagicMock, patch

from apd_scrap.scrapers.apd_scraper import APDScraper


def _respuesta(total, docs):
    import json as _json

    resp = MagicMock()
    cuerpo = {"response": {"numFound": total, "docs": docs}}
    resp.content = _json.dumps(cuerpo).encode("utf-8")
    resp.apparent_encoding = "utf-8"
    resp.raise_for_status = MagicMock()
    return resp


def _scraper_sin_red():
    scraper = APDScraper.__new__(APDScraper)
    scraper.config = MagicMock()
    scraper.config.POSTULANTES_API_URL = "http://x"
    scraper.config.API_TIMEOUT = 1
    scraper.session = MagicMock()  # close() lo consulta
    scraper._postulantes_session = None
    scraper.rate_limiter_postulantes = MagicMock()
    return scraper


def test_reutiliza_sesion_entre_llamadas():
    scraper = _scraper_sin_red()
    with (
        patch("apd_scrap.scrapers.apd_scraper.requests.Session") as ms,
        patch("apd_scrap.scrapers.apd_scraper.LegacyHttpAdapter"),
    ):
        ms.return_value.get.side_effect = [_respuesta(1, [{"cuil": "1"}])] * 2
        scraper.fetch_postulantes(1)
        scraper.fetch_postulantes(2)

    # Una sola construccion de sesion para ambas llamadas
    assert ms.call_count == 1
    assert scraper._postulantes_session is ms.return_value


def test_rate_limiter_espera_antes_de_cada_pedido():
    scraper = _scraper_sin_red()
    limiter = cast("MagicMock", scraper.rate_limiter_postulantes)
    with (
        patch("apd_scrap.scrapers.apd_scraper.requests.Session") as ms,
        patch("apd_scrap.scrapers.apd_scraper.LegacyHttpAdapter"),
    ):
        ms.return_value.get.side_effect = [_respuesta(1, [{"cuil": "1"}])] * 2
        scraper.fetch_postulantes(1)
        scraper.fetch_postulantes(2)

    assert limiter.wait_if_needed.call_count == 2


def test_close_cierra_sesion_de_postulantes():
    scraper = _scraper_sin_red()
    with (
        patch("apd_scrap.scrapers.apd_scraper.requests.Session") as ms,
        patch("apd_scrap.scrapers.apd_scraper.LegacyHttpAdapter"),
    ):
        ms.return_value.get.return_value = _respuesta(0, [])
        scraper.fetch_postulantes(1)

    scraper.close()
    ms.return_value.close.assert_called_once()
    assert scraper._postulantes_session is None


def test_close_cierra_sesion_de_check_offer():
    scraper = _scraper_sin_red()
    sesion = MagicMock()
    scraper._check_offer_session = sesion

    scraper.close()

    sesion.close.assert_called_once()
    assert scraper._check_offer_session is None


def test_fetch_postulantes_devuelve_none_si_get_eleva_request_exception():
    import requests

    scraper = _scraper_sin_red()
    with (
        patch("apd_scrap.scrapers.apd_scraper.requests.Session") as ms,
        patch("apd_scrap.scrapers.apd_scraper.LegacyHttpAdapter"),
    ):
        ms.return_value.get.side_effect = requests.RequestException("boom")
        resultado = scraper.fetch_postulantes(1)

    assert resultado is None


def test_fetch_postulantes_devuelve_none_si_contenido_no_es_json():
    scraper = _scraper_sin_red()
    with (
        patch("apd_scrap.scrapers.apd_scraper.requests.Session") as ms,
        patch("apd_scrap.scrapers.apd_scraper.LegacyHttpAdapter"),
    ):
        resp = _respuesta(0, [])
        resp.content = b"no es json"
        ms.return_value.get.return_value = resp
        resultado = scraper.fetch_postulantes(1)

    assert resultado is None
