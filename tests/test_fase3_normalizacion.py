"""Tests de normalización Fase 3: columnas muertas y histórico de cuilautor."""

from __future__ import annotations

import sqlite3

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.schema import (
    COLUMNAS,
    CREATE_TABLE_POSTULANTES_SQL,
    CREATE_TABLE_SQL,
)


def _db() -> DatabaseConnection:
    db = DatabaseConnection(":memory:")
    assert db.initialize_schema()
    return db


def _postulante(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "ige": 500,
        "cuil": "20217355827",
        "puntaje": 30.5,
        "designado": "N",
        "nombres": "JORGE IZAGUIRRE",
        "idpostulacion": 9001,
        "areaincumbencia": "LT1",
        "cargo": "Profesor",
        "telefono": "221-555-0000",
        "fechanacimiento": "1980-05-01",
        "listadoorigen": "L1",
        "cupof": 1,
        "estadopostulacion": "Activa",
        "recalificadoart": "N",
        "pun_titu": 20.0,
        "prioridad": 1,
        "email": "j@example.com",
        "TieneCargoTitular": "N",
        "pun_res": 10.5,
        "tienehojaruta": "S",
        "cuilautor": "20111111112",
    }
    base.update(overrides)
    return base


class TestS1ObservacionesIdsuna:
    """S1: observaciones e idsuna siguen en esquema, COLUMNAS y escritura."""

    def test_columnas_presentes_en_esquema_y_lista(self):
        assert "observaciones" in COLUMNAS
        assert "idsuna" in COLUMNAS
        assert "observaciones TEXT" in CREATE_TABLE_SQL
        assert "idsuna INTEGER" in CREATE_TABLE_SQL

    def test_save_ofertas_conserva_observaciones_e_idsuna(self):
        db = _db()
        doc = {
            "ige": 700,
            "estado": "Publicada",
            "observaciones": "Dato importante para el docente",
            "idsuna": 12345,
        }
        assert db.save_ofertas([doc], distrito="MERLO") == 1
        conn = db.connect()
        columnas = {fila[1] for fila in conn.execute("PRAGMA table_info(ofertas)").fetchall()}
        assert {"observaciones", "idsuna"} <= columnas
        assert conn.execute(
            "SELECT observaciones, idsuna FROM ofertas WHERE ige=700"
        ).fetchone() == ("Dato importante para el docente", 12345)

    def test_save_ofertas_reguarda_y_conserva_observaciones_e_idsuna(self):
        db = _db()
        doc = {
            "ige": 701,
            "estado": "Publicada",
            "observaciones": "Observación vigente",
            "idsuna": 77,
        }
        db.save_ofertas([doc], distrito="MERLO")
        doc["estado"] = "Cerrada"
        assert db.save_ofertas([doc], distrito="MERLO") == 1
        row = (
            db.connect()
            .execute("SELECT estado, observaciones, idsuna FROM ofertas WHERE ige=701")
            .fetchone()
        )
        assert row == ("Cerrada", "Observación vigente", 77)


class TestS2S3CuilautorPostulantes:
    """S2/S3: altas nuevas no escriben cuilautor; re-save conserva histórico."""

    def test_alta_nueva_deja_cuilautor_null_aunque_payload_lo_traiga(self):
        db = _db()
        assert db.save_postulantes([_postulante(cuilautor="20111111112")], ige=500) == 1
        conn = db.connect()
        fila = conn.execute(
            "SELECT cuilautor, nombres, puntaje FROM postulantes WHERE ige=500 AND cuil=?",
            ("20217355827",),
        ).fetchone()
        assert fila == (None, "JORGE IZAGUIRRE", 30.5)

    def test_reguardar_preserva_cuilautor_historico_y_actualiza_el_resto(self):
        db = _db()
        conn = db.connect()
        # Fila histórica previa a la fase 3 (con cuilautor persistido)
        conn.execute(
            """INSERT INTO postulantes (
                   ige, cuil, puntaje, designado, nombres, idpostulacion,
                   areaincumbencia, cargo, telefono, fechanacimiento,
                   listadoorigen, cupof, estadopostulacion, recalificadoart,
                   pun_titu, prioridad, email, TieneCargoTitular, pun_res,
                   tienehojaruta, cuilautor
               ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                500,
                "20217355827",
                30.5,
                "N",
                "JORGE IZAGUIRRE",
                9001,
                "LT1",
                "Profesor",
                "221-555-0000",
                "1980-05-01",
                "L1",
                1,
                "Activa",
                "N",
                20.0,
                1,
                "j@example.com",
                "N",
                10.5,
                "S",
                "20999999999",
            ),
        )
        conn.commit()
        docs = [
            _postulante(
                puntaje=33.0,
                nombres="JORGE IZAGUIRRE ACTUALIZADO",
                telefono="221-555-9999",
                designado="S",
                cuilautor="20111111112",
            )
        ]
        assert db.save_postulantes(docs, ige=500) == 1
        fila = conn.execute(
            "SELECT cuilautor, puntaje, nombres, telefono, designado FROM postulantes "
            "WHERE ige=500 AND cuil=?",
            ("20217355827",),
        ).fetchone()
        assert fila == (
            "20999999999",
            33.0,
            "JORGE IZAGUIRRE ACTUALIZADO",
            "221-555-9999",
            "S",
        )
        # El resto de las filas/columnas sigue siendo una única fila actualizada
        assert conn.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 1

    def test_reguardar_sin_cuilautor_en_payload_no_pisa_historico_con_null(self):
        db = _db()
        conn = db.connect()
        db.save_postulantes([_postulante()], ige=500)
        conn.execute("UPDATE postulantes SET cuilautor='20999999999' WHERE ige=500")
        conn.commit()
        assert db.save_postulantes([_postulante(cuilautor=None, puntaje=41.0)], ige=500) == 1
        row = conn.execute(
            "SELECT cuilautor, puntaje FROM postulantes WHERE ige=500 AND cuil=?",
            ("20217355827",),
        ).fetchone()
        assert row == ("20999999999", 41.0)

    def test_base_vieja_con_historico_mantiene_valor_al_reguardar(self, tmp_path):
        ruta = tmp_path / "vieja.db"
        con = sqlite3.connect(ruta)
        con.executescript(CREATE_TABLE_SQL + CREATE_TABLE_POSTULANTES_SQL)
        con.execute("INSERT INTO ofertas (ige, estado) VALUES (500, 'Publicada')")
        con.execute(
            """INSERT INTO postulantes (
                   ige, cuil, puntaje, designado, nombres, idpostulacion,
                   areaincumbencia, cargo, telefono, fechanacimiento,
                   listadoorigen, cupof, estadopostulacion, recalificadoart,
                   pun_titu, prioridad, email, TieneCargoTitular, pun_res,
                   tienehojaruta, cuilautor
               ) VALUES (500,'20217355827',30.5,'N','JORGE IZAGUIRRE',9001,
                         'LT1','Profesor','221-555-0000','1980-05-01','L1',1,
                         'Activa','N',20.0,1,'j@example.com','N',10.5,'S',
                         '20999999999')"""
        )
        con.commit()
        con.close()

        db = DatabaseConnection(str(ruta))
        assert db.save_postulantes([_postulante(cuilautor="20111111112")], ige=500) == 1
        conn = db.connect()
        assert conn.execute(
            "SELECT cuilautor FROM postulantes WHERE ige=500 AND cuil=?",
            ("20217355827",),
        ).fetchone() == ("20999999999",)
        # Escritura dual intacta en base preexistente
        assert conn.execute("SELECT COUNT(*) FROM docentes").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM postulaciones").fetchone()[0] == 1
        db.close()

    def test_escritura_dual_docentes_y_postulaciones_intacta(self):
        db = _db()
        docs = [
            _postulante(ige=500, idpostulacion=9001, cuilautor="20111111112"),
            _postulante(ige=501, idpostulacion=9002, pun_titu=21.0),
            _postulante(ige=502, idpostulacion=9003, cuil="20999999999", nombres="OTRA"),
        ]
        assert db.save_postulantes(docs, ige=500) == 3
        conn = db.connect()
        assert conn.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 3
        assert (
            conn.execute("SELECT COUNT(*) FROM postulantes WHERE cuilautor IS NOT NULL").fetchone()[
                0
            ]
            == 0
        )
        assert conn.execute("SELECT COUNT(*) FROM docentes").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM postulaciones").fetchone()[0] == 3
        assert conn.execute(
            "SELECT nombres, telefono, email, tiene_cargo_titular, pun_titu, pun_res "
            "FROM docentes WHERE cuil='20217355827'"
        ).fetchone() == ("JORGE IZAGUIRRE", "221-555-0000", "j@example.com", "N", 21.0, 10.5)
        assert conn.execute(
            "SELECT ige, cuil, designado, puntaje, prioridad FROM postulaciones "
            "WHERE idpostulacion=9001"
        ).fetchone() == (500, "20217355827", "N", 30.5, 1)
