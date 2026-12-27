"""Tests de ocupación previa del docente en el embudo (S5 port-traslados)."""

from apd_scrap.docentes import Docente, cargar_docentes
from apd_scrap.embudo import evaluar
from apd_scrap.pipeline import ScrapingPipeline


def _oferta(ige, escuela, dia="lunes", horario="08:00 a 12:00"):
    row = {
        "ige": ige,
        "estado": "Publicada",
        "areaincumbencia": "*RA",
        "escuela": escuela,
        "domiciliodesempeno": "DOM",
        "supl_revista": "S",
        "reemp_apeynom": "",
    }
    for d in ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado"):
        row[d] = horario if d == dia else ""
    return row


OCUPACION = [("0136DM0001", {"lunes": [(480, 720)]})]  # 08:00-12:00 en DM0001


class TestOcupacionPreviaEmbudo:
    def test_solape_con_ocupacion_misma_escuela_cae(self):
        cand, eleg, causas = evaluar(
            [_oferta(5, "0999DM0001", horario="09:00 a 13:00")],
            ocupacion_previa=OCUPACION,
        )
        assert causas[5] == {"CAUSA_SOLAPE_MISMA_ESCUELA"}
        assert eleg == []  # la ocupación NO aparece como elegida del informe

    def test_escuela_distinta_con_hueco_corto_cae_por_traslado(self):
        cand, eleg, causas = evaluar(
            [_oferta(6, "0999DM9999", horario="12:10 a 17:00")],
            ocupacion_previa=OCUPACION,
        )
        assert causas[6] == {"CAUSA_TRASLADO_MENOR_30"}  # hueco 10 min, proxy

    def test_escuela_distinta_con_hueco_amplio_viable(self):
        cand, eleg, causas = evaluar(
            [_oferta(7, "0999DM9999", horario="14:00 a 18:00")],
            ocupacion_previa=OCUPACION,
        )
        assert [e[0] for e in eleg] == [7]
        assert causas == {}

    def test_dia_distinto_nunca_conflicta(self):
        cand, eleg, causas = evaluar(
            [_oferta(8, "0999DM0001", dia="martes", horario="08:00 a 12:00")],
            ocupacion_previa=OCUPACION,
        )
        assert [e[0] for e in eleg] == [8]

    def test_sin_ocupacion_previa_mismo_comportamiento(self):
        cand, eleg, causas = evaluar([_oferta(9, "0999DM9999")])
        assert [e[0] for e in eleg] == [9]

    def test_ocupacion_con_traslados_estimado(self):
        # escuela ocupada DM0001, oferta cerca DM0002 con hueco de 10 min:
        # traslado ~7 min < 10: viable (con proxy serían 10 < 30: caería)
        km = 0.25
        from apd_scrap.traslados import traslado_min

        assert traslado_min(km) <= 10
        oc = [("0136DM0001", {"lunes": [(480, 720)]})]
        cand, eleg, causas = evaluar(
            [_oferta(10, "0999DM0002", horario="12:10 a 17:00")],
            ocupacion_previa=oc,
            traslados=lambda a, b: traslado_min(km),
        )
        assert [e[0] for e in eleg] == [10]
        assert causas == {}


class TestLoaderEscuelaActual:
    def test_escuela_actual_opcional(self, tmp_path):
        (tmp_path / "a.yaml").write_text(
            'nombre: A\nchat_id: 1\ndistritos: [MERLO]\nescuela_actual: "0136DM0001"\n',
            encoding="utf-8",
        )
        d = cargar_docentes(str(tmp_path))[0]
        assert d.escuela_actual == "0136DM0001"

    def test_escuela_actual_default_none(self, tmp_path):
        (tmp_path / "a.yaml").write_text(
            "nombre: A\nchat_id: 1\ndistritos: [MERLO]\n", encoding="utf-8"
        )
        assert cargar_docentes(str(tmp_path))[0].escuela_actual is None

    def test_docente_dataclass_acepta_escuela_actual(self):
        d = Docente(nombre="A", chat_id=1, distritos=["MERLO"], escuela_actual="0136DM0001")
        assert d.escuela_actual == "0136DM0001"


def _docs_una():
    return {
        "ige": 99,
        "estado": "Publicada",
        "areaincumbencia": "*RA",
        "escuela": "0136DM0002",
        "domiciliodesempeno": "DOM",
        "supl_revista": "S",
        "reemp_apeynom": "",
        "lunes": "14:00 a 18:00",
        "martes": "",
        "miercoles": "",
        "jueves": "",
        "viernes": "",
        "sabado": "",
    }


class TestPipelinePasaOcupacion:
    def test_correr_docentes_inyecta_ocupacion_del_docente(self, monkeypatch):
        """El pipeline arma la ocupación desde horarios_ocupados del YAML."""
        from unittest.mock import MagicMock, patch

        import apd_scrap.pipeline as pl

        captura = {}

        def fake_evaluar(
            ofertas, autorizadas=None, traslados=None, ocupacion_previa=None, **kwargs
        ):
            captura["ocupacion"] = ocupacion_previa
            captura["traslados"] = traslados
            captura["escuelas_excluidas"] = kwargs.get("escuelas_excluidas")
            return [], [], {}

        docente = Docente(
            nombre="A",
            chat_id=1,
            distritos=["MERLO"],
            escuela_actual="0136DM0001",
            horarios_ocupados={"lunes": "08:00-12:00"},
        )
        scraper = MagicMock()
        scraper.__enter__.return_value = scraper
        scraper.__exit__.return_value = None
        scraper.fetch_all_records.return_value = {"response": {"docs": [_docs_una()]}}

        with (
            patch("apd_scrap.embudo.evaluar", fake_evaluar),
            patch("apd_scrap.notificador.Notificador", MagicMock()),
        ):
            p = pl.ScrapingPipeline(scraper=scraper)
            p.run_lectura_docentes([docente], enviar=False)
        # franja parseada del YAML + escuela actual del docente
        assert captura["ocupacion"] == [("0136DM0001", {"lunes": [(480, 720)]})]
        # traslados OFF por config (6a ronda): None
        assert captura["traslados"] is None


class TestOcupacionBloques:
    def test_bloques_por_escuela_agrupados(self):
        """Formato real de ActosPublicos: bloques con escuela por franja."""
        docente = Docente(
            nombre="A",
            chat_id=1,
            distritos=["MERLO"],
            horarios_ocupados=[
                {"dia": "LUN", "horario": "08:30-12:30", "escuela": "MS0005"},
                {"dia": "MAR", "horario": "09:30-12:30", "escuela": "MS0005"},
                {"dia": "VIE", "horario": "16:00-18:00", "escuela": "MS0004"},
                {"dia": "VIE", "horario": "18:30-19:05", "escuela": "DM0461"},
            ],
        )
        oc = ScrapingPipeline._ocupacion_docente(docente)
        por_escuela = dict(oc)
        # dos entradas de bloqueo: MS0005 (LUN+MAR) y MS0004/DM0461 (VIE)
        assert set(por_escuela) == {"MS0005", "MS0004", "DM0461"}
        assert por_escuela["MS0005"]["lunes"] == [(510, 750)]
        assert por_escuela["MS0005"]["martes"] == [(570, 750)]
        assert por_escuela["MS0004"]["viernes"] == [(960, 1080)]
        assert por_escuela["DM0461"]["viernes"] == [(1110, 1145)]

    def test_solape_oferta_contra_escuela_ocupada_del_bloque(self):
        docente = Docente(
            nombre="A",
            chat_id=1,
            distritos=["MERLO"],
            horarios_ocupados=[{"dia": "LUN", "horario": "08:30-12:30", "escuela": "MS0005"}],
        )
        oferta = _oferta(20, "0999MS0005", horario="10:00 a 14:00")
        cand, eleg, causas = evaluar(
            [oferta], ocupacion_previa=ScrapingPipeline._ocupacion_docente(docente)
        )
        assert causas[20] == {"CAUSA_SOLAPE_MISMA_ESCUELA"}


class TestOcupacionLegacyListaRangos:
    def test_dict_legacy_lista_de_rangos_no_se_pierde(self):
        docente = Docente(
            nombre="A",
            chat_id=1,
            distritos=["MERLO"],
            escuela_actual="0136DM0001",
            horarios_ocupados={"lunes": ["08:00-12:00", "13:00-15:30"]},
        )
        assert ScrapingPipeline._ocupacion_docente(docente) == [
            ("0136DM0001", {"lunes": [(480, 720), (780, 930)]})
        ]

    def test_dict_legacy_lista_de_rangos_bloquea_solape_en_embudo(self):
        docente = Docente(
            nombre="A",
            chat_id=1,
            distritos=["MERLO"],
            escuela_actual="0136DM0001",
            horarios_ocupados={"lunes": ["08:00-12:00", "13:00-15:30"]},
        )
        oferta = _oferta(21, "0999DM0001", horario="13:30 a 16:00")
        cand, eleg, causas = evaluar(
            [oferta], ocupacion_previa=ScrapingPipeline._ocupacion_docente(docente)
        )
        assert causas[21] == {"CAUSA_SOLAPE_MISMA_ESCUELA"}
        assert eleg == []


class TestOcupacionFormatoV2:
    def test_dict_extendido_v2_agrupa_por_escuela(self):
        docente = Docente(
            nombre="2",
            chat_id=0,
            distritos=["MERLO"],
            horarios_ocupados={
                "lunes": [
                    {"desde": "13:00", "hasta": "17:10", "escuela": "0073MT0002", "materia": "IAE"},
                ],
                "martes": [
                    {"desde": "12:50", "hasta": "17:10", "escuela": "0136MT0002", "materia": "PRM"},
                ],
                "jueves": [
                    {"desde": "20:10", "hasta": "22:20", "escuela": "0073MT0002", "materia": "SHN"},
                ],
                "viernes": [
                    {"desde": "15:10", "hasta": "17:20", "escuela": "0073MT0002", "materia": "CME"},
                ],
            },
        )
        resultado = ScrapingPipeline._ocupacion_docente(docente)
        escuelas = dict(resultado)
        assert set(escuelas) == {"0073MT0002", "0136MT0002"}
        assert escuelas["0073MT0002"]["lunes"] == [(13 * 60, 17 * 60 + 10)]
        assert escuelas["0136MT0002"]["martes"] == [(12 * 60 + 50, 17 * 60 + 10)]
        assert escuelas["0073MT0002"]["jueves"] == [(20 * 60 + 10, 22 * 60 + 20)]
        assert escuelas["0073MT0002"]["viernes"] == [(15 * 60 + 10, 17 * 60 + 20)]
