"""fetch_postulantes debe decodificar cp1252 sin producir U+FFFD."""

import json
from unittest.mock import MagicMock, patch

from apd_scrap.scrapers.apd_scraper import APDScraper


class _RespuestaCp1252:
    """Respuesta falsa: bytes cp1252 con acentos, .json() roto a proposito."""

    status_code = 200
    headers = {"Content-Type": "application/json"}

    def raise_for_status(self):
        return None

    @property
    def content(self):
        # byte 0xED = 'í' en cp1252 (como lo envía la API real, sin charset)
        return b'{"docs":[{"nombres":"CUEVAS MAR\xeda FLORENCIA"}]}'

    def json(self):
        # Path prohibido: devolveria texto con U+FFFD. El scraper no debe usarlo.
        raise json.JSONDecodeError("prohibido", "", 0)


def test_fetch_postulantes_decodifica_cp1252_sin_fffd():
    scraper = APDScraper.__new__(APDScraper)  # sin __init__: no tocamos red real
    scraper.config = MagicMock()
    scraper.config.POSTULANTES_API_URL = "http://x"
    scraper.config.API_TIMEOUT = 1

    with (
        patch("apd_scrap.scrapers.apd_scraper.requests.Session") as ms,
        patch("apd_scrap.scrapers.apd_scraper.LegacyHttpAdapter"),
    ):
        ms.return_value.get.return_value = _RespuestaCp1252()
        data = scraper.fetch_postulantes(123)

    assert data is not None
    nombre = data["docs"][0]["nombres"]
    assert "\ufffd" not in nombre, f"contiene U+FFFD: {nombre!r}"
    assert "MARía" in nombre, f"perdió el acento: {nombre!r}"
