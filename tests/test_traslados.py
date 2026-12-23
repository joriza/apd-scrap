"""Tests de apd_scrap/traslados.py (port del modelo de ActosPublicos/coords.py)."""

import json
import math

import pytest

from apd_scrap.traslados import (
    DOMICILIO_RESPALDO,
    cargar,
    distancia_escuela_escuela_km,
    domicilio,
    guardar,
    haversine_km,
    traslado_entre,
    traslado_min,
)


@pytest.fixture
def coords(tmp_path, monkeypatch):
    """JSON de coordenadas en un dir temporal (aisla el cache del proceso)."""
    ruta = tmp_path / "escuelas_coords.json"
    monkeypatch.setattr("apd_scrap.traslados.ARCHIVO_COORDS", str(ruta))
    monkeypatch.setattr("apd_scrap.traslados._DATOS_CACHE", None)
    return ruta


class TestHaversineYModelo:
    def test_distancia_cero_en_mismo_punto(self):
        assert haversine_km(-34.7, -58.7, -34.7, -58.7) == 0.0

    def test_distancia_conocida_merlo_moron(self):
        # Merlo centro a Moron centro: ~10 km en linea recta (verificado)
        km = haversine_km(-34.7034, -58.7184, -34.6658, -58.6200)
        assert 9.0 < km < 11.0

    def test_distancia_simetrica(self):
        a, b = (-34.70, -58.72), (-34.75, -58.70)
        assert math.isclose(haversine_km(*a, *b), haversine_km(*b, *a), rel_tol=1e-12)

    def test_traslado_min_modelo_calibrado(self):
        # (km/40*60 + 3) * 2 — valores de ActosPublicos 2026-12-17
        assert traslado_min(0) == 6  # (0/40*60+3)*2
        assert traslado_min(3.0) == 15  # (4.5+3)*2 = 15
        assert traslado_min(8.0) == 30  # (12+3)*2 = 30

    def test_traslado_min_es_int_y_crece_con_km(self):
        prev = traslado_min(1)
        for km in (2, 5, 10, 20):
            cur = traslado_min(km)
            assert isinstance(cur, int)
            assert cur > prev
            prev = cur


class TestCargarYGuardar:
    def test_sin_json_crea_estructura_con_domicilio_respaldo(self, coords):
        datos = cargar()
        assert datos["escuelas"] == {}
        assert domicilio() == DOMICILIO_RESPALDO

    def test_json_corrupto_usa_respaldo_sin_cortar(self, coords):
        coords.write_text("{no es json", encoding="utf-8")
        datos = cargar()
        assert datos["escuelas"] == {}
        assert domicilio() == DOMICILIO_RESPALDO

    def test_domicilio_del_json_fuente_sobre_respaldo(self, coords):
        guardar(
            {
                "domicilio": {"lat": -34.8, "lng": -58.6, "nombre": "Casa"},
                "escuelas": {},
            }
        )
        assert domicilio() == (-34.8, -58.6)

    def test_domicilio_invalido_vuelve_a_respaldo(self, coords):
        guardar({"domicilio": {"lat": "abc", "lng": None}, "escuelas": {}})
        assert domicilio() == DOMICILIO_RESPALDO

    def test_guardar_persiste_y_cache_queda_sincronizado(self, coords):
        guardar(
            {
                "domicilio": {"lat": -34.7, "lng": -58.7},
                "escuelas": {"DM0455": {"lat": -34.75, "lng": -58.70}},
            }
        )
        datos = json.loads(coords.read_text(encoding="utf-8"))
        assert "DM0455" in datos["escuelas"]
        assert cargar()["escuelas"]["DM0455"] == datos["escuelas"]["DM0455"]


class TestTrasladoEntre:
    def test_misma_escuela_es_cero(self, coords):
        guardar({"domicilio": {}, "escuelas": {"DM0455": {"lat": -34.75, "lng": -58.70}}})
        assert traslado_entre("DM0455", "DM0455") == 0

    def test_escuelas_distintas_con_coords(self, coords):
        guardar(
            {
                "domicilio": {},
                "escuelas": {
                    "DM0455": {"lat": -34.7496, "lng": -58.7042},
                    "DM0456": {"lat": -34.7100, "lng": -58.7300},
                },
            }
        )
        km = distancia_escuela_escuela_km("DM0455", "DM0456")
        assert km is not None and 3.0 < km < 6.5
        esperado = traslado_min(km)
        assert traslado_entre("DM0455", "DM0456") == esperado
        # simétrico
        assert traslado_entre("DM0456", "DM0455") == esperado

    def test_escuela_sin_coords_devuelve_none(self, coords):
        guardar({"domicilio": {}, "escuelas": {"DM0455": {"lat": -34.75, "lng": -58.70}}})
        assert traslado_entre("DM0455", "DM9999") is None
        assert traslado_entre("DM9999", "DM0455") is None
        assert traslado_entre("DM9999", "DM8888") is None
