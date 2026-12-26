"""Tests para el embudo de elegibilidad en producción (apd_scrap.embudo).

Casos tomados del corpus validado (docs/RELACION_ACTOSPUBLICOS.md L8-L12):
reglas v2 del embudo + parser de horarios v3.
"""

from apd_scrap.embudo import evaluar, parse_rango


def oferta(ige, escuela, supl="P", **dias):
    base = dict.fromkeys(["lunes", "martes", "miercoles", "jueves", "viernes", "sabado"], "")
    base.update({"ige": ige, "escuela": escuela, "supl_revista": supl, "areaincumbencia": "MTM"})
    base.update(dias)
    return base


class TestParseRangoV3:
    def test_minutos_opcionales_izquierda(self):
        assert parse_rango("20 A 20:50") == [(1200, 1250)]

    def test_minutos_opcionales_derecha(self):
        assert parse_rango("18  A 21.30 HS") == [(1080, 1290)]

    def test_ambos_completos(self):
        assert parse_rango("14:50 A 16:50") == [(890, 1010)]

    def test_hora_compacta_4_digitos(self):
        assert parse_rango("MA 07:30 HS A 0940 HS") == [(450, 580)]

    def test_invertido_es_ilegible(self):
        assert parse_rango("17:10 a 16:10") is None

    def test_hora_invalida_es_ilegible(self):
        assert parse_rango("45:00 a 50:00") is None

    def test_sin_conector_es_ilegible(self):
        assert parse_rango("11:40  12:40") is None

    def test_vacio_es_vacio(self):
        assert parse_rango("") == []
        assert parse_rango("   ") == []


class TestEmbudo:
    def test_oferta_no_autorizada_no_compite(self):
        o = oferta(1, "0071MS0001")
        o["areaincumbencia"] = "XYZ"  # no está en autorizadas
        autorizadas, elegidos, causas = evaluar([o], autorizadas={"MTM"})
        assert autorizadas == []
        assert elegidos == []
        assert causas == {}

    def test_primera_oferta_es_elegible(self):
        o = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        autorizadas, elegidos, causas = evaluar([o], autorizadas={"MTM"})
        assert len(elegidos) == 1
        assert causas == {}

    def test_solape_misma_escuela_excluye_siempre(self):
        a = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        b = oferta(2, "0071MS0001", lunes="10:00 A 12:00")
        _, elegidos, causas = evaluar([a, b], autorizadas={"MTM"})
        assert len(elegidos) == 1
        assert causas[2] == {"CAUSA_SOLAPE_MISMA_ESCUELA"}

    def test_solape_escuela_distinta(self):
        a = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        b = oferta(2, "0071MS0002", lunes="10:00 A 12:00")
        _, elegidos, causas = evaluar([a, b], autorizadas={"MTM"})
        assert len(elegidos) == 1
        assert causas[2] == {"CAUSA_SOLAPE_DISTINTA"}

    def test_traslado_menor_30_entre_escuelas_distintas(self):
        a = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        b = oferta(2, "0071MS0002", lunes="11:10 A 13:00")
        _, elegidos, causas = evaluar([a, b], autorizadas={"MTM"})
        assert len(elegidos) == 1
        assert causas[2] == {"CAUSA_TRASLADO_MENOR_30"}

    def test_traslado_viable_gap_30_o_mas(self):
        a = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        b = oferta(2, "0071MS0002", lunes="11:30 A 13:00")
        _, elegidos, causas = evaluar([a, b], autorizadas={"MTM"})
        assert len(elegidos) == 2
        assert causas == {}

    def test_misma_escuela_empalme_viable(self):
        a = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        b = oferta(2, "0071MS0001", lunes="11:10 A 13:00")
        _, elegidos, causas = evaluar([a, b], autorizadas={"MTM"})
        assert len(elegidos) == 2
        assert causas == {}

    def test_dias_distintos_nunca_conflictan(self):
        a = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        b = oferta(2, "0071MS0002", martes="10:00 A 12:00")
        _, elegidos, causas = evaluar([a, b], autorizadas={"MTM"})
        assert len(elegidos) == 2
        assert causas == {}

    def test_horario_ilegible_es_elegible_con_marca(self):
        # S10 (7a ronda): sin horario corregible -> ELEGIBLE con marca, no
        # compite en solapes; el informe evidenciara el error de carga.
        a = oferta(1, "0071MS0001", lunes="17:10 a 16:10")
        cand, elegidos, causas = evaluar([a], autorizadas={"MTM"})
        assert [e[0] for e in elegidos] == [1]
        assert causas == {}
        assert dict(cand[0]).get("_horario_ilegible") is True
        assert "_horario_ilegible" not in a

    def test_greedy_por_orden_de_entrada(self):
        # el orden de la lista determina el greedy: la primera gana la celda
        primero = oferta(1, "0071MS0001", lunes="9:00 A 11:00")
        segundo = oferta(2, "0071MS0002", lunes="9:00 A 11:00")
        _, elegidos, _ = evaluar([primero, segundo], autorizadas={"MTM"})
        assert elegidos[0][0] == 1

    def test_motivos_precedencia_solape_sobre_traslado(self):
        from apd_scrap.embudo import motivo_de

        assert (
            motivo_de({"CAUSA_SOLAPE_DISTINTA", "CAUSA_TRASLADO_MENOR_30"})
            == "Incompatibilidad Horaria"
        )
        assert motivo_de({"CAUSA_TRASLADO_MENOR_30"}) == "Traslado < 30 min"
        assert motivo_de({"CAUSA_ILEGIBLE"}) == "Horario ilegible"
