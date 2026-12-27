"""Tests E3 (H4): validador en capa de datos y reglas preservadas."""

import sqlite3
import sys

import pytest

import apd_scrap.validador as val
from apd_scrap.exceptions import DatabaseError
from apd_scrap.validador import auditar, clasificar


def _crear_bd(ofertas, postulantes):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE ofertas (ige INTEGER PRIMARY KEY, estado TEXT, descdistrito TEXT)")
    con.execute(
        "CREATE TABLE postulantes (id INTEGER PRIMARY KEY, ige INTEGER, cuil TEXT, designado TEXT)"
    )
    con.executemany("INSERT INTO ofertas VALUES (?,?,?)", ofertas)
    con.executemany("INSERT INTO postulantes (ige, cuil, designado) VALUES (?,?,?)", postulantes)
    con.commit()
    return con


def test_auditar_usa_consulta_agregada_constante_sin_n_plus_1():
    def consultas_para(n_ofertas):
        ofertas = []
        postulantes = []
        for i in range(n_ofertas):
            ige = 9000000 + i
            ofertas.append((ige, "DESIGNADA" if i % 2 else "Publicada", "MERLO"))
            postulantes.append((ige, f"20{i:07d}", "S" if i % 3 == 0 else "N"))
        con = _crear_bd(ofertas, postulantes)
        traza: list[str] = []
        con.set_trace_callback(traza.append)
        rep = auditar(con)
        con.close()
        selects = [s for s in traza if s.lstrip().upper().startswith("SELECT")]
        assert rep["verificadas"] == n_ofertas
        return len(selects)

    assert consultas_para(1) == 1
    assert consultas_para(25) == 1


def test_main_usa_database_connection_y_repositorio(monkeypatch, tmp_path):
    ruta = tmp_path / "validador.db"
    con = sqlite3.connect(str(ruta))
    con.execute("CREATE TABLE ofertas (ige INTEGER PRIMARY KEY, estado TEXT, descdistrito TEXT)")
    con.execute(
        "CREATE TABLE postulantes (id INTEGER PRIMARY KEY, ige INTEGER, cuil TEXT, designado TEXT)"
    )
    con.execute("INSERT INTO ofertas VALUES (9000001, 'DESIGNADA', 'MERLO')")
    con.execute("INSERT INTO postulantes (ige, cuil, designado) VALUES (9000001, '20345678', 'S')")
    con.commit()
    traza: list[str] = []
    con.set_trace_callback(traza.append)

    class FakeDatabaseConnection:
        def __init__(self, db_path):
            assert db_path == str(ruta)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.close()

        def connect(self):
            return con

        def close(self):
            pass

    monkeypatch.setattr(val, "DatabaseConnection", FakeDatabaseConnection)

    def prohibido(*args, **kwargs):
        raise AssertionError("validador no debe llamar sqlite3.connect directo")

    monkeypatch.setattr(val.sqlite3, "connect", prohibido)
    monkeypatch.setattr(sys, "argv", ["validador", "--db", str(ruta), "--json"])

    assert val.main() == 0
    selects = [s for s in traza if s.lstrip().upper().startswith("SELECT")]
    assert len(selects) == 1
    con.close()


def test_main_maneja_database_error(monkeypatch, caplog):
    class DbErrorConnection:
        def __init__(self, db_path):
            pass

        def __enter__(self):
            raise DatabaseError("base corrupta")

        def __exit__(self, *args):
            return None

    monkeypatch.setattr(val, "DatabaseConnection", DbErrorConnection)
    monkeypatch.setattr(sys, "argv", ["validador"])

    assert val.main() == 1
    assert "Error de base de datos" in caplog.text


@pytest.mark.parametrize(
    "estado,designados,esperado",
    [
        ("DESIGNADA", 1, ("OK", "1 designado")),
        ("DESIGNADA", 0, ("REVISAR", "sin designado")),
        ("DESIGNADA", 2, ("ERROR", "2 designados")),
        ("RENUNCIADA", 1, ("OK", "1 designado")),
        ("RENUNCIADA", 0, ("REVISAR", "sin designado")),
        ("Publicada", 0, ("OK", "sin designados")),
        ("Publicada", 1, ("ERROR", "1 designado")),
        ("Desierta", 0, ("OK", "sin designados")),
        ("Desierta", 1, ("ERROR", "1 designado")),
        ("Finalizada", 0, ("OK", "sin designados")),
        ("Finalizada", 2, ("ERROR", "2 designados")),
    ],
)
def test_regla_designados_por_estado_preservada(estado, designados, esperado):
    ige = 9000100
    postulantes = [
        (ige, f"2034567{i}", "S" if i < designados else "N") for i in range(max(designados, 1))
    ]
    con = _crear_bd([(ige, estado, "MERLO")], postulantes)
    assert clasificar(con, ige, estado) == esperado
    con.close()


@pytest.mark.parametrize(
    "estado,esperado",
    [
        ("Anulada", ("OK", "sin regla (anulada)")),
        ("Cerrada", ("OK", "sin regla (cerrada)")),
    ],
)
def test_estados_sin_regla_preservados(estado, esperado):
    ige = 9000200
    con = _crear_bd([(ige, estado, "MERLO")], [(ige, "20345678", "S")])
    assert clasificar(con, ige, estado) == esperado
    con.close()


def test_verificabilidad_umbral_y_hueco_preservados():
    con = _crear_bd(
        [(3793999, "DESIGNADA", "MERLO"), (9000300, "DESIGNADA", "MERLO")],
        [(3793999, "20345678", "N")],
    )
    assert clasificar(con, 3793999, "DESIGNADA") == (
        "NO_VERIFICABLE",
        "fuera de ventana API",
    )
    assert clasificar(con, 9000300, "DESIGNADA") == (
        "NO_VERIFICABLE",
        "sin datos de postulantes",
    )
    con.close()
