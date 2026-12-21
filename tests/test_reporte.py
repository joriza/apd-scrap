"""Tests de reporte.py: columna de reemplazado en suplencias."""

from apd_scrap.reporte import _fila_oferta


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
    """Suplente con reemp_apeynom: la última columna dice a quién reemplaza."""
    fila = _fila_oferta(_oferta())
    assert fila[-1] == "Reemplaza a: PEREZ JUAN"


def test_provisto_no_muestra_reemplazado():
    """Provisto ('P'): la última columna queda vacía aunque venga un nombre."""
    fila = _fila_oferta(_oferta(supl_revista="P"))
    assert fila[-1] == ""


def test_suplente_sin_nombre_no_muestra_reemplazado():
    """Suplente sin reemp_apeynom (vacío o None): la última columna queda vacía."""
    assert _fila_oferta(_oferta(reemp_apeynom="   "))[-1] == ""
    assert _fila_oferta(_oferta(reemp_apeynom=None))[-1] == ""
