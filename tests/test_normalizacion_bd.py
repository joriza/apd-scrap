"""Tests de normalización de BD: Fase 0 (canonicalización) y Fase 1 (catálogos)."""

from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path

from apd_scrap.database.canonical import (
    canonical_descripcion,
    canonical_key,
    canonical_texto,
)
from apd_scrap.database.connection import DatabaseConnection


class TestCanonicalizacion:
    def test_colapsa_espacios_y_normaliza_unicode(self):
        assert canonical_texto("  Profesor   de   Educación ") == "Profesor de Educación"
        # NFD (e + combining acute) se normaliza a NFC
        assert canonical_texto("Educacio\u0301n") == "Educación"

    def test_vacios_quedan_vacios(self):
        assert canonical_texto(None) == ""
        assert canonical_texto("   ") == ""
        assert canonical_key(None) is None
        assert canonical_key("   ") is None

    def test_key_en_mayusculas(self):
        assert canonical_key(" *ra ") == "*RA"
        assert canonical_key("0071dm0467") == "0071DM0467"

    def test_descripcion_prefiere_variante_sin_caracter_roto(self):
        assert canonical_descripcion(["MART\ufffdN", "MARTÍN", "MARTÍN"]) == "MARTÍN"

    def test_descripcion_mas_frecuente_entre_limpias(self):
        assert canonical_descripcion(["Docente", "Profesor", "Profesor"]) == "Profesor"

    def test_descripcion_sin_valores(self):
        assert canonical_descripcion([]) is None
        assert canonical_descripcion([None, "  "]) is None


class TestCatalogos:
    def _db(self):
        db = DatabaseConnection(":memory:")
        assert db.initialize_schema()
        return db

    def test_initialize_schema_crea_tablas_catalogo(self):
        db = self._db()
        conn = db.connect()
        tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"materias", "escuelas", "operadores", "niveles"} <= tablas

    def test_save_ofertas_puebla_catalogos(self):
        db = self._db()
        doc = {
            "ige": 1001,
            "estado": "Publicada",
            "areaincumbencia": " *ra ",
            "descripcioncargo": "  Profesor   de  Educación ",
            "escuela": "0071DM0467",
            "domiciliodesempeno": "  Av.   Siempreviva 742 ",
            "descdistrito": "MERLO",
            "cuilautor": "20111111112",
            "nivelmodalidad": "SEC",
            "descnivelmodalidad": "Secundaria",
        }
        assert db.save_ofertas([doc], distrito="MERLO") == 1
        conn = db.connect()
        assert (
            conn.execute(
                "SELECT descripcion_canonica FROM materias WHERE codigo=?", ("*RA",)
            ).fetchone()[0]
            == "Profesor de Educación"
        )
        assert conn.execute(
            "SELECT domicilio_canonico, distrito FROM escuelas WHERE cue=?", ("0071DM0467",)
        ).fetchone() == ("Av. Siempreviva 742", "MERLO")
        assert conn.execute("SELECT 1 FROM operadores WHERE cuil=?", ("20111111112",)).fetchone()
        assert (
            conn.execute(
                "SELECT descripcion_canonica FROM niveles WHERE codigo=?", ("SEC",)
            ).fetchone()[0]
            == "Secundaria"
        )
        # La tabla ofertas conserva sus columnas y el dato original
        fila = conn.execute(
            "SELECT areaincumbencia, descripcioncargo FROM ofertas WHERE ige=1001"
        ).fetchone()
        assert fila == (" *ra ", "  Profesor   de  Educación ")

    def test_save_ofertas_idempotente_y_no_inserta_vacios(self):
        db = self._db()
        docs = [
            {
                "ige": 1,
                "estado": "Publicada",
                "areaincumbencia": "LT1",
                "descripcioncargo": "Lengua",
                "escuela": "",
                "cuilautor": None,
            },
            {
                "ige": 2,
                "estado": "Publicada",
                "areaincumbencia": "LT1",
                "descripcioncargo": "Lengua",
                "escuela": "",
                "cuilautor": None,
            },
        ]
        assert db.save_ofertas(docs, distrito="MERLO") == 2
        db.save_ofertas(docs, distrito="MERLO")
        conn = db.connect()
        assert conn.execute("SELECT COUNT(*) FROM materias").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM escuelas").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM operadores").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM niveles").fetchone()[0] == 0

    def test_descripcion_rota_no_pisa_descripcion_limpia(self):
        db = self._db()
        db.save_ofertas(
            [
                {
                    "ige": 1,
                    "estado": "Publicada",
                    "nivelmodalidad": "SEC",
                    "descnivelmodalidad": "Secundaria",
                }
            ],
            distrito="MERLO",
        )
        db.save_ofertas(
            [
                {
                    "ige": 2,
                    "estado": "Publicada",
                    "nivelmodalidad": "SEC",
                    "descnivelmodalidad": "Secund\ufffdria",
                }
            ],
            distrito="MERLO",
        )
        conn = db.connect()
        assert (
            conn.execute("SELECT descripcion_canonica FROM niveles WHERE codigo='SEC'").fetchone()[
                0
            ]
            == "Secundaria"
        )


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


class TestDocentesYPostulaciones:
    def _db(self):
        db = DatabaseConnection(":memory:")
        assert db.initialize_schema()
        return db

    def test_initialize_schema_crea_docentes_y_postulaciones(self):
        conn = self._db().connect()
        tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"docentes", "postulaciones"} <= tablas

    def test_save_postulantes_escribe_docentes_y_postulaciones(self):
        db = self._db()
        docs = [
            _postulante(ige=500, idpostulacion=9001),
            _postulante(ige=501, idpostulacion=9002, pun_titu=21.0),
            _postulante(ige=502, idpostulacion=9003, cuil="20999999999", nombres="OTRA"),
        ]
        assert db.save_postulantes(docs, ige=500) == 3
        conn = db.connect()
        # 2 docentes distintos (un solo registro por cuil)
        assert conn.execute("SELECT COUNT(*) FROM docentes").fetchone()[0] == 2
        # 3 postulaciones
        assert conn.execute("SELECT COUNT(*) FROM postulaciones").fetchone()[0] == 3
        # contrato intacto: postulantes con las 3 filas
        assert conn.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 3
        fila = conn.execute(
            "SELECT nombres, telefono, email, tiene_cargo_titular, pun_titu, pun_res "
            "FROM docentes WHERE cuil='20217355827'"
        ).fetchone()
        assert fila == ("JORGE IZAGUIRRE", "221-555-0000", "j@example.com", "N", 21.0, 10.5)
        post = conn.execute(
            "SELECT ige, cuil, designado, puntaje, prioridad FROM postulaciones "
            "WHERE idpostulacion=9001"
        ).fetchone()
        assert post == (500, "20217355827", "N", 30.5, 1)

    def test_save_postulantes_actualiza_docente_sin_duplicar(self):
        db = self._db()
        db.save_postulantes([_postulante(ige=500, idpostulacion=9001)], ige=500)
        db.save_postulantes(
            [_postulante(ige=501, idpostulacion=9002, telefono="221-555-1111")], ige=501
        )
        conn = db.connect()
        assert conn.execute("SELECT COUNT(*) FROM docentes").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM postulaciones").fetchone()[0] == 2
        assert (
            conn.execute("SELECT telefono FROM docentes WHERE cuil='20217355827'").fetchone()[0]
            == "221-555-1111"
        )

    def test_postulantes_desactualizado_no_pisa_dato_bueno_con_null(self):
        db = self._db()
        db.save_postulantes([_postulante(ige=500, idpostulacion=9001)], ige=500)
        db.save_postulantes(
            [_postulante(ige=501, idpostulacion=9002, email=None, telefono=None)], ige=501
        )
        conn = db.connect()
        assert conn.execute(
            "SELECT email, telefono FROM docentes WHERE cuil='20217355827'"
        ).fetchone() == ("j@example.com", "221-555-0000")


class TestMigracionNoDestructiva:
    def _db_vieja(self, tmp_path):
        ruta = tmp_path / "vieja.db"
        con = sqlite3.connect(ruta)
        con.executescript(
            """
            CREATE TABLE ofertas (
                ige INTEGER PRIMARY KEY, estado TEXT, areaincumbencia TEXT,
                descripcioncargo TEXT, descripcionarea TEXT, escuela TEXT,
                domiciliodesempeno TEXT, descdistrito TEXT, cuilautor TEXT,
                nivelmodalidad TEXT, descnivelmodalidad TEXT
            );
            CREATE TABLE postulantes (
                ige INTEGER, cuil TEXT, puntaje REAL, designado TEXT, nombres TEXT,
                idpostulacion INTEGER, areaincumbencia TEXT, cargo TEXT,
                telefono TEXT, fechanacimiento TEXT, listadoorigen TEXT, cupof INTEGER,
                estadopostulacion TEXT, recalificadoart TEXT, pun_titu REAL,
                prioridad INTEGER, email TEXT, TieneCargoTitular TEXT, pun_res REAL,
                tienehojaruta TEXT, cuilautor TEXT
            );
            INSERT INTO ofertas VALUES
              (1,'Publicada',' lt1 ','  Lengua   y Literatura ','','0071dm0467',
               '  Calle   Falsa 123 ','Merlo', '20111111112 ','sec','Secund\ufffdria'),
              (2,'Publicada','LT1','Lengua y Literatura','','0071DM0467',
               'Calle Falsa 123','MERLO','20111111112','SEC','Secundaria');
            INSERT INTO postulantes VALUES
              (1,'20217355827',30.0,'S','JORGE','9001','LT1','Prof','111','1980','L1',1,
               'Activa','N',20.0,1,'j@x.com','N',10.0,'S','20111111112'),
              (2,'20217355827',31.0,'N','JORGE','9002','LT1','Prof','222','1980','L1',1,
               'Activa','N',21.0,2,'j2@x.com','N',11.0,'S','20111111112');
            """
        )
        con.commit()
        con.close()
        return ruta

    def _modulo(self):
        ruta = Path(__file__).resolve().parent.parent / "scripts" / "migrar_normalizacion.py"
        spec = importlib.util.spec_from_file_location("migrar_normalizacion", ruta)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_migra_catalogos_docentes_y_postulaciones(self, tmp_path):
        ruta = self._db_vieja(tmp_path)
        mod = self._modulo()
        conteos = mod.migrar(ruta)
        assert conteos == {
            "materias": 1,
            "escuelas": 1,
            "operadores": 1,
            "niveles": 1,
            "docentes": 1,
            "postulaciones": 2,
        }
        con = sqlite3.connect(ruta)
        # descripciones canónicas (colapsa espacios; prefiere variante limpia)
        assert con.execute("SELECT codigo, descripcion_canonica FROM materias").fetchall() == [
            ("LT1", "Lengua y Literatura")
        ]
        assert con.execute("SELECT descripcion_canonica FROM niveles").fetchone()[0] == (
            "Secundaria"
        )
        assert con.execute("SELECT cue, domicilio_canonico, distrito FROM escuelas").fetchone() == (
            "0071DM0467",
            "Calle Falsa 123",
            "Merlo",
        )
        # docente único con el registro más reciente (rowid mayor)
        assert con.execute("SELECT nombres, telefono, email FROM docentes").fetchall() == [
            ("JORGE", "222", "j2@x.com")
        ]
        # tablas viejas intactas
        assert con.execute("SELECT COUNT(*) FROM ofertas").fetchone()[0] == 2
        assert con.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 2
        assert (
            con.execute("SELECT areaincumbencia FROM ofertas WHERE ige=1").fetchone()[0] == " lt1 "
        )
        con.close()

    def test_migracion_idempotente(self, tmp_path):
        ruta = self._db_vieja(tmp_path)
        mod = self._modulo()
        assert mod.migrar(ruta) == mod.migrar(ruta)
