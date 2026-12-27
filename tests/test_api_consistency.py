"""Detección robusta de API caída disfrazada de cero ofertas (S1-S7)."""

import logging
from unittest.mock import Mock

import pytest
import requests

import apd_scrap.utils.telegram as telegram_mod
from apd_scrap.exceptions import ApiConsistencyError, FetchError
from apd_scrap.pipeline import ScrapingPipeline
from apd_scrap.scrapers.apd_scraper import APDScraper


def _facet_resp(campo, valores):
    return {
        "response": {"numFound": 0, "docs": []},
        "facet_counts": {"facet_fields": {campo: dict(valores)}},
    }


def _scraper_con_respuestas(monkeypatch, responder):
    scraper = APDScraper()
    llamadas = []

    def fake_fetch(params, url_override=None):
        llamadas.append(dict(params))
        return responder(params)

    monkeypatch.setattr(scraper, "_fetch_data", fake_fetch)
    return scraper, llamadas


class TestEstructura:
    def test_body_vacio_es_fetch_error(self):
        resp = Mock(spec=requests.Response)
        resp.content = b""
        resp.apparent_encoding = "utf-8"
        resp.raise_for_status = Mock()
        session = Mock()
        session.get.return_value = resp
        scraper = APDScraper(session=session)

        with pytest.raises(FetchError, match="vacía"):
            scraper._fetch_data({})

    def test_respuesta_no_dict_es_fetch_error(self, monkeypatch):
        scraper, _ = _scraper_con_respuestas(monkeypatch, lambda params: [])
        with pytest.raises(FetchError):
            scraper.get_total_records("MERLO")

    def test_numfound_positivo_con_docs_vacios_es_error(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(scraper, "get_total_records", lambda *a, **k: 5)
        monkeypatch.setattr(
            scraper,
            "_fetch_data",
            lambda params, url_override=None: {"response": {"numFound": 5, "docs": []}},
        )
        with pytest.raises(FetchError):
            scraper.fetch_all_records("MERLO")

    def test_s2_get_total_numfound_positivo_docs_vacios_es_error(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(
            scraper,
            "_fetch_data",
            lambda params, url_override=None: {"response": {"numFound": 5, "docs": []}},
        )
        with pytest.raises(FetchError):
            scraper.get_total_records("MERLO")

    def test_s2_fetch_bloque_numfound_positivo_docs_vacios_es_error(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(
            scraper,
            "_fetch_data",
            lambda params, url_override=None: {"response": {"numFound": 5, "docs": []}},
        )
        with pytest.raises(FetchError):
            scraper.fetch_bloque("MERLO", 0, 10)

    def test_s2_http_non_200_es_fetch_error(self, monkeypatch):
        monkeypatch.setattr("apd_scrap.utils.retry.time.sleep", lambda s: None)
        resp = Mock(spec=requests.Response)
        resp.raise_for_status.side_effect = requests.HTTPError("500 Server Error")
        session = Mock()
        session.get.return_value = resp
        scraper = APDScraper(session=session)
        with pytest.raises((FetchError, ApiConsistencyError)):
            scraper._fetch_data({})

    def test_s2_http_error_transitorio_reintenta_y_es_fetch_error(self, monkeypatch):
        from apd_scrap.utils.retry import RetryError

        monkeypatch.setattr("apd_scrap.utils.retry.time.sleep", lambda s: None)
        resp = Mock(spec=requests.Response)
        resp.raise_for_status.side_effect = requests.HTTPError("503 Service Unavailable")
        session = Mock()
        session.get.return_value = resp
        scraper = APDScraper(session=session)
        with pytest.raises(FetchError) as exc:
            scraper._fetch_data({})
        assert isinstance(exc.value, RetryError)
        assert resp.raise_for_status.call_count == 3

    def test_s2_status_no_200_distinto_de_raise_for_status_es_fetch_error(self):
        resp = Mock(spec=requests.Response)
        resp.raise_for_status = Mock()
        resp.status_code = 206
        session = Mock()
        session.get.return_value = resp
        scraper = APDScraper(session=session)
        with pytest.raises(FetchError):
            scraper._fetch_data({})

    def test_s2_facet_response_sin_response_es_fetch_error(self, monkeypatch):
        def responder(params):
            campo = params.get("facet.field")
            if campo:
                return {"facet_counts": {"facet_fields": {campo: {}}}}
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        with pytest.raises(FetchError):
            scraper.get_total_records("MERLO", estado="publicada")

    def test_s2_facet_response_numfound_invalido_es_fetch_error(self, monkeypatch):
        def responder(params):
            campo = params.get("facet.field")
            if campo:
                return {
                    "response": {"numFound": "0", "docs": []},
                    "facet_counts": {"facet_fields": {campo: {}}},
                }
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        with pytest.raises(FetchError):
            scraper.get_total_records("MERLO", estado="publicada")

    def test_s2_fetch_faceta_distritos_sin_response_es_fetch_error(self, monkeypatch):
        scraper, _ = _scraper_con_respuestas(
            monkeypatch,
            lambda p: {"facet_counts": {"facet_fields": {"descdistrito": {"MERLO": 3}}}},
        )
        with pytest.raises(FetchError):
            scraper.fetch_faceta_distritos("publicada")

    def test_s2_fetch_bloque_start_fuera_del_total_no_es_error(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(
            scraper,
            "_fetch_data",
            lambda params, url_override=None: {"response": {"numFound": 5, "docs": []}},
        )
        assert scraper.fetch_bloque("MERLO", 5, 10) == (5, [])

    def test_numfound_cero_tras_total_positivo_es_error(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(scraper, "get_total_records", lambda *a, **k: 5)
        monkeypatch.setattr(
            scraper,
            "_fetch_data",
            lambda params, url_override=None: {"response": {"numFound": 0, "docs": []}},
        )
        with pytest.raises(ApiConsistencyError):
            scraper.fetch_all_records("MERLO")


class TestCeroAmplio:
    def test_contradicho_por_distrito(self, monkeypatch):
        def responder(params):
            campo = params.get("facet.field")
            if campo == "descdistrito":
                return _facet_resp("descdistrito", {"MERLO": 5})
            if campo == "descripcionarea":
                return _facet_resp("descripcionarea", {})
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        with pytest.raises(ApiConsistencyError):
            scraper.get_total_records("MERLO", estado="publicada")

    def test_contradicho_por_area(self, monkeypatch):
        def responder(params):
            campo = params.get("facet.field")
            if campo == "descdistrito":
                return _facet_resp("descdistrito", {})
            if campo == "descripcionarea":
                return _facet_resp("descripcionarea", {"CSC": 3})
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        with pytest.raises(ApiConsistencyError):
            scraper.get_total_records("MERLO", estado="publicada")

    def test_contradicho_por_provincia(self, monkeypatch):
        def responder(params):
            campo = params.get("facet.field")
            if campo == "descdistrito":
                return _facet_resp("descdistrito", {"MORENO": 7})
            if campo == "descripcionarea":
                return _facet_resp("descripcionarea", {})
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        with pytest.raises(ApiConsistencyError):
            scraper.get_total_records("MERLO", estado="publicada")

    def test_faceta_invalida_es_error(self, monkeypatch):
        def responder(params):
            if params.get("facet.field"):
                return {}
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        with pytest.raises(FetchError):
            scraper.get_total_records("MERLO", estado="publicada")

    def test_cero_corroborado_se_acepta(self, monkeypatch):
        def responder(params):
            campo = params.get("facet.field")
            if campo:
                return _facet_resp(campo, {})
            return {"response": {"numFound": 0, "docs": []}}

        scraper, llamadas = _scraper_con_respuestas(monkeypatch, responder)
        assert scraper.get_total_records("MERLO", estado="publicada") == 0
        facetas = [c for c in llamadas if c.get("facet.field")]
        assert {c["facet.field"] for c in facetas} == {"descdistrito", "descripcionarea"}
        assert all(c["rows"] == 0 and c["facet"] == "true" for c in facetas)
        assert all(
            c.get("fq") == "descdistrito:MERLO AND estado:publicada"
            for c in facetas
            if c["facet.field"] == "descripcionarea"
        )

    def test_cero_amplio_se_re_corrobora_en_llamadas_sucesivas(self, monkeypatch):
        estado = {"contradecir": False}

        def responder(params):
            campo = params.get("facet.field")
            if campo == "descdistrito":
                return _facet_resp(campo, {"MERLO": 5} if estado["contradecir"] else {})
            if campo:
                return _facet_resp(campo, {})
            return {"response": {"numFound": 0, "docs": []}}

        scraper, _ = _scraper_con_respuestas(monkeypatch, responder)
        assert scraper.get_total_records("MERLO") == 0
        estado["contradecir"] = True
        with pytest.raises(ApiConsistencyError):
            scraper.get_total_records("MERLO")

    def test_cero_acotado_ige_minimo_no_consulta_facetas(self, monkeypatch):
        def responder(params):
            return {"response": {"numFound": 0, "docs": []}}

        scraper, llamadas = _scraper_con_respuestas(monkeypatch, responder)
        assert scraper.get_total_records("MERLO", ige_minimo=100) == 0
        assert len(llamadas) == 1
        assert "facet.field" not in llamadas[0]


class TestCheckOffer:
    def test_placeholders_vacios_es_error(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(
            scraper,
            "_fetch_check_offer_lote",
            lambda url, params: [
                {
                    "estado": "",
                    "iddetalle": "",
                    "idoferta": "",
                    "postulacion_idganador": "",
                    "nombreganador": "",
                    "cuilganador": "",
                }
            ],
        )
        with pytest.raises(ApiConsistencyError):
            scraper.fetch_check_offer([123])

    def test_lista_vacia_o_valida_se_acepta(self, monkeypatch):
        scraper = APDScraper()
        monkeypatch.setattr(scraper, "_fetch_check_offer_lote", lambda url, params: [])
        assert scraper.fetch_check_offer([123]) == []
        valida = [{"estado": "Publicada", "iddetalle": "123"}]
        monkeypatch.setattr(scraper, "_fetch_check_offer_lote", lambda url, params: valida)
        assert scraper.fetch_check_offer([123]) == valida


class TestLectura:
    def _capturar_telegram(self, monkeypatch):
        enviados = []
        monkeypatch.setattr(
            telegram_mod,
            "send_mensaje",
            lambda texto, chat: enviados.append(texto) or True,
        )
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "942975546")
        return enviados

    def test_fetch_error_reintenta_y_avisa_api_caida(self, monkeypatch):
        enviados = self._capturar_telegram(monkeypatch)
        monkeypatch.setattr("apd_scrap.pipeline.time.sleep", lambda s: None)

        class ScraperFalla(APDScraper):
            llamadas = 0

            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                ScraperFalla.llamadas += 1
                raise FetchError("La respuesta de la API no es un JSON válido")

        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_api_fetch_error"), scraper=ScraperFalla()
        )
        pipeline._esperas_corrida = lambda: [0.0, 0.0]
        assert pipeline.run_lectura("MERLO", enviar=True) == 0
        assert ScraperFalla.llamadas == 3
        assert len(enviados) == 1
        assert "API no respondió" in enviados[0]

    def test_vacio_global_usa_mensaje_distinto(self, monkeypatch):
        enviados = self._capturar_telegram(monkeypatch)

        class ScraperVacio(APDScraper):
            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                return None

        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_api_vacio_global"), scraper=ScraperVacio()
        )
        assert pipeline.run_lectura("MERLO", enviar=True) == 0
        assert len(enviados) == 1
        assert "cero consistente" in enviados[0]
        assert "API no respondió" not in enviados[0]


class TestIngesta:
    def test_anomalia_aborta_antes_de_escribir(self, monkeypatch):
        import apd_scrap.pipeline as pipeline_mod

        def prohibido(*args, **kwargs):
            raise AssertionError("no debe abrir la BD con una respuesta anómala")

        monkeypatch.setattr(pipeline_mod, "DatabaseConnection", prohibido)

        class ScraperAnomalo(APDScraper):
            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                raise ApiConsistencyError("La API devolvió 0 ofertas pero la faceta dice 5")

        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_api_ingesta"), scraper=ScraperAnomalo()
        )
        assert pipeline.run("MERLO") == 1
