"""Tests del extractor de oblea ServaDDo (Fase 2, Etapa 6).

Spec S13 de odd/tasks/multi-docente-fase2.md:
- params base64 documento(DNI)/anio/listado=oficial;
- cookie z31tst3mp3l exigida por el servidor;
- unidad = FILA (cargoarea, rama); NO agregar filas de la misma incumbencia;
- puntaje base = "Por Título"; total = td sin rpi siguiente al rpi="bonificante";
- denominación desde la primera columna (no inferir del código);
- DNI/CUIL fuera de logs (fixtures anonimizados).
"""

from __future__ import annotations

import base64
import logging

import pytest

from apd_scrap.oblea import FilaOblea, construir_url, parsear_oblea

FIXTURE_HTML = """
<html><body>
<table id="puntajes">
<tr><th>Rama</th><th>Area</th><th>Titulo</th><th>Bon</th><th>Total</th></tr>
<tr>
  <td>ADULTOS y CENS (L)</td>
  <td><span class="cargoarea">C3Z</span></td>
  <td rpi="titulo">18.00</td>
  <td rpi="promtitulo">6.00</td>
  <td rpi="cargotitular">4.00</td>
  <td rpi="bonificante">5.00</td>
  <td>38.29</td>
  <td rpi="promedio">38.29</td>
  <td>Motivo X</td>
  <td>2027-01-01</td>
</tr>
<tr>
  <td>SECUNDARIO (I)</td>
  <td><span class="cargoarea">NTI</span></td>
  <td rpi="titulo">18.00</td>
  <td rpi="promtitulo">7.00</td>
  <td rpi="cargotitular">5.00</td>
  <td rpi="bonificante">4.85</td>
  <td>39.85</td>
  <td rpi="promedio">39.85</td>
  <td></td>
  <td>2027-01-02</td>
</tr>
<tr>
  <td>TECNICO PROFESIONAL (T)</td>
  <td><span class="cargoarea">NTI</span></td>
  <td rpi="titulo">18.00</td>
  <td rpi="promtitulo">8.00</td>
  <td rpi="cargotitular">6.00</td>
  <td rpi="bonificante">5.35</td>
  <td>42.35</td>
  <td rpi="promedio">42.35</td>
  <td></td>
  <td>2027-01-03</td>
</tr>
</table>
</body></html>
"""


class TestUrl:
    def test_parametros_base64(self):
        from urllib.parse import unquote

        url = unquote(construir_url("20300000000", "2027"))
        assert "documento=" in url
        assert base64.b64encode(b"20300000000").decode() in url
        assert base64.b64encode(b"2027").decode() in url
        assert "listado=" + base64.b64encode(b"oficial").decode() in url

    def test_tipo_opcional(self):
        url = construir_url("20300000000", "2027", tipo="ap")
        assert "tipo=" in url

    def test_sin_tipo_no_hay_parametro(self):
        url = construir_url("20300000000", "2027")
        assert "tipo=" not in url


class TestParser:
    def test_filas_extraidas(self):
        filas = parsear_oblea(FIXTURE_HTML)
        assert len(filas) == 3
        assert all(isinstance(f, FilaOblea) for f in filas)

    def test_unidad_fila_no_agrega_misma_incumbencia(self):
        # NTI aparece 2 veces (rama E y T): quedan 2 filas separadas, sin sumar
        filas = parsear_oblea(FIXTURE_HTML)
        nti = [f for f in filas if f.cargoarea == "NTI"]
        assert len(nti) == 2
        assert {f.total for f in nti} == {"39.85", "42.35"}

    def test_total_es_td_sin_rpi_tras_bonificante(self):
        filas = parsear_oblea(FIXTURE_HTML)
        assert filas[0].total == "38.29"  # el td sin atributo rpi
        assert filas[0].promedio == "38.29"
        assert filas[0].bonificante == "5.00"
        assert filas[0].puntaje_base == "18.00"

    def test_denominacion_de_primera_columna(self):
        filas = parsear_oblea(FIXTURE_HTML)
        assert filas[0].denominacion == "ADULTOS y CENS (L)"

    def test_motivo_y_fecha(self):
        filas = parsear_oblea(FIXTURE_HTML)
        assert filas[0].motivo == "Motivo X"
        assert filas[0].fecha == "2027-01-01"

    def test_html_sin_filas(self):
        assert parsear_oblea("<html><body>shell anti-bot</body></html>") == []

    def test_fila_malformada_no_rompe(self):
        roto = FIXTURE_HTML.replace("<td>38.29</td>", "")
        filas = parsear_oblea(roto)
        # sin el td del total, el primer td sin rpi posterior pasa a ser el
        # motivo (ambigüedad inherente): lo que se pide es NO romper
        assert len(filas) == 3
        assert filas[0].puntaje_base == "18.00"
        assert filas[0].promedio == "38.29"


class TestPrivacidad:
    def test_dni_no_aparece_en_logs(self, caplog):
        caplog.set_level(logging.DEBUG, logger="apd_scrap")
        # la construcción de URL no debe loguear el documento
        with caplog.at_level(logging.DEBUG, logger="apd_scrap"):
            construir_url("20300000000", "2027")
        assert "20300000000" not in caplog.text
        parsear_oblea(FIXTURE_HTML)
        assert "20300000000" not in caplog.text


@pytest.mark.parametrize(
    "fila_campo,esperado",
    [("cargoarea", "C3Z"), ("rama", "L")],
)
def test_identificadores_de_fila(fila_campo: str, esperado: str):
    filas = parsear_oblea(FIXTURE_HTML)
    assert getattr(filas[0], fila_campo) == esperado
