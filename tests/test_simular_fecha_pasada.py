"""Tests del simulador de fecha pasada (scripts/simular_fecha_pasada.py)."""

import importlib.util
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _cargar_modulo():
    ruta = ROOT / "scripts" / "simular_fecha_pasada.py"
    spec = importlib.util.spec_from_file_location("simular_fecha_pasada", ruta)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def db(tmp_path):
    ruta = tmp_path / "apd.db"
    con = sqlite3.connect(ruta)
    con.executescript(
        """
        CREATE TABLE ofertas (
            ige INTEGER PRIMARY KEY, iddetalle INTEGER, descdistrito TEXT,
            estado TEXT, areaincumbencia TEXT, iniciooferta TEXT, finoferta TEXT,
            timestamp TEXT, nombre_ganador TEXT
        );
        CREATE TABLE postulantes (ige INTEGER, puntaje REAL);
        """
    )
    con.executemany(
        "INSERT INTO ofertas VALUES (?,?,?,?,?,?,?,?,?)",
        [
            (
                1,
                11,
                "MERLO",
                "Cerrada",
                "EPO",
                "2026-04-10T08:00:00Z",
                "2026-04-20T08:00:00Z",
                "2026-04-10",
                "GANADOR UNO",
            ),
            (
                2,
                22,
                "MERLO",
                "Publicada",
                "EPO",
                "2026-04-01T08:00:00Z",
                "2026-04-25T08:00:00Z",
                "2026-04-01",
                None,
            ),
            (
                3,
                33,
                "MERLO",
                "Publicada",
                "EPO",
                "2026-04-17T08:00:00Z",
                "2026-04-30T08:00:00Z",
                "2026-04-17",
                None,
            ),
            (
                4,
                44,
                "MORENO",
                "Publicada",
                "EPO",
                "2026-04-10T08:00:00Z",
                "2026-04-20T08:00:00Z",
                "2026-04-10",
                None,
            ),
        ],
    )
    con.executemany(
        "INSERT INTO postulantes VALUES (?,?)", [(1, 45.0), (1, 41.5), (1, None), (2, 30.0)]
    )
    con.commit()
    con.close()
    return ruta


def test_fetch_all_records_devuelve_solo_activas_en_la_fecha(db):
    mod = _cargar_modulo()
    with mod.FakeScraperFecha("2026-04-16", db_path=db) as scraper:
        data = scraper.fetch_all_records("MERLO", estado="publicada")
    docs = data["response"]["docs"]
    # ige 1 y 2 activas el 16/4; 3 empieza el 17; 4 es otro distrito
    assert [d["ige"] for d in docs] == [1, 2]
    # todas llegan como Publicadas y con timestamp = fecha simulada
    assert all(d["estado"] == "Publicada" for d in docs)
    assert all(d["timestamp"].startswith("2026-04-16") for d in docs)


def test_fetch_postulantes_y_check_offer_desde_bd(db):
    mod = _cargar_modulo()
    with mod.FakeScraperFecha("2026-04-16", db_path=db) as scraper:
        post = scraper.fetch_postulantes(1)["response"]
        assert post["numFound"] == 2
        assert sorted(d["puntaje"] for d in post["docs"]) == [41.5, 45.0]
        checks = scraper.fetch_check_offer([11, 22])
    assert checks == [{"iddetalle": 11, "nombreganador": "GANADOR UNO"}]


def test_filtrar_docentes_por_nombre_parcial_o_slug():
    mod = _cargar_modulo()
    docentes = [
        type("D", (), {"nombre": "Patricia Soliz"})(),
        type("D", (), {"nombre": "Yanina Duran"})(),
        type("D", (), {"nombre": "Jorge Izaguirre"})(),
    ]
    assert [d.nombre for d in mod.filtrar_docentes(docentes, ["soliz"])] == ["Patricia Soliz"]
    assert [d.nombre for d in mod.filtrar_docentes(docentes, ["Patricia Soliz"])] == [
        "Patricia Soliz"
    ]
    # sin filtros: todos los docentes activos (herramienta general de desarrollo)
    assert len(mod.filtrar_docentes(docentes, [])) == 3
    assert mod.filtrar_docentes(docentes, ["inexistente"]) == []
