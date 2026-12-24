"""Etapa 1 Fase 2: ingesta robusta (facetas, techo, dedup, timeout).

Specs S4-S6 de odd/tasks/multi-docente-fase2.md y Etapa 1 de
docs/PLAN_FASE2_ETAPAS.md.
"""

import logging

import pytest

from apd_scrap.exceptions import APDScrapError
from apd_scrap.ingesta import (
    deduplicar_por_ige,
    detectar_techo,
    obtener_distrito_en_bloques,
    plan_bloques,
)
from apd_scrap.utils.guardia_corrida import GuardiaCorrida

# ---------------------------------------------------------------- plan de bloques


def test_plan_bloques_cubre_el_total():
    plan = plan_bloques(10000, 5000)
    assert sum(plan) >= 10000
    assert all(4500 <= p <= 5500 for p in plan[:-1])  # +-10% en bloques completos


def test_plan_bloques_ultimo_bloque_recortado_al_restante():
    plan = plan_bloques(7000, 5000)
    assert sum(plan) >= 7000  # los bloques cubren el total
    # el último bloque nunca pide más de lo que falta
    restante = 7000
    for p in plan:
        assert p <= restante
        restante -= p


def test_plan_bloques_total_cero():
    assert plan_bloques(0, 5000) == []


# ---------------------------------------------------------------- techo de paginación


def test_techo_detectado_por_truncamiento_con_numfound_mayor():
    # pidió 5000, recibió 2000, pero numFound 6000: el server corta en 2000
    assert detectar_techo(recibidos=2000, pedidos=5000, num_found=6000, start=0) == 2000


def test_sin_techo_cuando_num_found_agota():
    # recibió menos de lo pedido pero numFound alcanzado: fin de resultados
    assert detectar_techo(recibidos=2000, pedidos=5000, num_found=2000) is None
    # último bloque: los disponibles desde start se agotan -> sin techo
    assert (
        detectar_techo(recibidos=1000, pedidos=2000, num_found=3000, start=2000)
        is None
    )


def test_sin_techo_cuando_recibio_todo_lo_pedido():
    assert detectar_techo(recibidos=5000, pedidos=5000, num_found=6000) is None


# ---------------------------------------------------------------- dedup por ige


class _LogCaptor(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record):
        self.records.append(record)


def _docs(ige, dato):
    return [{"ige": ige, "dato": dato}]


def test_dedup_conserva_primera_lectura():
    docs = _docs("A", "v1") + _docs("B", "x") + _docs("A", "v2-distinto")
    logger = logging.getLogger("test.dedup")
    captor = _LogCaptor()
    logger.addHandler(captor)
    logger.setLevel(logging.WARNING)
    resultado = deduplicar_por_ige(docs, logger)
    assert len(resultado) == 2
    iges = [d["ige"] for d in resultado]
    assert iges == ["A", "B"]
    assert resultado[0]["dato"] == "v1"  # conserva la primera
    assert any(r.levelno >= logging.WARNING for r in captor.records)


def test_dedup_sin_duplicados_no_avisa():
    logger = logging.getLogger("test.dedup2")
    captor = _LogCaptor()
    logger.addHandler(captor)
    resultado = deduplicar_por_ige(_docs("A", "v1") + _docs("B", "x"), logger)
    assert len(resultado) == 2
    assert captor.records == []


# ---------------------------------------------------------------- guardia de corrida


def test_guardia_no_dispara_dentro_del_limite():
    g = GuardiaCorrida(max_min=5)
    g.verificar()  # no debe lanzar


def test_guardia_dispara_pasado_el_limite():
    g = GuardiaCorrida(max_min=0.0001)  # ~6 ms
    import time

    time.sleep(0.05)
    with pytest.raises(APDScrapError):
        g.verificar()


def test_guardia_sin_limite_no_dispara():
    g = GuardiaCorrida(max_min=0)  # 0 = sin límite
    g.verificar()


# ---------------------------------------------------------------- ingesta en bloques


class _FakeScraper:
    """Scraper falso: sirve bloques por start (docs[start:start+rows]).

    cap simula un techo real del server (recorta la respuesta al tope).
    """

    def __init__(self, paginas, cap=None):
        # paginas: {start: (numFound, docs_desde_start)}
        self.paginas = paginas
        self.cap = cap
        self.pedidos: list[tuple[int, int]] = []

    def fetch_bloque(self, distrito, start, rows, estado=None):
        self.pedidos.append((start, rows))
        nf, docs = self.paginas[start]
        out = docs[start : start + rows]
        if self.cap:
            out = out[: self.cap]
        return nf, out


def test_bloques_una_pasada_con_total_menor_que_pagina():
    docs = _docs("A", "1") + _docs("B", "2")
    fake = _FakeScraper({0: (2, docs)})
    resultado, info = obtener_distrito_en_bloques(fake, "MERLO", page_size=5000)
    assert [d["ige"] for d in resultado] == ["A", "B"]
    assert info["techo"] is None
    assert info["bloques"] == 1


def test_bloques_multiples_hasta_agotar_numfound():
    todos = _docs("A", "1") + _docs("B", "2") + _docs("C", "3")
    fake = _FakeScraper({0: (3, todos), 2: (3, todos)})
    resultado, info = obtener_distrito_en_bloques(
        fake, "MERLO", page_size=2, pagina_fija=True
    )
    assert [d["ige"] for d in resultado] == ["A", "B", "C"]
    assert info["techo"] is None
    assert info["bloques"] == 2


def test_techo_detectado_y_fallback_mas_chico():
    # el server corta toda respuesta en 2 registros (cap) y numFound 6:
    # primera página pide ~5, recibe 2 -> techo real 2. Los pedidos
    # posteriores usan el fallback (techo - 20%) y son < techo.
    todos = [{"ige": f"D{i}", "dato": "x"} for i in range(6)]
    fake = _FakeScraper(
        dict.fromkeys((0, 2, 3, 4, 5), (6, todos)), cap=2
    )
    resultado, info = obtener_distrito_en_bloques(fake, "MERLO", page_size=5)
    assert len(resultado) == 6
    assert info["techo"] == 2
    # todos los pedidos posteriores al techo son estrictamente menores que él
    posteriores = [rows for start, rows in fake.pedidos if start >= 2]
    assert posteriores and all(r < 2 for r in posteriores)


def test_bloques_aplica_guardia():
    docs = _docs("A", "1")
    fake = _FakeScraper({0: (1, docs)})
    guardia = GuardiaCorrida(max_min=5)
    resultado, _ = obtener_distrito_en_bloques(
        fake, "MERLO", page_size=5000, guardia=guardia
    )
    assert len(resultado) == 1


def test_guardia_corta_ingesta_larga():
    llamadas = {"n": 0}

    class _Largo:
        def fetch_bloque(self, distrito, start, rows, estado=None):
            llamadas["n"] += 1
            return 10**9, [{"ige": f"X{start}", "dato": "x"}]

    guardia = GuardiaCorrida(max_min=0.0001)
    import time

    time.sleep(0.05)
    with pytest.raises(APDScrapError):
        obtener_distrito_en_bloques(_Largo(), "MERLO", page_size=5000, guardia=guardia)
    assert llamadas["n"] <= 2  # corta en el primer o segundo bloque


# ---------------------------------------------------------------- faceta de conteo


def test_scraper_faceta_distritos_parsea_map(monkeypatch):
    from apd_scrap.scrapers.apd_scraper import APDScraper

    s = APDScraper.__new__(APDScraper)  # sin __init__ (tests); logger via mixin
    respuesta = {
        "facet_counts": {
            "facet_fields": {"descdistrito": {"merlo": 123, "moreno": 45}}
        }
    }
    monkeypatch.setattr(s, "_fetch_data", lambda params: respuesta)
    params_capturados = {}
    monkeypatch.setattr(
        s, "_fetch_data", lambda params: params_capturados.update(params) or respuesta
    )
    conteos = s.fetch_faceta_distritos()
    assert conteos == {"MERLO": 123, "MORENO": 45}
    assert params_capturados["rows"] == 0
    assert params_capturados["facet"] == "true"
    assert params_capturados["facet.field"] == "descdistrito"
