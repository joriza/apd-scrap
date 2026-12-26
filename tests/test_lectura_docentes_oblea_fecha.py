"""Tests: oblea define incumbencias (S1) y fecha de contenido en informe (S2/S3)."""

import json
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from apd_scrap.docentes import Docente
from apd_scrap.escalafon import materias_de_oblea
from apd_scrap.pipeline import ScrapingPipeline


def _doc(nombre, chat_id, distritos, materias=None, modo="incluir"):
    return Docente(
        nombre=nombre,
        chat_id=chat_id,
        distritos=distritos,
        materias=materias or [],
        materias_modo=modo,
    )


def _docs_con_ts(ige_base, timestamp, n=2):
    docs = []
    for i in range(n):
        docs.append(
            {
                "ige": ige_base + i,
                "estado": "Publicada",
                "areaincumbencia": "LT1" if i == 0 else "*RA",
                "escuela": "ESC",
                "domiciliodesempeno": "DOM",
                "supl_revista": "S",
                "lunes": "08:00",
                "martes": "",
                "miercoles": "",
                "jueves": "",
                "viernes": "",
                "sabado": "",
                "timestamp": timestamp,
            }
        )
    return docs


def _scraper(por_distrito):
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
def capturar():
    """Captura generar_pdf (fecha_label incluido) y Notificador fake."""
    envios, pdfs, fechas = [], [], []

    class _FakeNotif:
        def __init__(self, logger=None, chat_id=None):
            self.chat_id = chat_id

        def reporte(self, fecha_label, distrito, *a):
            envios.append(self.chat_id)
            return True

        def reporte_vacio(self, fecha_label, distrito, *a):
            envios.append(self.chat_id)
            return True

        def sin_ofertas(self, distrito):
            envios.append(self.chat_id)
            return True

        def sin_ofertas_materias(self, distrito, publicadas=0):
            envios.append(("sin_materias", self.chat_id))
            return True

        def api_caida(self, distrito):
            return True

    def _pdf(fecha, distrito, cand, elegidos, causas, ruta, **k):
        pdfs.append(ruta)
        fechas.append(fecha)

    with (
        patch("apd_scrap.notificador.Notificador", _FakeNotif),
        patch("apd_scrap.reporte.generar_pdf", _pdf),
    ):
        yield {"envios": envios, "pdfs": pdfs, "fechas": fechas}


# --- S1: oblea define incumbencias -----------------------------------------


def test_materias_de_oblea_extrae_cargoareas():
    filas = [
        {"cargoarea": "*RA", "total": "40", "denominacion": "x"},
        {"cargoarea": " /pr ", "total": "41", "denominacion": "y"},
        {"cargoarea": None, "total": "1", "denominacion": "z"},
        "fila-ilegible",
    ]
    assert materias_de_oblea(filas) == {"*RA", "/PR"}


def test_todo_incluido_sin_oblea_no_informa_materias(capturar, tmp_path, monkeypatch):
    """S1: docente sin whitelist manual ni exclusiones y sin oblea -> sin incumbencias."""
    monkeypatch.chdir(tmp_path)  # sin docentes/obleas/ -> sin oblea
    scraper = _scraper({"MERLO": _docs_con_ts(100, "2026-10-30T00:00:00Z")})
    p = ScrapingPipeline(scraper=scraper)
    rc = p.run_lectura_docentes([_doc("Sin Oblea", 1, ["MERLO"], modo="excluir")], enviar=True)
    assert rc == 0
    assert capturar["pdfs"] == []  # sin incumbencias: no hay PDF
    assert capturar["envios"] == [("sin_materias", 1)]


def test_oblea_define_materias_informadas(capturar, tmp_path, monkeypatch):
    """S1: con oblea cargada, solo sus cargoarea son incumbencias."""
    monkeypatch.chdir(tmp_path)
    obleas = tmp_path / "docentes" / "obleas"
    obleas.mkdir(parents=True)
    (obleas / "oblea-test-2026.json").write_text(
        json.dumps(
            {
                "anio": 2026,
                "filas": [
                    {"cargoarea": "*RA", "total": "40", "denominacion": "x"},
                ],
            }
        ),
        encoding="utf-8",
    )
    # snapshot con LT1 y *RA: con oblea [*RA] solo *RA es incumbencia -> LT1 fuera
    scraper = _scraper({"MERLO": _docs_con_ts(100, "2026-10-30T00:00:00Z")})
    p = ScrapingPipeline(scraper=scraper)
    rc = p.run_lectura_docentes([_doc("Oblea Test", 1, ["MERLO"], modo="excluir")], enviar=True)
    assert rc == 0
    assert len(capturar["pdfs"]) == 1  # hay informe (*RA elegible)


def test_whitelist_manual_sin_oblea_conserva_piso_global(capturar, tmp_path, monkeypatch):
    """S1 (aclaración L2): docente con whitelist manual no requiere oblea."""
    monkeypatch.chdir(tmp_path)
    scraper = _scraper({"MERLO": _docs_con_ts(100, "2026-10-30T00:00:00Z")})
    p = ScrapingPipeline(scraper=scraper)
    rc = p.run_lectura_docentes(
        [_doc("Manual", 1, ["MERLO"], materias=["*RA"], modo="incluir")], enviar=True
    )
    assert rc == 0
    assert len(capturar["pdfs"]) == 1  # *RA pasa por whitelist manual


# --- S2/S3: fecha de contenido ---------------------------------------------


def test_fecha_del_informe_es_la_del_contenido(capturar, tmp_path, monkeypatch):
    """S2: la fecha del PDF es la del snapshot, no la de emisión."""
    monkeypatch.chdir(tmp_path)
    obleas = tmp_path / "docentes" / "obleas"
    obleas.mkdir(parents=True)
    (obleas / "oblea-test-2026.json").write_text(
        json.dumps(
            {"anio": 2026, "filas": [{"cargoarea": "*RA", "total": "40", "denominacion": "x"}]}
        ),
        encoding="utf-8",
    )
    scraper = _scraper({"MERLO": _docs_con_ts(100, "2026-10-30T08:00:00Z")})
    p = ScrapingPipeline(scraper=scraper)
    p.run_lectura_docentes([_doc("Oblea Test", 1, ["MERLO"], modo="excluir")], enviar=True)
    assert capturar["fechas"] == ["2026-10-30"]


def test_fecha_sin_timestamp_caen_a_emision(capturar, tmp_path, monkeypatch):
    """S2: sin timestamp valido en docs -> fecha de emision (hoy)."""
    monkeypatch.chdir(tmp_path)
    obleas = tmp_path / "docentes" / "obleas"
    obleas.mkdir(parents=True)
    (obleas / "oblea-test-2026.json").write_text(
        json.dumps(
            {"anio": 2026, "filas": [{"cargoarea": "*RA", "total": "40", "denominacion": "x"}]}
        ),
        encoding="utf-8",
    )
    scraper = _scraper({"MERLO": _docs_con_ts(100, None)})
    p = ScrapingPipeline(scraper=scraper)
    p.run_lectura_docentes([_doc("Oblea Test", 1, ["MERLO"], modo="excluir")], enviar=True)
    assert capturar["fechas"] == [datetime.now().strftime("%Y-%m-%d")]


# --- Fix: PDFs del modo docentes en output.directory ------------------------


def test_pdfs_del_modo_docentes_van_a_output_directory(capturar, tmp_path, monkeypatch):
    """Los PDFs del modo docentes se escriben en output.directory, no en cwd."""
    monkeypatch.chdir(tmp_path)
    salida = tmp_path / "salida"
    monkeypatch.setenv("APD_OUTPUT_DIR", str(salida))
    scraper = _scraper({"MERLO": _docs_con_ts(100, "2026-10-30T00:00:00Z")})
    p = ScrapingPipeline(scraper=scraper)
    rc = p.run_lectura_docentes(
        [_doc("Manual", 1, ["MERLO"], materias=["*RA"], modo="incluir")], enviar=True
    )
    assert rc == 0
    assert len(capturar["pdfs"]) == 1
    ruta = Path(capturar["pdfs"][0])
    assert ruta.parent == salida
    assert salida.is_dir()
