"""Tests del módulo hoja de dominio (specs S1-S5 del ODD B3)."""

from pathlib import Path

import pytest

from apd_scrap import dominio, embudo, traslados
from apd_scrap.database import schema


def test_asignaturas_autorizadas_es_mismo_objeto_que_schema():
    assert schema.ASIGNATURAS_AUTORIZADAS is dominio.ASIGNATURAS_AUTORIZADAS


def test_asignaturas_autorizadas_no_vacia_y_codigos_en_mayusculas():
    assert dominio.ASIGNATURAS_AUTORIZADAS
    assert all(codigo == codigo.upper() for codigo in dominio.ASIGNATURAS_AUTORIZADAS)


@pytest.mark.parametrize(
    ("entrada", "esperada"),
    [
        ("0136DM0453", "DM0453"),
        ("DM0453", "DM0453"),
        ("abc", "abc"),
        ("", ""),
        ("  abc  ", "abc"),
    ],
)
def test_clave_escuela(entrada, esperada):
    assert dominio.clave_escuela(entrada) == esperada


@pytest.mark.parametrize("escuela", ["0136DM0453", "DM0453", "abc", "", "  x  "])
def test_alias_delegados_equivalen_a_dominio(escuela):
    esperada = dominio.clave_escuela(escuela)
    assert embudo._clave_escuela(escuela) == esperada
    assert traslados._clave(escuela) == esperada


def test_archivo_coords_anclado_al_directorio_del_repo():
    raiz = Path(__file__).resolve().parent.parent
    assert Path(traslados.ARCHIVO_COORDS) == raiz / "escuelas_coords.json"
