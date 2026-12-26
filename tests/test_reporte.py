"""Tests de reporte.py: columna de reemplazado en suplencias, total de
Publicadas de la API y equipo en el pie."""

import os
import socket

from apd_scrap.reporte import _fila_oferta, generar_pdf, texto_ejecucion


def _oferta(**overrides):
    base = {
        "supl_revista": "S",
        "ige": 1234567,
        "areaincumbencia": "FQA",
        "escuela": "ESCUELA 25",
        "domiciliodesempeno": "CALLE 1",
        "lunes": "8 a 12",
        "reemp_apeynom": "PEREZ JUAN",
    }
    for dia in ("martes", "miercoles", "jueves", "viernes", "sabado"):
        base[dia] = None
    base.update(overrides)
    return base


def test_suplente_muestra_reemplazado():
    """Suplente con reemp_apeynom: la última columna dice a quién reemplaza.

    Ajuste del usuario (2026-12-26): sin el prefijo "Reemplaza a: " — la
    cabecera ya lo indica y el ancho de la columna no cambia.
    """
    fila = _fila_oferta(_oferta())
    assert fila[-1] == "PEREZ JUAN"


class TestGenerarPdf:
    def test_pdf_incluye_total_publicadas_de_api(self, tmp_path, monkeypatch):
        """El encabezado muestra cuántas Publicadas devolvió la API (S nuevo)."""
        from pypdf import PdfReader

        monkeypatch.chdir(tmp_path)
        generar_pdf("2026-12-21", "MERLO", [], [], {}, "test.pdf", publicadas=45)
        assert (tmp_path / "test.pdf").stat().st_size > 0
        texto = PdfReader("test.pdf").pages[0].extract_text()
        assert "45 Publicadas" in texto

    def test_pdf_sin_publicadas_mantiene_formato_previo(self, tmp_path, monkeypatch):
        """Sin el total (param opcional), el PDF se genera igual que antes."""
        monkeypatch.chdir(tmp_path)
        generar_pdf("2026-12-21", "MERLO", [], [], {}, "test.pdf")
        assert (tmp_path / "test.pdf").stat().st_size > 0


class TestTextoEjecucion:
    def test_local_incluye_nombre_del_equipo(self, monkeypatch):
        """Fuera de GitHub: el pie indica el equipo que generó el PDF."""
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        texto = texto_ejecucion()
        equipo = os.environ.get("COMPUTERNAME") or socket.gethostname()
        assert texto.startswith("ejecución")
        assert equipo in texto


def test_provisto_no_muestra_reemplazado():
    """Provisto ('P'): la última columna queda vacía aunque venga un nombre."""
    fila = _fila_oferta(_oferta(supl_revista="P"))
    assert fila[-1] == ""


def test_suplente_sin_nombre_no_muestra_reemplazado():
    """Suplente sin reemp_apeynom (vacío o None): la última columna queda vacía."""
    assert _fila_oferta(_oferta(reemp_apeynom="   "))[-1] == ""
    assert _fila_oferta(_oferta(reemp_apeynom=None))[-1] == ""


def test_pdf_motivo_escuela_con_justificacion(tmp_path):
    """T8/S8: la caída de escuela con estado 'caida' muestra el motivo propio."""
    from pypdf import PdfReader

    from apd_scrap.embudo import _clave_escuela

    fila = {
        "ige": 1,
        "areaincumbencia": "APE",
        "escuela": "0071MS0002",
        "domiciliodesempeno": "Deseado 1525",
        "supl_revista": "S",
        "lunes": "08:00-12:00",
        "martes": "",
        "miercoles": "",
        "jueves": "",
        "viernes": "",
        "sabado": "",
    }
    ruta = str(tmp_path / "test.pdf")
    clave = _clave_escuela("0071MS0002")
    generar_pdf(
        "2026-12-27",
        "MERLO",
        [fila],
        [],
        {1: {"CAUSA_ESCUELA_EXCLUIDA"}},
        ruta,
        motivos_escuela={clave: "lejos de mi residencia"},
    )
    texto = PdfReader(ruta).pages[0].extract_text()
    assert "Escuela excluida" in texto
    assert "lejos de mi residencia" in texto
