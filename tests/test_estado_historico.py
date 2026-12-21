"""Tests para el historial de estados de ofertas (estado_historico).

Se alimenta automáticamente en cada save_ofertas: si una oferta llega con
un estado distinto al vigente, se cierra el intervalo anterior
(visto_hasta) y se abre el nuevo (visto_desde). El estado vigente es el de
visto_hasta IS NULL.
"""

import sqlite3

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import OfertaRepository


def vigentes(con: sqlite3.Connection, ige: int) -> list[tuple]:
    return con.execute(
        "SELECT estado, visto_desde, visto_hasta FROM estado_historico "
        "WHERE ige=? AND visto_hasta IS NULL",
        (ige,),
    ).fetchall()


def todos(con: sqlite3.Connection, ige: int) -> list[tuple]:
    return con.execute(
        "SELECT estado, visto_desde, visto_hasta FROM estado_historico "
        "WHERE ige=? ORDER BY visto_desde",
        (ige,),
    ).fetchall()


class TestEstadoHistorico:
    def test_primera_ingesta_abre_intervalo(self, tmp_path):
        db = DatabaseConnection(str(tmp_path / "t.db"))
        db.initialize_schema()
        repo = OfertaRepository(db)
        repo.save_ofertas([{"ige": 1, "estado": "Publicada", "cargo": "Prof"}], "MERLO")
        rows = vigentes(db.connect(), 1)
        assert len(rows) == 1
        assert rows[0][0] == "Publicada"
        assert rows[0][2] is None  # abierto

    def test_cambio_de_estado_cierra_y_abre(self, tmp_path):
        db = DatabaseConnection(str(tmp_path / "t.db"))
        db.initialize_schema()
        repo = OfertaRepository(db)
        repo.save_ofertas([{"ige": 1, "estado": "Publicada"}], "MERLO")
        repo.save_ofertas([{"ige": 1, "estado": "DESIGNADA"}], "MERLO")
        con = db.connect()
        vig = vigentes(con, 1)
        assert len(vig) == 1 and vig[0][0] == "DESIGNADA" and vig[0][2] is None
        hist = todos(con, 1)
        assert len(hist) == 2
        assert hist[0][0] == "Publicada" and hist[0][2] is not None  # cerrado

    def test_mismo_estado_no_duplica(self, tmp_path):
        db = DatabaseConnection(str(tmp_path / "t.db"))
        db.initialize_schema()
        repo = OfertaRepository(db)
        repo.save_ofertas([{"ige": 1, "estado": "Publicada"}], "MERLO")
        repo.save_ofertas([{"ige": 1, "estado": "Publicada"}], "MERLO")
        assert len(todos(db.connect(), 1)) == 1

    def test_vuelta_al_mismo_estado_permite_dos_intervalos(self, tmp_path):
        db = DatabaseConnection(str(tmp_path / "t.db"))
        db.initialize_schema()
        repo = OfertaRepository(db)
        repo.save_ofertas([{"ige": 1, "estado": "Publicada"}], "MERLO")
        repo.save_ofertas([{"ige": 1, "estado": "DESIGNADA"}], "MERLO")
        repo.save_ofertas([{"ige": 1, "estado": "Publicada"}], "MERLO")  # renuncia y re-apertura
        con = db.connect()
        assert len(todos(con, 1)) == 3
        vig = vigentes(con, 1)
        assert vig[0][0] == "Publicada" and vig[0][2] is None

    def test_lote_mixto_en_una_ingesta(self, tmp_path):
        db = DatabaseConnection(str(tmp_path / "t.db"))
        db.initialize_schema()
        repo = OfertaRepository(db)
        repo.save_ofertas(
            [
                {"ige": 10, "estado": "Publicada"},
                {"ige": 11, "estado": "DESIGNADA"},
            ],
            "MERLO",
        )
        con = db.connect()
        assert vigentes(con, 10)[0][0] == "Publicada"
        assert vigentes(con, 11)[0][0] == "DESIGNADA"
