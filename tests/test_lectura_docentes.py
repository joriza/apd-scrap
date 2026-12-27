"""Tests del modo lectura multi-docente (unión de distritos, embudo por docente)."""

from unittest.mock import MagicMock, patch

import pytest

from apd_scrap.docentes import Docente
from apd_scrap.pipeline import ScrapingPipeline


def _doc(nombre, chat_id, distritos):
    return Docente(nombre=nombre, chat_id=chat_id, distritos=distritos)


def _docs(ige_base, n=2):
    return [
        {
            "ige": ige_base + i,
            "estado": "Publicada",
            "areaincumbencia": "*RA",
            "escuela": "ESC",
            "domiciliodesempeno": "DOM",
            "supl_revista": "S",
            "lunes": "08:00",
            "martes": "",
            "miercoles": "",
            "jueves": "",
            "viernes": "",
            "sabado": "",
        }
        for i in range(n)
    ]


def _scraper(por_distrito):
    """Mock de APDScraper: fetch por distrito + registro de llamadas."""
    llamado = []
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.__exit__.return_value = None

    def fetch(distrito, estado=None, ige_minimo=None):
        llamado.append(distrito)
        return {"response": {"docs": por_distrito.get(distrito, [])}}

    fake.fetch_all_records.side_effect = fetch
    fake.llamadas = llamado
    return fake


@pytest.fixture
def enviar_ok():
    """Parchea Notificador, generar_pdf y captura los envíos."""
    envios = []

    class _FakeNotif:
        def __init__(self, logger=None, chat_id=None):
            self.chat_id = chat_id
            self._ok = True

        def sin_ofertas_materias(self, distrito, publicadas=0):
            return True

        def reporte(self, fecha_label, distrito, *a):
            envios.append((self.chat_id, distrito))
            return self._ok

        def reporte_vacio(self, fecha_label, distrito, *a):
            envios.append((self.chat_id, distrito))
            return self._ok

        def sin_ofertas(self, distrito):
            envios.append((self.chat_id, distrito))
            return self._ok

        def vacio_global(self, distrito):
            envios.append((self.chat_id, distrito))
            return self._ok

        def api_caida(self, distrito):
            return self._ok

    pdfs = []

    def _pdf(fecha, distrito, cand, elegidos, causas, ruta, **k):
        pdfs.append(ruta)

    with (
        patch("apd_scrap.notificador.Notificador", _FakeNotif),
        patch("apd_scrap.reporte.generar_pdf", _pdf),
    ):
        yield envios, pdfs


def test_union_distritos_ingesta_una_vez(enviar_ok):
    envios, _ = enviar_ok
    scraper = _scraper({"MERLO": _docs(100), "MORON": _docs(200)})
    p = ScrapingPipeline(scraper=scraper)
    docentes = [_doc("A", 1, ["MERLO"]), _doc("B", 2, ["MERLO", "MORON"])]
    rc = p.run_lectura_docentes(docentes, enviar=True)
    assert rc == 0
    # ingesta: una llamada por distrito de la unión, sin repeticiones
    assert sorted(scraper.llamadas) == ["MERLO", "MORON"]
    # un envío por docente a su chat_id, con sus distritos agregados
    assert sorted(envios) == [(1, "MERLO"), (2, "MERLO+MORON")]


def test_fallo_suave_un_docente_no_corta_los_demas(enviar_ok):
    envios, _ = enviar_ok
    scraper = _scraper({"MERLO": _docs(100)})

    class _NotifConFallo:
        def __init__(self, logger=None, chat_id=None):
            self.chat_id = chat_id

        def reporte(self, *a):
            envios.append(self.chat_id)
            return self.chat_id != 2  # el chat 2 falla

        def reporte_vacio(self, *a):
            envios.append(self.chat_id)
            return self.chat_id != 2

        def sin_ofertas(self, *a):
            return True

        def api_caida(self, *a):
            return True

    with patch("apd_scrap.notificador.Notificador", _NotifConFallo):
        p = ScrapingPipeline(scraper=scraper)
        rc = p.run_lectura_docentes([_doc("A", 1, ["MERLO"]), _doc("B", 2, ["MERLO"])], enviar=True)
    assert rc == 1
    assert envios == [1, 2]  # se intentó enviar a ambos


def test_docente_sin_ofertas_recibe_latido(enviar_ok):
    envios, _ = enviar_ok
    scraper = _scraper({})  # sin ofertas en ningún distrito
    p = ScrapingPipeline(scraper=scraper)
    rc = p.run_lectura_docentes([_doc("A", 1, ["MERLO"])], enviar=True)
    assert rc == 0
    assert envios == [(1, "MERLO")]


def test_docente_vacio_global_corroborado_usa_mensaje_distinto():
    avisos = []

    class _FakeNotif:
        def __init__(self, logger=None, chat_id=None):
            self.chat_id = chat_id

        def vacio_global(self, distrito):
            avisos.append(("vacio_global", self.chat_id, distrito))
            return True

        def sin_ofertas(self, distrito):
            avisos.append(("sin_ofertas", self.chat_id, distrito))
            return True

    scraper = MagicMock()
    scraper.__enter__.return_value = scraper
    scraper.__exit__.return_value = None
    scraper.fetch_all_records.return_value = None
    with patch("apd_scrap.notificador.Notificador", _FakeNotif):
        p = ScrapingPipeline(scraper=scraper)
        rc = p.run_lectura_docentes([_doc("A", 1, ["MERLO"])], enviar=True)
    assert rc == 0
    assert avisos == [("vacio_global", 1, "MERLO")]


def test_docente_fetch_error_reintenta_y_avisa_api_caida(monkeypatch):
    from apd_scrap.exceptions import ApiConsistencyError

    monkeypatch.setattr("apd_scrap.pipeline.time.sleep", lambda s: None)
    avisos = []

    class _FakeNotif:
        def __init__(self, logger=None, chat_id=None):
            self.chat_id = chat_id

        def api_caida(self, distrito):
            avisos.append((self.chat_id, distrito))
            return True

    scraper = MagicMock()
    scraper.__enter__.return_value = scraper
    scraper.__exit__.return_value = None
    scraper.fetch_all_records.side_effect = ApiConsistencyError("anomalia")
    with patch("apd_scrap.notificador.Notificador", _FakeNotif):
        p = ScrapingPipeline(scraper=scraper)
        p._esperas_corrida = lambda: [0.0, 0.0]
        rc = p.run_lectura_docentes([_doc("A", 1, ["MERLO"])], enviar=True)
    assert rc == 0
    assert scraper.fetch_all_records.call_count == 3
    assert avisos == [(1, "MERLO")]


def test_sin_docentes_devuelve_error(enviar_ok):
    p = ScrapingPipeline(scraper=_scraper({}))
    assert p.run_lectura_docentes([], enviar=True) == 1


def test_pdf_en_output_directory(enviar_ok, tmp_path):
    """El PDF por docente se escribe en output.directory (S3)."""
    _, pdfs = enviar_ok
    out_dir = tmp_path / "salida"

    class _Config:
        OUTPUT_DIR = str(out_dir)

        def get(self, key, default=None):
            return default

    scraper = _scraper({"MERLO": _docs(100)})
    p = ScrapingPipeline(config=_Config(), scraper=scraper)
    rc = p.run_lectura_docentes([_doc("A", 1, ["MERLO"])], enviar=True)
    assert rc == 0
    assert len(pdfs) == 1
    pdf_path = pdfs[0]
    assert pdf_path.startswith(str(out_dir))
    assert out_dir.is_dir()


def test_pdf_uno_por_docente(enviar_ok):
    _, pdfs = enviar_ok
    scraper = _scraper({"MERLO": _docs(100)})
    p = ScrapingPipeline(scraper=scraper)
    p.run_lectura_docentes([_doc("A", 1, ["MERLO"]), _doc("B", 2, ["MERLO"])], enviar=True)
    assert len(pdfs) == 2
    assert len(set(pdfs)) == 2  # rutas distintas por docente (slug en el nombre)


def test_caption_con_nombre_docente():
    import apd_scrap.utils.telegram as tg

    caption = tg.construir_caption("2026-12-23", "MERLO", 1, 2, 0, 10, docente="Jorge Izaguirre")
    assert "Jorge Izaguirre" in caption
    # sin docente: idéntico al formato actual
    caption_sin = tg.construir_caption("2026-12-23", "MERLO", 1, 2, 0, 10)
    assert "Jorge Izaguirre" not in caption_sin


def test_docente_sin_chat_no_envia_y_no_falla(enviar_ok, monkeypatch):
    """Docente sin chat_id: se omite del envío (no es fallo de corrida)."""
    from unittest.mock import MagicMock, patch

    import apd_scrap.pipeline as pl
    import apd_scrap.utils.telegram as tg
    from apd_scrap.docentes import Docente

    enviados = []
    monkeypatch.setattr(tg, "send_mensaje", lambda texto, chat_id: enviados.append(chat_id) or True)
    monkeypatch.setattr(
        tg, "send_document", lambda ruta, chat_id, caption: enviados.append(chat_id) or True
    )
    docente = Docente(
        nombre="Pendiente",
        chat_id=None,  # sin alta en el bot
        distritos=["MERLO"],
        materias=["*RA"],
        horarios_ocupados=[{"dia": "LUN", "horario": "08:30-12:30", "escuela": "MS0005"}],
    )
    scraper = MagicMock()
    scraper.__enter__.return_value = scraper
    scraper.__exit__.return_value = None
    scraper.fetch_all_records.return_value = {"response": {"docs": _docs(300, n=1)}}

    with patch("apd_scrap.notificador.Notificador", MagicMock()):
        p = pl.ScrapingPipeline(scraper=scraper)
        rc = p.run_lectura_docentes([docente], enviar=True)
    assert rc == 0  # no es fallo
    assert enviados == []  # nada enviado a su nombre
