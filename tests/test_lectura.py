"""
Tests del modo lectura stateless (`ScrapingPipeline.run_lectura`) y de los
flags `--lectura` / `--enviar` de la CLI.

Cubre S1-S4: modo lectura sin persistencia, envío Telegram opcional,
y parseo de los nuevos argumentos.
"""

import logging

import pytest

from apd_scrap.cli.commands import parse_args
from apd_scrap.pipeline import ScrapingPipeline
from apd_scrap.scrapers.apd_scraper import APDScraper


def _doc(ige=1, escuela="ESC TEST", dia="lunes", valor="8 a 12"):
    """Documento de oferta Publicada con los campos que usa el embudo."""
    doc = {
        "ige": ige,
        "areaincumbencia": "*RA",
        "escuela": escuela,
        "supl_revista": "P",
        "domiciliodesempeno": "Av. Siempreviva 123",
        "lunes": "",
        "martes": "",
        "miercoles": "",
        "jueves": "",
        "viernes": "",
        "sabado": "",
    }
    doc[dia] = valor
    return doc


class FakeScraper(APDScraper):  # hereda para satisfacer el tipado del pipeline
    """Scraper inyectable que devuelve datos predefinidos."""

    def __init__(self, data=None):
        self.data = data if data is not None else {}
        self.calls = []

    def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
        self.calls.append((distrito, estado))
        return self.data


@pytest.fixture
def pipeline_sin_db(monkeypatch):
    """Pipeline con scraper inyectado y DatabaseConnection vigilada."""
    instancias = []
    original = __import__("apd_scrap.pipeline", fromlist=["DatabaseConnection"]).DatabaseConnection

    def vigiada(*args, **kwargs):
        instancias.append((args, kwargs))
        return original(*args, **kwargs)

    import apd_scrap.pipeline as pipeline_mod

    monkeypatch.setattr(pipeline_mod, "DatabaseConnection", vigiada)
    return instancias


class TestRunLectura:
    def test_lectura_exitosa_genera_pdf_y_no_persiste(self, monkeypatch, tmp_path, pipeline_sin_db):
        """Con docs válidos: retorna 0, genera el PDF y NO instancia la BD."""
        monkeypatch.chdir(tmp_path)
        data = {"response": {"docs": [_doc(), _doc(ige=2, valor="14 a 18")]}}
        logger = logging.getLogger("test_lectura_ok")
        logger.setLevel(logging.INFO)
        pipeline = ScrapingPipeline(logger=logger, scraper=FakeScraper(data))

        codigo = pipeline.run_lectura("MERLO")

        assert codigo == 0
        assert pipeline_sin_db == []  # nunca se instanció DatabaseConnection
        pdfs = list(tmp_path.glob("*.pdf"))
        assert len(pdfs) == 1
        assert pdfs[0].stat().st_size > 0
        # No se persistieron JSON ni DB en el cwd
        assert not list(tmp_path.glob("*.json"))
        assert not list(tmp_path.glob("*.db"))

    def test_lectura_pdf_en_output_directory_no_en_cwd(self, monkeypatch, tmp_path):
        """El PDF de lectura se escribe en output.directory, no en el cwd."""
        out_dir = tmp_path / "salidas" / "lectura"
        cwd = tmp_path / "cwd"
        cwd.mkdir()
        monkeypatch.chdir(cwd)

        class _Config:
            OUTPUT_DIR = str(out_dir)

            def get(self, key, default=None):
                return default

        data = {"response": {"docs": [_doc()]}}
        pipeline = ScrapingPipeline(
            config=_Config(),
            logger=logging.getLogger("test_lectura_output_dir"),
            scraper=FakeScraper(data),
        )

        codigo = pipeline.run_lectura("MERLO")

        assert codigo == 0
        assert len(list(out_dir.glob("*.pdf"))) == 1
        assert not list(cwd.glob("*.pdf"))
        assert not list(tmp_path.glob("*.pdf"))

    def test_lectura_pide_estado_publicada(self, monkeypatch, tmp_path):
        """El scraper se consulta con estado='publicada' (S2)."""
        monkeypatch.chdir(tmp_path)
        fake = FakeScraper({"response": {"docs": [_doc()]}})
        pipeline = ScrapingPipeline(logger=logging.getLogger("test_lectura_estado"), scraper=fake)

        pipeline.run_lectura("MERLO")

        assert fake.calls == [("MERLO", "publicada")]

    def test_lectura_fetch_none_retorna_1(self, caplog):
        """fetch None → código 1 con warning."""
        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_none"), scraper=FakeScraper(None)
        )
        with caplog.at_level(logging.WARNING, logger="test_lectura_none"):
            codigo = pipeline.run_lectura("MERLO")
        assert codigo == 1
        assert any("No hay ofertas Publicadas" in r.message for r in caplog.records)

    def test_lectura_docs_vacios_retorna_1(self, caplog):
        """Respuesta sin docs → código 1 con warning."""
        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_vacio"),
            scraper=FakeScraper({"response": {"docs": []}}),
        )
        with caplog.at_level(logging.WARNING, logger="test_lectura_vacio"):
            codigo = pipeline.run_lectura("MERLO")
        assert codigo == 1
        assert any("No hay ofertas Publicadas" in r.message for r in caplog.records)

    def test_lectura_sin_ofertas_con_enviar_manda_latido_y_retorna_0(self, monkeypatch, tmp_path):
        """Sin ofertas y --enviar: mismo copete que el PDF + latido, retorna 0."""
        import apd_scrap.utils.telegram as telegram_mod

        enviados = []
        monkeypatch.setattr(
            telegram_mod,
            "send_mensaje",
            lambda texto, chat: enviados.append((texto, chat)) or True,
        )
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "942975546")
        monkeypatch.chdir(tmp_path)
        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_latido"), scraper=FakeScraper(None)
        )
        codigo = pipeline.run_lectura("MERLO", enviar=True)
        assert codigo == 0
        assert len(enviados) == 1
        texto, chat = enviados[0]
        assert chat == 942975546
        # vacío global corroborado: mensaje distinto de API caída/latido
        assert texto.startswith("Ofertas APD —")
        assert "0 ofertas" in texto
        assert "cero consistente" in texto
        assert "API no respondió" not in texto

    def test_lectura_sin_ofertas_con_enviar_fallido_retorna_1(self, monkeypatch):
        """Sin ofertas y envío de latido fallido → código 1."""
        import apd_scrap.utils.telegram as telegram_mod

        monkeypatch.setattr(telegram_mod, "send_mensaje", lambda texto, chat: False)
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "942975546")
        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_latido_falla"),
            scraper=FakeScraper({"response": {"docs": []}}),
        )
        assert pipeline.run_lectura("MERLO", enviar=True) == 1

    def test_lectura_enviar_sin_chat_id_retorna_1(self, monkeypatch, caplog, tmp_path):
        """--enviar sin TELEGRAM_CHAT_ID → código 1 con error logueado."""
        monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
        monkeypatch.chdir(tmp_path)
        logger = logging.getLogger("test_lectura_enviar")
        pipeline = ScrapingPipeline(
            logger=logger, scraper=FakeScraper({"response": {"docs": [_doc()]}})
        )
        with caplog.at_level(logging.ERROR, logger="test_lectura_enviar"):
            codigo = pipeline.run_lectura("MERLO", enviar=True)
        assert codigo == 1
        assert any("TELEGRAM_CHAT_ID" in r.message for r in caplog.records)
        # Nada se envió pero el PDF igual se generó (sin BD)
        assert list(tmp_path.glob("*.pdf"))

    def test_lectura_sin_elegibles_ni_caidas_con_enviar_manda_texto_sin_pdf(
        self, monkeypatch, tmp_path
    ):
        """Reporte vacío (0 elegibles, 0 caídas) + --enviar: mensaje de texto,
        sin PDF (el copete es suficiente; decisión del usuario 2026-12-21)."""
        import apd_scrap.utils.telegram as telegram_mod

        enviados = []
        monkeypatch.setattr(
            telegram_mod,
            "send_mensaje",
            lambda texto, chat: enviados.append((texto, chat)) or True,
        )
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "942975546")
        monkeypatch.chdir(tmp_path)
        # materia fuera de las autorizadas: cand vacío → 0 elegibles, 0 caídas
        doc = _doc()
        doc["areaincumbencia"] = "MATERIA_INEXISTENTE"
        data = {"response": {"docs": [doc]}}
        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_vacio_enviar"),
            scraper=FakeScraper(data),
        )
        codigo = pipeline.run_lectura("MERLO", enviar=True)
        assert codigo == 0
        assert len(enviados) == 1
        assert "1 Publicadas" in enviados[0][0]
        assert not list(tmp_path.glob("*.pdf"))

    def test_lectura_sin_elegibles_envio_fallido_genera_pdf_respaldo(self, monkeypatch, tmp_path):
        """Si el mensaje no se pudo enviar, respaldo con el PDF (que trae
        el total Publicadas para confirmar que la API devolvió datos)."""
        import apd_scrap.utils.telegram as telegram_mod

        monkeypatch.setattr(telegram_mod, "send_mensaje", lambda texto, chat: False)
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "942975546")
        monkeypatch.chdir(tmp_path)
        doc = _doc()
        doc["areaincumbencia"] = "MATERIA_INEXISTENTE"
        data = {"response": {"docs": [doc]}}
        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_vacio_falla"),
            scraper=FakeScraper(data),
        )
        codigo = pipeline.run_lectura("MERLO", enviar=True)
        assert codigo == 0
        assert list(tmp_path.glob("*.pdf"))

    def test_lectura_api_inactiva_con_enviar_avisa_y_retorna_0(self, monkeypatch, tmp_path):
        """API caída en todas las corridas: avisa por Telegram al agotar
        los reintentos de corrida completa y retorna 0 (S2)."""
        import requests as _requests

        import apd_scrap.utils.telegram as telegram_mod

        enviados = []
        monkeypatch.setattr(
            telegram_mod,
            "send_mensaje",
            lambda texto, chat: enviados.append((texto, chat)) or True,
        )
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "942975546")
        monkeypatch.chdir(tmp_path)

        class ScraperCaido(APDScraper):
            llamadas = 0

            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                ScraperCaido.llamadas += 1
                raise _requests.exceptions.ConnectionError("API inactiva")

        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_api_caida"), scraper=ScraperCaido()
        )
        pipeline._esperas_corrida = lambda: [0.0, 0.0, 0.0]
        monkeypatch.setattr("apd_scrap.pipeline.time.sleep", lambda s: None)
        codigo = pipeline.run_lectura("MERLO", enviar=True)
        assert codigo == 0
        # Reintentó la corrida completa: 1 intento inicial + 3 reintentos.
        assert ScraperCaido.llamadas == 4
        # El aviso sale UNA sola vez, al agotar todos los reintentos.
        assert len(enviados) == 1
        texto, chat = enviados[0]
        assert chat == 942975546
        assert "API" in texto
        assert "MERLO" in texto

    def test_lectura_api_inactiva_sin_enviar_retorna_1(self, monkeypatch):
        """API caída sin --enviar: error tras agotar reintentos, sin mensaje."""
        import requests as _requests

        class ScraperCaido(APDScraper):
            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                raise _requests.exceptions.ConnectionError("API inactiva")

        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_lectura_api_caida_local"),
            scraper=ScraperCaido(),
        )
        pipeline._esperas_corrida = lambda: [0.0, 0.0, 0.0]
        monkeypatch.setattr("apd_scrap.pipeline.time.sleep", lambda s: None)
        assert pipeline.run_lectura("MERLO") == 1


class TestParseArgsLectura:
    def test_flags_presentes_en_parser(self):
        """--lectura y --enviar existen y se parsean (S3, S4)."""
        args = parse_args(["--lectura", "--enviar"])
        assert args.lectura is True
        assert args.enviar is True

    def test_flags_por_defecto_falsos(self):
        """Sin los flags, quedan en False."""
        args = parse_args([])
        assert args.lectura is False
        assert args.enviar is False

    def test_lectura_solo(self):
        args = parse_args(["-d", "moreno", "--lectura"])
        assert args.distrito == "moreno"
        assert args.lectura is True
        assert args.enviar is False


@pytest.mark.unit
class TestReintentosCorrida:
    """Reintentos crecientes de la corrida completa cuando la API está caída."""

    def _pipeline_con_scraper_inestable(self, fallos, datos):
        import requests as rq

        class ScraperInestable(FakeScraper):
            def __init__(self):
                super().__init__(datos)
                self.intentos = 0

            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                self.intentos += 1
                if self.intentos <= fallos:
                    raise rq.exceptions.ConnectionError("API caída")
                return {"response": {"docs": self.data}} if self.data else self.data

        return ScrapingPipeline(
            logger=logging.getLogger("test_reintento_corrida"),
            scraper=ScraperInestable(),
        )

    def test_reintenta_y_recupera_con_espera_creciente(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        pipeline = self._pipeline_con_scraper_inestable(1, [_doc()])
        pipeline._esperas_corrida = lambda: [0.0, 0.0, 0.0]
        dormidos = []
        monkeypatch.setattr("apd_scrap.pipeline.time.sleep", lambda s: dormidos.append(s))
        codigo = pipeline.run_lectura("MERLO")
        assert codigo == 0
        assert len(dormidos) == 1

    def test_agota_reintentos_y_avisa_una_sola_vez(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)
        pipeline = self._pipeline_con_scraper_inestable(99, {"response": {"docs": []}})
        pipeline._esperas_corrida = lambda: [0.0, 0.0, 0.0]
        monkeypatch.setattr("apd_scrap.pipeline.time.sleep", lambda s: None)
        avisos = []
        monkeypatch.setattr(pipeline, "_avisar_api_caida", lambda d, e: avisos.append(d) or 1)
        codigo = pipeline.run_lectura("MERLO")
        assert codigo == 1
        assert len(avisos) == 1

    def test_esperas_por_defecto_5_15_30_min(self):
        esperas = ScrapingPipeline(logger=logging.getLogger("test_esperas"))._esperas_corrida()
        assert esperas == [300.0, 900.0, 1800.0]

    def test_override_por_entorno_desactiva_reintentos(self, monkeypatch):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "0")
        pipeline = ScrapingPipeline(logger=logging.getLogger("test_override"))
        assert pipeline._esperas_corrida() == []

    def test_override_por_entorno_valores_personalizados(self, monkeypatch):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "2,10")
        pipeline = ScrapingPipeline(logger=logging.getLogger("test_override"))
        assert pipeline._esperas_corrida() == [120.0, 600.0]

    def test_override_invalido_usa_defecto(self, monkeypatch):
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "abc")
        pipeline = ScrapingPipeline(logger=logging.getLogger("test_override"))
        assert pipeline._esperas_corrida() == [300.0, 900.0, 1800.0]

    def test_sin_reintentos_falla_directo(self, monkeypatch, tmp_path):
        """Con APD_LECTURA_REINTENTOS_MIN=0 no hay corridas extra ni esperas."""
        import requests as rq

        monkeypatch.chdir(tmp_path)

        class ScraperCaido(APDScraper):
            llamadas = 0

            def fetch_all_records(self, distrito, *args, estado=None, **kwargs):
                ScraperCaido.llamadas += 1
                raise rq.exceptions.ConnectionError("API caída")

        pipeline = ScrapingPipeline(
            logger=logging.getLogger("test_sin_reintentos"), scraper=ScraperCaido()
        )
        monkeypatch.setenv("APD_LECTURA_REINTENTOS_MIN", "0")
        avisos = []
        monkeypatch.setattr(pipeline, "_avisar_api_caida", lambda d, e: avisos.append(d) or 1)
        assert pipeline.run_lectura("MERLO") == 1
        assert ScraperCaido.llamadas == 1
        assert len(avisos) == 1
