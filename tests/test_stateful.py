"""Etapa 2 Fase 2: persistencia stateful y frescura con check/offer.

Specs S7-S9 de odd/tasks/multi-docente-fase2.md y Etapa 2 de
docs/PLAN_FASE2_ETAPAS.md.
"""

from __future__ import annotations

from apd_scrap.stateful import (
    CHECK_OFFER_LOTE,
    completar_desde_bd,
    distritos_persistibles,
    iges_con_cambio_estado,
    volcar_a_tabla,
)


def _docs(ige, estado="Publicada", detalle=None):
    d = {
        "ige": ige,
        "estado": estado,
        "cargo": "PROFESOR",
        "escuela": "0136DM0453",
        "descdistrito": "MERLO",
        "detalle": detalle or f"oferta-{ige}",
    }
    return d


# ---------------------------------------------------------------- config


def test_distritos_persistibles_default_y_config():
    assert distritos_persistibles(None) == ["MERLO"]
    assert distritos_persistibles({"persistencia_distritos": ["MERLO", "MORENO"]}) == [
        "MERLO",
        "MORENO",
    ]
    assert distritos_persistibles({"persistencia_distritos": []}) == []


# ---------------------------------------------------------------- cambios de estado


def test_iges_con_cambio_estado_solo_existentes():
    previos = {1: "Publicada", 2: "Publicada"}
    docs = [
        _docs(1, "Anulada"),      # cambio
        _docs(2, "Publicada"),    # igual
        _docs(3, "Publicada"),    # nuevo: no es cambio
    ]
    assert iges_con_cambio_estado(previos, docs) == [1]


# ---------------------------------------------------------------- volcado a tabla


def _db_factory(tmp_path):
    from apd_scrap.database.connection import DatabaseConnection

    ruta = str(tmp_path / "test.db")
    return lambda: DatabaseConnection(ruta)


def test_volcar_guarda_y_detecta_cambios(tmp_path):
    fabrica = _db_factory(tmp_path)
    # primera corrida: guarda 2 ofertas
    r1 = volcar_a_tabla(fabrica, {"MERLO": [_docs(1), _docs(2)]}, ["MERLO"])
    assert r1["guardados"]["MERLO"] == 2
    assert r1["cambiados"]["MERLO"] == []
    # segunda corrida: la ige 1 pasa a Anulada
    r2 = volcar_a_tabla(fabrica, {"MERLO": [_docs(1, "Anulada"), _docs(2)]}, ["MERLO"])
    assert r2["cambiados"]["MERLO"] == [1]


def test_volcar_solo_distritos_persistibles(tmp_path):
    fabrica = _db_factory(tmp_path)
    volcar_a_tabla(
        fabrica,
        {"MERLO": [_docs(1)], "ITUZAINGO": [_docs(9)]},
        ["MERLO"],  # ituzaingo: efimero
    )
    from apd_scrap.database.connection import DatabaseConnection

    with DatabaseConnection(str(tmp_path / "test.db")) as db:
        n_merlo = db.get_distrito_count("MERLO")
        n_itu = db.get_distrito_count("ITUZAINGO")
    assert n_merlo == 1
    assert n_itu == 0


def test_volcar_fallo_de_un_distrito_no_degrada_los_demas(tmp_path):
    from apd_scrap.database.connection import DatabaseConnection

    ruta = str(tmp_path / "test.db")
    usos = {"n": 0}

    def fabrica_con_fallo():
        usos["n"] += 1
        if usos["n"] >= 2:  # falla el segundo distrito (MORENO)
            raise RuntimeError("boom en conexion")
        return DatabaseConnection(ruta)

    r = volcar_a_tabla(
        fabrica_con_fallo,
        {"MERLO": [_docs(1)], "MORENO": [_docs(9)]},
        ["MERLO", "MORENO"],
    )
    assert r["guardados"]["MERLO"] == 1
    assert "MORENO" in r["fallos"]
    with DatabaseConnection(ruta) as db:
        assert db.get_distrito_count("MERLO") == 1  # intacto


def test_volcar_sin_distritos_persistibles_no_toca_bd(tmp_path):
    fabrica = _db_factory(tmp_path)
    r = volcar_a_tabla(fabrica, {"MERLO": [_docs(1)]}, [])
    assert r["guardados"] == {}


# ---------------------------------------------------------------- tabla ∪ recipiente


def test_completar_desde_bd_llena_distrito_faltante(tmp_path):
    fabrica = _db_factory(tmp_path)
    volcar_a_tabla(fabrica, {"MERLO": [_docs(1)]}, ["MERLO"])
    # la corrida no trajo MERLO (fallo): se completa desde la BD
    merged = completar_desde_bd({"ITUZAINGO": [_docs(9)]}, ["MERLO"], fabrica)
    assert [d["ige"] for d in merged["MERLO"]] == [1]
    assert [d["ige"] for d in merged["ITUZAINGO"]] == [9]


def test_completar_desde_bd_no_pisa_lo_ingestado(tmp_path):
    fabrica = _db_factory(tmp_path)
    volcar_a_tabla(fabrica, {"MERLO": [_docs(1)]}, ["MERLO"])
    ingestado = {"MERLO": [_docs(1, detalle="fresco")]}
    merged = completar_desde_bd(ingestado, ["MERLO"], fabrica)
    assert merged["MERLO"][0]["detalle"] == "fresco"


# ---------------------------------------------------------------- check/offer


def _enc_esperado(ids):
    import base64

    raw = "|".join(str(int(i)) for i in ids)
    return (
        base64.b64encode(raw.encode()).decode().replace("=", "-")
        .replace("/", "_")
        .replace("+", ".")
    )


def test_scraper_enc_idop_formato_observado():
    from apd_scrap.scrapers.apd_scraper import APDScraper

    ids = [3818677, 3831320, 3999587, 3899543, 3995776, 4041389]
    assert APDScraper._enc_idop(ids) == _enc_esperado(ids)
    assert "=" not in APDScraper._enc_idop(ids)
    assert "/" not in APDScraper._enc_idop(ids)
    assert "+" not in APDScraper._enc_idop(ids)


def test_scraper_check_offer_lote_y_url(monkeypatch):
    from apd_scrap.scrapers.apd_scraper import APDScraper

    s = APDScraper.__new__(APDScraper)  # sin __init__ (tests)
    import types

    monkeypatch.setattr(
        s,
        "config",
        types.SimpleNamespace(
            API_BASE_URL=(
                "https://servicios3.abc.gob.ar/valoracion.docente/api/"
                "apd.oferta.encabezado/select"
            )
        ),
        raising=False,
    )

    llamadas = []

    def _fake_lote(url, params):
        llamadas.append((params["idop"], url))
        return [{"estado": "Anulada", "iddetalle": 3818677}]

    monkeypatch.setattr(s, "_fetch_check_offer_lote", _fake_lote)
    ids = list(range(250))
    resultado = s.fetch_check_offer(ids)
    assert len(resultado) == 3  # 250 / 100 -> 3 lotes
    assert len(llamadas) == 3
    assert llamadas[0][1].endswith("/apd.oferta.encabezado/check/offer/")
    # cada lote respeta el tamano maximo
    import base64

    for idop, _ in llamadas:
        crudo = base64.b64decode(idop.replace("-", "=").replace("_", "/").replace(".", "+"))
        assert len(crudo.decode().split("|")) <= CHECK_OFFER_LOTE


def test_check_offer_constante_lote():
    assert CHECK_OFFER_LOTE >= 1
