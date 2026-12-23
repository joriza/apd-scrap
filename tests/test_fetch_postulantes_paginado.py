"""fetch_postulantes pagina hasta numFound (no solo los primeros 10 docs)."""

from unittest.mock import MagicMock, patch

from apd_scrap.scrapers.apd_scraper import APDScraper


def _respuesta(num_found: int, docs: list[dict]) -> MagicMock:
    resp = MagicMock()
    resp.status_code = 200
    resp.raise_for_status = MagicMock()
    import json

    resp.content = json.dumps(
        {"response": {"numFound": num_found, "start": 0, "docs": docs}}
    ).encode("utf-8")
    return resp


def test_trae_todos_los_postulantes_cuando_hay_mas_de_10():
    scraper = APDScraper()
    respuestas = [
        _respuesta(25, [{"cuil": f"27{i:010d}", "nombres": f"P {i}"} for i in range(10)]),
        _respuesta(
            25,
            [{"cuil": f"27{i:010d}", "nombres": f"P {i}"} for i in range(25)],
        ),
    ]
    with patch("apd_scrap.scrapers.apd_scraper.requests.Session") as mock_sess:
        sess = mock_sess.return_value
        sess.get.side_effect = respuestas
        data = scraper.fetch_postulantes(3835904) or {"response": {"docs": [], "numFound": 0}}
    assert len(data["response"]["docs"]) == 25
    # La segunda llamada pidió rows=25
    segunda = sess.get.call_args_list[1]
    assert segunda.kwargs["params"]["rows"] == 25


def test_no_re_pide_cuando_hay_una_sola_pagina():
    scraper = APDScraper()
    with patch("apd_scrap.scrapers.apd_scraper.requests.Session") as mock_sess:
        sess = mock_sess.return_value
        sess.get.side_effect = [_respuesta(7, [{"cuil": "1", "nombres": "X"} for _ in range(7)])]
        data = scraper.fetch_postulantes(4109146) or {"response": {"docs": [], "numFound": 0}}
    assert len(data["response"]["docs"]) == 7
    assert sess.get.call_count == 1
