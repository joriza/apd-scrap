"""Etapa 4 Fase 2: embudo v2 (specs S10-S11 del ODD).

- Pipeline ordenado: materias -> 12 hs -> horarios -> gap 30 min; una
  causa por oferta (la primera que aplica).
- Oferta sin horario corregible -> ELEGIBLE con marca (el informe mostrará
  la descripción; no compite en solapes).
- materias_efectivas: filtro del docente pre-combinación sobre el piso
  global.
"""

from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS
from apd_scrap.embudo import evaluar, materias_efectivas, motivo_de


def _oferta(ige, inc="APE", escuela="0136DM0453", dia="lunes", horario="08:00-12:00", **extra):
    row = {
        "ige": ige,
        "areaincumbencia": inc,
        "escuela": escuela,
        "lunes": horario if dia == "lunes" else "",
        "martes": horario if dia == "martes" else "",
        "miercoles": horario if dia == "miercoles" else "",
        "jueves": horario if dia == "jueves" else "",
        "viernes": horario if dia == "viernes" else "",
        "sabado": horario if dia == "sabado" else "",
    }
    row.update(extra)
    return row


# ---------------------------------------------------------------- materias_efectivas


def test_materias_efectivas_incluir_sobre_piso():
    ef = materias_efectivas(["APE", "ZZZ-NO-EXISTE"], "incluir")
    assert "APE" in ef
    assert "ZZZ-NO-EXISTE" not in ef  # el piso global recorta


def test_materias_efectivas_excluir():
    ef = materias_efectivas(["APE"], "excluir")
    assert "APE" not in ef
    assert "PRM" in ef  # el resto del piso queda


def test_materias_efectivas_excluir_vacio_todas():
    ef = materias_efectivas([], "excluir")
    assert set(ef) == set(ASIGNATURAS_AUTORIZADAS)


# ---------------------------------------------------------------- regla 12 hs


def test_oferta_publicada_menos_de_12hs_cae():
    docs = [
        _oferta(
            1,
            iniciooferta="2026-12-24 07:00:00.0",
            finoferta="2026-12-24 10:00:00.0",
        )
    ]
    cand, elegidos, causas = evaluar(docs)
    assert elegidos == []
    assert causas[1] == {"CAUSA_PUBLICACION_12HS"}


def test_oferta_publicada_12hs_o_mas_pasa():
    docs = [
        _oferta(
            1,
            iniciooferta="2026-12-23 19:00:00.0",
            finoferta="2026-12-24 10:00:00.0",  # 15 hs
        )
    ]
    cand, elegidos, causas = evaluar(docs)
    assert [e[0] for e in elegidos] == [1]
    assert causas == {}


def test_sin_fechas_verificables_no_cae(fail_open=True):
    docs = [_oferta(1)]  # sin iniciooferta/finoferta
    cand, elegidos, causas = evaluar(docs)
    assert [e[0] for e in elegidos] == [1]
    assert causas == {}


def test_formato_real_api_iso_z():
    # formato real de la API: ISO con milisegundos y Z (verificado 2026-12-24)
    docs = [
        _oferta(
            1,
            iniciooferta="2026-12-22T13:39:05.157Z",
            finoferta="2026-12-29T07:30:00Z",
        )
    ]
    cand, elegidos, causas = evaluar(docs)
    assert [e[0] for e in elegidos] == [1]
    assert causas == {}


# ---------------------------------------------------------------- sin horario


def test_oferta_sin_horario_es_elegible_con_marca():
    docs = [_oferta(1, horario="")]
    cand, elegidos, causas = evaluar(docs)
    assert [e[0] for e in elegidos] == [1]
    assert causas == {}
    assert dict(cand[0]).get("_horario_ilegible") is True


def test_oferta_horario_ilegible_es_elegible_con_marca():
    docs = [_oferta(1, horario="45:00 a 50:00")]  # inválido
    cand, elegidos, causas = evaluar(docs)
    assert [e[0] for e in elegidos] == [1]
    assert causas == {}
    assert dict(cand[0]).get("_horario_ilegible") is True


# ---------------------------------------------------------------- orden de causas


def test_orden_12hs_antes_que_solape():
    # falla 12 hs Y además solapa con la ocupación previa: una sola causa
    docs = [
        _oferta(
            1,
            escuela="0073MT0002",
            iniciooferta="2026-12-24 07:00:00.0",
            finoferta="2026-12-24 09:00:00.0",
        )
    ]
    ocupacion = [("0073MT0002", {"lunes": [(8 * 60, 12 * 60)]})]
    cand, elegidos, causas = evaluar(docs, ocupacion_previa=ocupacion)
    assert causas[1] == {"CAUSA_PUBLICACION_12HS"}


def test_materias_prefiltro_antes_que_12hs():
    # no autorizada: ni siquiera llega a 12 hs (prefiltro, sin causa)
    docs = [
        _oferta(
            1,
            inc="NO-EXISTE",
            iniciooferta="2026-12-24 07:00:00.0",
            finoferta="2026-12-24 10:00:00.0",
        )
    ]
    cand, elegidos, causas = evaluar(docs)
    assert cand == []
    assert causas == {}


# ---------------------------------------------------------------- motivo


def test_motivo_publicacion_12hs():
    assert motivo_de({"CAUSA_PUBLICACION_12HS"}) == "Publicada < 12 hs"


def test_motivo_orden_completo():
    # precedencia: 12hs > solape misma > solape distinta > traslado > ilegible
    assert (
        motivo_de({"CAUSA_PUBLICACION_12HS", "CAUSA_SOLAPE_MISMA_ESCUELA"}) == "Publicada < 12 hs"
    )


def test_reporte_muestra_descripcion_sin_horario():
    from apd_scrap.reporte import _fila_oferta

    row = _oferta(
        1,
        horario="",
        supl_revista="S",
        reemp_apeynom="",
        domiciliodesempeno="DOM",
    )
    cand, _, _ = evaluar([row])
    fila = _fila_oferta(cand[0])
    assert fila[5] == "SIN HORARIO (error de carga - recurrible)"


# --- escuelas excluidas (T2, S3-S5) ---


def test_escuela_excluida_cae_con_causa():
    """S3/S4: la oferta de una escuela excluida aparece en caídas."""
    ofertas = [_oferta(1, escuela="0071MS0002")]
    cand, elegidos, causas = evaluar(ofertas, escuelas_excluidas={"MS0002"})
    assert len(cand) == 1
    assert elegidos == []
    assert causas[1] == {"CAUSA_ESCUELA_EXCLUIDA"}


def test_escuela_excluida_normaliza_codigo_completo():
    """S4: la exclusión matchea por clave (últimas 6 letras)."""
    ofertas = [_oferta(1, escuela="0071MS0002")]
    cand, elegidos, causas = evaluar(ofertas, escuelas_excluidas={"0071MS0002"})
    assert elegidos == []
    assert causas[1] == {"CAUSA_ESCUELA_EXCLUIDA"}


def test_escuela_no_excluida_pasa_y_sin_lista_todo_igual():
    """S7: sin exclusión (o vacía) el comportamiento es idéntico."""
    ofertas = [
        _oferta(1, escuela="0071MS0002"),
        _oferta(2, escuela="0136DM0453", horario="14:00-18:00"),
    ]
    c1, e1, x1 = evaluar(ofertas)
    c2, e2, x2 = evaluar(ofertas, escuelas_excluidas=set())
    assert (len(e1), len(x1)) == (len(e2), len(x2)) == (2, 0)
    assert {e[0] for e in e1} == {1, 2}


def test_escuela_excluida_no_compite_por_solape():
    """S5: la excluida sale antes del bloqueo; una oferta solapada con ella pasa."""
    excl = _oferta(1, escuela="0071MS0002", dia="lunes", horario="08:00-12:00")
    otra = _oferta(2, escuela="0136DM0453", dia="lunes", horario="09:00-11:00")
    _, elegidos, causas = evaluar([excl, otra], escuelas_excluidas={"MS0002"})
    # Solo la oferta NO excluida queda elegible: la excluida no compite
    # ni bloquea por solape, aunque sus franjas se pisen. La única causa
    # es la de la excluida (ninguna de solape para la otra).
    assert elegidos and elegidos[0][0] == 2
    assert causas == {1: {"CAUSA_ESCUELA_EXCLUIDA"}}
    # Y la excluida cae por exclusión, no por solape.
    _, _, causas2 = evaluar([excl], escuelas_excluidas={"MS0002"})
    assert causas2[1] == {"CAUSA_ESCUELA_EXCLUIDA"}


def test_motivo_escuela_excluida_tiene_precedencia():
    """S3: el motivo excluida gana aunque haya otras causas."""
    assert motivo_de({"CAUSA_ESCUELA_EXCLUIDA", "CAUSA_PUBLICACION_12HS"}) == "Escuela excluida"


# --- estado ternario por escuela (T7, S8) ---


def test_escuela_estado_excluida_es_como_si_no_existiera():
    """'excluida' sale del cand: ni elegible ni en caídas."""
    ofertas = [_oferta(1, escuela="0071MS0071")]
    cand, elegidos, causas = evaluar(
        ofertas, escuelas_excluidas=[{"codigo": "MS0071", "estado": "excluida"}]
    )
    assert cand == []
    assert elegidos == [] and causas == {}


def test_escuela_estado_caida_se_informa_siempre():
    """'caida' (default del string) fuerza la caída con causa."""
    ofertas = [_oferta(1, escuela="0071MS0002")]
    cand, elegidos, causas = evaluar(
        ofertas,
        escuelas_excluidas=[{"codigo": "MS0002", "estado": "caida", "motivo": "lejos"}],
    )
    assert len(cand) == 1
    assert elegidos == []
    assert causas[1] == {"CAUSA_ESCUELA_EXCLUIDA"}


def test_estados_escuelas_helper():
    from apd_scrap.embudo import estados_escuelas

    excl, caida, motivos = estados_escuelas(
        [
            "MS0002",
            {"codigo": "MS0071", "estado": "excluida"},
            {"codigo": "0073MT0005", "motivo": "malas referencias"},
        ]
    )
    assert excl == {"MS0071"}
    assert caida == {"MS0002", "MT0005"}
    assert motivos == {"MT0005": "malas referencias"}
