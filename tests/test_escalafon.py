"""Tests de la comparación de escalafón con oblea (T7.2, Bloque 1).

Spec S14: bono residencia (+5) en la comparación de escalafón; la oblea
puntúa por (cargoarea, rama); el nivel de la oferta (descnivelmodalidad)
mapea a la denominación de la fila de oblea ("SECUNDARIA (E)"). Fallo
suave: sin oblea o sin fila para la incumbencia, la sección se omite.
"""

from __future__ import annotations

import json

from apd_scrap.escalafon import (
    FilaOblea,
    PuntajeDocente,
    cargar_filas_oblea,
    indice_puntajes,
    normalizar_nivel,
    posicion_estimada,
    puntaje_para,
)

FILAS = [
    {
        "cargoarea": "/PR",
        "rama": "L",
        "denominacion": "ADULTOS y CENS (L)",
        "total": "47.35",
        "puntaje_base": "25.00",
    },
    {
        "cargoarea": "/PR",
        "rama": "E",
        "denominacion": "SECUNDARIA (E)",
        "total": "46.35",
        "puntaje_base": "25.00",
    },
    {
        "cargoarea": "NTI",
        "rama": "T",
        "denominacion": "ARTISTICA (T)",
        "total": "38.29",
        "puntaje_base": "18.00",
    },
]


def _indice() -> dict[tuple[str, str], FilaOblea]:
    return indice_puntajes([dict(f) for f in FILAS])


class TestNormalizar:
    def test_sin_acentos_y_mayusculas(self):
        assert normalizar_nivel("TÉCNICO Profesional ") == "TECNICO PROFESIONAL"

    def test_nulo(self):
        assert normalizar_nivel(None) == ""
        assert normalizar_nivel("") == ""


class TestIndice:
    def test_clave_cargoarea_nivel(self):
        idx = _indice()
        assert idx[("/PR", "SECUNDARIA")].total == "46.35"
        assert idx[("/PR", "ADULTOS Y CENS")].total == "47.35"

    def test_fila_sin_total_se_ignora(self):
        idx = indice_puntajes(
            [{"cargoarea": "X1", "denominacion": "SECUNDARIA (E)", "total": None}]
        )
        assert idx == {}


class TestPuntajePara:
    def test_match_exacto_nivel(self):
        p = puntaje_para(_indice(), "/PR", "SECUNDARIA", residencia=None, distrito_oferta="MERLO")
        assert isinstance(p, PuntajeDocente)
        assert p.base == 25.00
        assert p.bono == 0.0
        assert p.total == 46.35
        assert p.rama == "E"

    def test_bono_residencia(self):
        p = puntaje_para(
            _indice(), "/PR", "SECUNDARIA", residencia="MERLO", distrito_oferta="MERLO"
        )
        assert p is not None
        assert p.bono == 5.0
        assert p.total == 51.35

    def test_residencia_en_otro_distrito_no_bono(self):
        p = puntaje_para(
            _indice(), "/PR", "SECUNDARIA", residencia="MORENO", distrito_oferta="MERLO"
        )
        assert p is not None
        assert p.bono == 0.0
        assert p.total == 46.35

    def test_sin_residencia_declarada_no_bono(self):
        p = puntaje_para(_indice(), "/PR", "SECUNDARIA", residencia=None, distrito_oferta="MERLO")
        assert p is not None
        assert p.bono == 0.0

    def test_nivel_sin_match_devuelve_none(self):
        assert (
            puntaje_para(_indice(), "/PR", "INICIAL", residencia="MERLO", distrito_oferta="MERLO")
            is None
        )

    def test_incumbencia_sin_match_devuelve_none(self):
        assert (
            puntaje_para(
                _indice(), "ZZZ", "SECUNDARIA", residencia="MERLO", distrito_oferta="MERLO"
            )
            is None
        )

    def test_nivel_vacio_o_desconocido(self):
        assert (
            puntaje_para(_indice(), "/PR", None, residencia="MERLO", distrito_oferta="MERLO")
            is None
        )


class TestPosicion:
    def test_cuenta_estrictamente_mayores(self):
        # 50.00 > 46.35 => docente queda 2º de 3; empates no lo desplazan
        pos, cant = posicion_estimada(46.35, [50.0, 40.0, 46.35])
        assert (pos, cant) == (2, 3)

    def test_sin_postulantes(self):
        assert posicion_estimada(46.35, []) == (None, 0)

    def test_docente_primero(self):
        assert posicion_estimada(55.0, [50.0, 40.0]) == (1, 2)


class TestCargarOblea:
    def test_carga_json_artefacto(self, tmp_path):
        ruta = tmp_path / "oblea.json"
        ruta.write_text(json.dumps({"anio": "2027", "filas": FILAS}), encoding="utf-8")
        filas = cargar_filas_oblea(ruta)
        assert len(filas) == 3

    def test_archivo_ausente_devuelve_vacio(self, tmp_path):
        assert cargar_filas_oblea(tmp_path / "no-existe.json") == []

    def test_json_corrupto_devuelve_vacio(self, tmp_path):
        ruta = tmp_path / "oblea.json"
        ruta.write_text("{no es json", encoding="utf-8")
        assert cargar_filas_oblea(ruta) == []


class TestPrivacidad:
    def test_no_loguea_cuil(self, caplog):
        import logging

        from apd_scrap.escalafon import cargar_filas_oblea

        with caplog.at_level(logging.DEBUG, logger="apd_scrap"):
            cargar_filas_oblea("docentes/obleas/1-izaguirre_jorge-2027.json")
        assert "20217355827" not in caplog.text


class TestInforme:
    def test_texto_postulantes_con_escalafon(self):
        from apd_scrap.enriquecimiento import InfoElegido, texto_postulantes

        info = InfoElegido(
            postulantes=6,
            ganador=None,
            puntaje_docente=PuntajeDocente("/PR", "E", 25.0, 5.0, 51.35),
            posicion=2,
            postulantes_con_puntaje=6,
        )
        t = texto_postulantes(info)
        assert "Vos: 51.35" in t
        assert "(+5 residencia)" in t
        assert "pos. est. 2/6" in t

    def test_texto_postulantes_sin_escalafon_igual_que_antes(self):
        from apd_scrap.enriquecimiento import InfoElegido, texto_postulantes

        info = InfoElegido(postulantes=3, ganador="Pérez, Juan")
        assert texto_postulantes(info) == "3 · Ganador: Pérez, Juan"

    def test_loader_distrito_residencia(self, tmp_path):
        from apd_scrap.docentes import cargar_docentes

        d = tmp_path / "t.yaml"
        d.write_text(
            "nombre: Test\ndistritos: [MERLO]\ndistrito_residencia: merlo\n", encoding="utf-8"
        )
        doc = cargar_docentes(tmp_path)[0]
        assert doc.distrito_residencia == "MERLO"

    def test_loader_sin_residencia_es_none(self, tmp_path):
        from apd_scrap.docentes import cargar_docentes

        d = tmp_path / "t.yaml"
        d.write_text("nombre: Test\ndistritos: [MERLO]\n", encoding="utf-8")
        assert cargar_docentes(tmp_path)[0].distrito_residencia is None
