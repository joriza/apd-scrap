"""Detección de ofertas que cambiaron de estado en un refresco."""

from apd_scrap.pipeline import iges_con_cambio_estado


def test_detecta_cambio_de_estado():
    prev = {100: "Publicada", 200: "Publicada"}
    docs = [
        {"ige": 100, "estado": "Designada"},
        {"ige": 200, "estado": "Publicada"},
    ]
    assert iges_con_cambio_estado(prev, docs) == [100]


def test_excluye_ofertas_nuevas():
    """Una oferta que no existía antes no cuenta como cambio."""
    prev = {100: "Publicada"}
    docs = [
        {"ige": 100, "estado": "Publicada"},
        {"ige": 300, "estado": "Designada"},
    ]
    assert iges_con_cambio_estado(prev, docs) == []


def test_ignora_estado_vacio_o_ige_invalido():
    prev = {100: "Publicada", 200: "Designada"}
    docs = [
        {"ige": 100, "estado": None},
        {"ige": None, "estado": "Designada"},
        {"ige": 200, "estado": "Designada"},
    ]
    assert iges_con_cambio_estado(prev, docs) == []


def test_resultado_ordenado_por_ige():
    prev = {300: "Publicada", 100: "Publicada", 200: "Publicada"}
    docs = [
        {"ige": 300, "estado": "Designada"},
        {"ige": 100, "estado": "Anulada"},
        {"ige": 200, "estado": "Publicada"},
    ]
    assert iges_con_cambio_estado(prev, docs) == [100, 300]
