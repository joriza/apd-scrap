"""Etapa 7 Fase 2: enriquecimiento del informe con postulantes (S14).

- Cantidad de postulantes por oferta elegible (apd.oferta.postulante).
- Ganador vía check/offer (por iddetalle).
- mis.postulaciones (ya postulado) PENDIENTE: requiere sesión del
  docente (302 -> login, verificado 2026-12-24); el campo queda
  reservado (None).
- Sin CUIL no afecta estas piezas; las propias del docente llegan con
  sesión (postergado).
"""

from apd_scrap.enriquecimiento import enriquecer_elegidos


class _FakeScraper:
    def __init__(self, postulantes, checks=None):
        self.postulantes = postulantes  # {ige: numFound}
        self.checks = checks or []  # respuesta de check/offer
        self.llamadas_post = []
        self.llamadas_check = []

    def fetch_postulantes(self, ige, designado=None):
        self.llamadas_post.append(ige)
        n = self.postulantes.get(ige)
        if n is None:
            return None
        return {"response": {"numFound": n, "docs": []}}

    def fetch_check_offer(self, iddetalles):
        self.llamadas_check.append(list(iddetalles))
        return self.checks


def _elegidos():
    return [
        (1, "0136DM0453", {"lunes": [(480, 720)]}),
        (2, "0136DM0454", {"martes": [(480, 720)]}),
    ]


def _rows():
    return {
        1: {"ige": 1, "iddetalle": 111},
        2: {"ige": 2, "iddetalle": 222},
    }


def test_enriquece_cantidad_y_ganador():
    fake = _FakeScraper(
        postulantes={1: 12, 2: 0},
        checks=[{"iddetalle": 222, "estado": "Cerrada", "nombreganador": "Juan Perez"}],
    )
    info = enriquecer_elegidos(fake, _elegidos(), _rows())
    assert info[1].postulantes == 12
    assert info[1].ganador is None
    assert info[2].postulantes == 0
    assert info[2].ganador == "Juan Perez"
    assert info[1].ya_postulado is None  # pendiente sesion


def test_fallo_suave_deja_none():
    fake = _FakeScraper(postulantes={})  # sin datos: todo falla suave
    info = enriquecer_elegidos(fake, _elegidos(), _rows())
    assert info[1].postulantes is None
    assert info[2].postulantes is None
    assert info[2].ganador is None


def test_un_solo_llamado_check_para_todos_los_elegidos():
    fake = _FakeScraper(postulantes={1: 5}, checks=[])
    enriquecer_elegidos(fake, _elegidos(), _rows())
    assert len(fake.llamadas_check) == 1
    assert sorted(fake.llamadas_check[0]) == [111, 222]


def test_columna_postulantes_en_pdf():
    from apd_scrap.reporte import ANCHOS_ELEGIDOS

    assert len(ANCHOS_ELEGIDOS) == 8  # + Postul.
    assert sum(ANCHOS_ELEGIDOS) <= 277  # entra en A4 horizontal


def test_latido_sin_materias_muestra_publicadas_reales(monkeypatch):
    """El copete del latido muestra las Publicadas reales (57, no 0)."""
    from apd_scrap.notificador import Notificador

    capturado = {}
    monkeypatch.setattr(
        "apd_scrap.utils.telegram.send_mensaje",
        lambda texto, chat_id: capturado.update(texto=texto) or True,
    )
    notif = Notificador(logger=None, chat_id=942975546)
    assert notif.sin_ofertas_materias("MERLO", publicadas=57) is True
    assert "57 Publicadas" in capturado["texto"]
    assert "ninguna de tus materias" in capturado["texto"]
