"""Etapa 4 item 11: rangos de fecha por docente (specs S1-S4).

S1 loader/validacion, S2 semantica de vigencia, S3 filtro en embudo/informe,
S4 visibilidad en el informe de configuracion.
"""

from __future__ import annotations

import textwrap
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest

from apd_scrap.docentes import Docente, cargar_docentes, vigente_en
from apd_scrap.embudo import evaluar


def _escribir(tmp_path, nombre, contenido):
    ruta = tmp_path / nombre
    ruta.write_text(textwrap.dedent(contenido), encoding="utf-8")
    return ruta


# ------------------------------------------------------------------ S1 loader


def test_loader_acepta_rangos_con_y_sin_anio(tmp_path):
    _escribir(
        tmp_path,
        "a.yaml",
        """
        nombre: "Docente A"
        distritos: ["MERLO"]
        rangos:
          - modo: incluir
            desde: "2027-02-10"
            hasta: "2027-12-15"
          - modo: excluir
            desde: "12-16"
            hasta: "02-09"
        """,
    )
    [docente] = cargar_docentes(tmp_path)
    assert docente.rangos == [
        {"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"},
        {"modo": "excluir", "desde": "12-16", "hasta": "02-09"},
    ]


def test_loader_sin_rangos_default_vacio(tmp_path):
    _escribir(tmp_path, "a.yaml", "nombre: A\ndistritos: [MERLO]\n")
    [docente] = cargar_docentes(tmp_path)
    assert docente.rangos == []


@pytest.mark.parametrize(
    "rangos_yaml, match",
    [
        ("rangos: no-es-lista\n", "rangos"),
        ("rangos: {modo: incluir, desde: '01-01', hasta: '02-02'}\n", "rangos"),
        ("rangos:\n  - modo: permitir\n    desde: '01-01'\n    hasta: '02-02'\n", "modo"),
        ("rangos:\n  - modo: incluir\n    desde: '01-01'\n", "hasta"),
        ("rangos:\n  - modo: incluir\n    desde: '2027/02/10'\n    hasta: '2027-12-15'\n", "fecha"),
        ("rangos:\n  - modo: incluir\n    desde: '2027-02-30'\n    hasta: '2027-12-15'\n", "fecha"),
        ("rangos:\n  - modo: incluir\n    desde: '13-01'\n    hasta: '02-09'\n", "fecha"),
        ("rangos:\n  - modo: incluir\n    desde: '2027-02-10'\n    hasta: '02-09'\n", "formato"),
        ("rangos:\n  - modo: incluir\n    desde: 20270210\n    hasta: '2027-12-15'\n", "fecha"),
    ],
)
def test_loader_rechaza_rangos_invalidos(tmp_path, rangos_yaml, match):
    _escribir(
        tmp_path,
        "a.yaml",
        "nombre: A\ndistritos: [MERLO]\n" + rangos_yaml,
    )
    with pytest.raises(ValueError, match=match):
        cargar_docentes(tmp_path)


# ------------------------------------------------------------------ S2 vigencia


def test_sin_rangos_o_vacio_siempre_vigente():
    fecha = date(2027, 6, 15)
    assert vigente_en([], fecha) is True
    assert vigente_en(None, fecha) is True


def test_rango_sin_anio_recurrente_y_limites_inclusive():
    rangos = [{"modo": "incluir", "desde": "02-10", "hasta": "12-15"}]
    assert vigente_en(rangos, date(2027, 2, 10)) is True
    assert vigente_en(rangos, date(2030, 2, 10)) is True
    assert vigente_en(rangos, date(2027, 12, 15)) is True
    assert vigente_en(rangos, date(2027, 2, 9)) is False
    assert vigente_en(rangos, date(2027, 12, 16)) is False


def test_rango_envolvente_fin_de_anio():
    rangos = [{"modo": "excluir", "desde": "12-16", "hasta": "02-09"}]
    # base todo el anio menos la ventana envolvente
    assert vigente_en(rangos, date(2027, 12, 15)) is True
    assert vigente_en(rangos, date(2027, 12, 16)) is False
    assert vigente_en(rangos, date(2028, 1, 1)) is False
    assert vigente_en(rangos, date(2028, 2, 9)) is False
    assert vigente_en(rangos, date(2028, 2, 10)) is True


def test_rango_con_anio_aplica_solo_ese_ciclo():
    rangos = [{"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"}]
    assert vigente_en(rangos, date(2027, 2, 10)) is True
    assert vigente_en(rangos, date(2027, 12, 15)) is True
    assert vigente_en(rangos, date(2027, 12, 16)) is False
    assert vigente_en(rangos, date(2028, 6, 1)) is False


def test_union_de_incluir_y_precedencia_excluir():
    rangos = [
        {"modo": "incluir", "desde": "02-10", "hasta": "06-30"},
        {"modo": "incluir", "desde": "08-01", "hasta": "12-15"},
        {"modo": "excluir", "desde": "03-01", "hasta": "03-15"},
    ]
    assert vigente_en(rangos, date(2027, 2, 10)) is True
    assert vigente_en(rangos, date(2027, 3, 1)) is False
    assert vigente_en(rangos, date(2027, 3, 15)) is False
    assert vigente_en(rangos, date(2027, 3, 16)) is True
    assert vigente_en(rangos, date(2027, 7, 15)) is False
    assert vigente_en(rangos, date(2027, 8, 1)) is True


def test_union_vacia_queda_fuera_de_vigencia():
    rangos = [{"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"}]
    assert vigente_en(rangos, date(2028, 6, 1)) is False


def test_docente_vigente_en_usa_sus_rangos():
    docente = Docente(
        nombre="A",
        distritos=["MERLO"],
        rangos=[{"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"}],
    )
    assert docente.vigente_en(date(2027, 6, 1)) is True
    assert docente.vigente_en(date(2028, 6, 1)) is False


# ------------------------------------------------------------------ S3 filtro


def _oferta(ige, iniciooferta=None, **extra):
    row = {
        "ige": ige,
        "areaincumbencia": "APE",
        "escuela": "0136DM0453",
        "lunes": "08:00-12:00",
        "martes": "",
        "miercoles": "",
        "jueves": "",
        "viernes": "",
        "sabado": "",
        "supl_revista": "S",
        "domiciliodesempeno": "DOM",
        "reemp_apeynom": "",
    }
    if iniciooferta is not None:
        row["iniciooferta"] = iniciooferta
    row.update(extra)
    return row


def test_embudo_excluye_ofertas_fuera_de_vigencia():
    docs = [
        _oferta(1, iniciooferta="2027-02-10T08:00:00Z", lunes="08:00-12:00"),  # incl.
        _oferta(2, iniciooferta="2027-06-01T08:00:00Z", lunes="", martes="08:00-12:00"),
        _oferta(3, iniciooferta="2027-12-16T08:00:00Z"),  # fuera
        _oferta(4, iniciooferta="2028-06-01T08:00:00Z"),  # fuera de ciclo
    ]
    rangos = [{"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"}]
    cand, elegidos, causas = evaluar(docs, rangos=rangos)
    assert [r["ige"] for r in cand] == [1, 2]
    assert sorted(e[0] for e in elegidos) == [1, 2]
    assert causas == {}  # las fuera de vigencia no son caida normal


def test_embudo_sin_rangos_no_filtra_por_fecha():
    docs = [_oferta(1, iniciooferta="2028-06-01T08:00:00Z")]
    cand, elegidos, _ = evaluar(docs)
    assert [r["ige"] for r in cand] == [1]
    assert [e[0] for e in elegidos] == [1]


def test_embudo_oferta_sin_fecha_inicio_fail_open():
    docs = [_oferta(1), _oferta(2, iniciooferta="no-es-fecha")]
    rangos = [{"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"}]
    cand, _, _ = evaluar(docs, rangos=rangos)
    assert [r["ige"] for r in cand] == [1, 2]


def test_pipeline_docentes_aplica_rangos_en_informe(notificador_fake):
    from apd_scrap.pipeline import ScrapingPipeline

    docs = [
        _oferta(1, iniciooferta="2027-02-10T08:00:00Z"),
        _oferta(2, iniciooferta="2027-12-16T08:00:00Z"),
    ]
    scraper = MagicMock()
    scraper.__enter__.return_value = scraper
    scraper.__exit__.return_value = None
    scraper.fetch_all_records.return_value = {"response": {"docs": docs}}
    capturado = {}

    def _pdf(fecha, distrito, cand, elegidos, causas, ruta, **kwargs):
        capturado["cand"] = [r["ige"] for r in cand]
        capturado["elegidos"] = [e[0] for e in elegidos]
        capturado["causas"] = causas

    docente = Docente(
        nombre="A",
        chat_id=1,
        distritos=["MERLO"],
        rangos=[{"modo": "incluir", "desde": "2027-02-10", "hasta": "2027-12-15"}],
    )
    with patch("apd_scrap.reporte.generar_pdf", _pdf):
        p = ScrapingPipeline(scraper=scraper, notificador_factory=notificador_fake)
        rc = p.run_lectura_docentes([docente], enviar=True)
    assert rc == 0
    assert capturado == {"cand": [1], "elegidos": [1], "causas": {}}


# ------------------------------------------------------------------ S4 config


def test_informe_config_muestra_vigencia_y_fuera_de_ventana():
    from apd_scrap.config_informe import mensaje_configuracion

    docente = Docente(
        nombre="A",
        distritos=["MERLO"],
        rangos=[{"modo": "incluir", "desde": "02-10", "hasta": "12-15"}],
    )
    dentro = mensaje_configuracion(docente, ahora=datetime(2027, 6, 1, 10, 0))
    assert "Vigencia" in dentro
    assert "02-10" in dentro and "12-15" in dentro
    assert "vigente" in dentro.lower()
    assert "fuera de ventana" not in dentro.lower()

    fuera = mensaje_configuracion(docente, ahora=datetime(2027, 12, 20, 10, 0))
    assert "fuera de ventana" in fuera.lower()


def test_informe_config_sin_rangos_todo_el_anio():
    from apd_scrap.config_informe import mensaje_configuracion

    msg = mensaje_configuracion(Docente(nombre="A", distritos=["MERLO"]))
    assert "Vigencia" in msg
    assert "todo el año" in msg.lower()
