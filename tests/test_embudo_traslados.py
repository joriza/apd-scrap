"""Tests del embudo con traslados haversine (feature port-traslados, S3)."""

from apd_scrap.embudo import evaluar
from apd_scrap.traslados import haversine_km, traslado_min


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


# claves de escuela con coords (las últimas 6 letras de 'escuela')
COORDS = {
    "DM0001": {"lat": -34.7500, "lng": -58.7000},
    "DM0002": {"lat": -34.7520, "lng": -58.7010},  # ~250 m de DM0001
    "DM0009": {"lat": -34.7100, "lng": -58.7400},  # lejos (~7 km)
}


def _traslado(esc1, esc2):
    from apd_scrap import traslados

    salvos = (traslados.ARCHIVO_COORDS, traslados._DATOS_CACHE)
    traslados.ARCHIVO_COORDS = "no-existe.json"
    traslados._DATOS_CACHE = {"domicilio": {}, "escuelas": COORDS}
    try:
        return traslados.traslado_entre(esc1, esc2)
    finally:
        traslados.ARCHIVO_COORDS, traslados._DATOS_CACHE = salvos


class TestTrasladolHaversine:
    def test_misma_escuela_sin_traslado_y_sin_solape_viable(self):
        cand, eleg, causas = evaluar(
            [_oferta(1, "0136DM0001"), _oferta(2, "0136DM0001", horario="13:00 a 17:00")],
            traslados=_traslado,
        )
        assert [e[0] for e in eleg] == [1, 2]
        assert causas == {}

    def test_escuelas_cercanas_traslado_menor_que_hueco_viable(self):
        # DM0001-DM0002: ~250 m -> traslado ~7 min; hueco 60 min: viable
        cand, eleg, causas = evaluar(
            [_oferta(1, "xDM0001"), _oferta(2, "yDM0002", horario="13:00 a 17:00")],
            traslados=_traslado,
        )
        assert [e[0] for e in eleg] == [1, 2]
        assert causas == {}

    def test_escuelas_lejanas_traslado_mayor_que_hueco_cae(self):
        # DM0001-DM0009: ~7 km -> traslado ~27 min; hueco 60 min: viable
        # usamos hueco de 10 min (11:00 a 12:50 vs 13:00) para forzar la caída
        km = haversine_km(
            COORDS["DM0001"]["lat"],
            COORDS["DM0001"]["lng"],
            COORDS["DM0009"]["lat"],
            COORDS["DM0009"]["lng"],
        )
        necesario = traslado_min(km)
        fin_primera = 60 + 180  # 12:40 -> franja 08:00-12:40 deja hueco de 20 min
        horario = "13:00 a 17:00"
        hueco = 60 - 40  # 20 min tras 12:40
        assert hueco < necesario
        cand, eleg, causas = evaluar(
            [
                _oferta(1, "xDM0001", horario="08:00 a 12:40"),
                _oferta(2, "yDM0009", horario=horario),
            ],
            traslados=_traslado,
        )
        assert causas[2] == {"CAUSA_TRASLADO_INSUFICIENTE"}
        assert [e[0] for e in eleg] == [1]

    def test_escuela_sin_coords_usa_proxy_de_hueco(self):
        # DM7777 sin coords: fallback al hueco de reloj (gap < 30 -> cae)
        cand, eleg, causas = evaluar(
            [
                _oferta(1, "xDM0001", horario="08:00 a 12:50"),
                _oferta(2, "yDM7777", horario="13:00 a 17:00"),
            ],
            traslados=_traslado,
        )
        assert causas[2] == {"CAUSA_TRASLADO_MENOR_30"}

    def test_sin_traslados_mantiene_comportamiento_previo(self):
        # traslados=None (default): proxy puro, igual que antes
        cand, eleg, causas = evaluar(
            [
                _oferta(1, "xDM0001", horario="08:00 a 12:50"),
                _oferta(2, "yDM0009", horario="13:00 a 17:00"),
            ],
        )
        assert causas[2] == {"CAUSA_TRASLADO_MENOR_30"}

    def test_motivo_de_traslado_insuficiente(self):
        from apd_scrap.embudo import motivo_de

        assert motivo_de({"CAUSA_TRASLADO_INSUFICIENTE"}) == "Traslado insuficiente"
        # precedencia: solape gana
        assert motivo_de({"CAUSA_SOLAPE_MISMA_ESCUELA", "CAUSA_TRASLADO_INSUFICIENTE"}) == (
            "Incompatibilidad Horaria"
        )

    def test_clave_escuela_normalizada(self):
        from apd_scrap import traslados
        from apd_scrap.traslados import traslado_entre

        salvos = (traslados.ARCHIVO_COORDS, traslados._DATOS_CACHE)
        traslados.ARCHIVO_COORDS = "no-existe.json"
        traslados._DATOS_CACHE = {"domicilio": {}, "escuelas": COORDS}
        try:
            assert traslado_entre("0136DM0001", "0136DM0001") == 0
            assert traslado_entre("0136DM0001", "0999DM0009") is not None
        finally:
            traslados.ARCHIVO_COORDS, traslados._DATOS_CACHE = salvos
