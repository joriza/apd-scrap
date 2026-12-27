"""
Tests unitarios para el módulo apd_scrap.database.connection
"""

import sqlite3
from unittest.mock import MagicMock, Mock, PropertyMock, patch

import pytest

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.schema import COLUMNAS, CREATE_TABLE_POSTULANTES_SQL
from apd_scrap.exceptions import DatabaseError, SchemaError


@pytest.fixture(autouse=True)
def _aislar_escrituras_bd(aislar_cwd):
    """Aísla las escrituras de BD del módulo en un directorio temporal.

    Los tests usan DatabaseConnection() sin argumento (default "apd.db" en
    cwd); sin esto cada corrida crea/modifica apd.db en la raíz del repo.
    Delega el aislamiento en la fixture común ``aislar_cwd``.
    """
    return aislar_cwd


@pytest.fixture
def mock_db_connection():
    """Fixture que crea un mock de conexión a base de datos."""
    mock_conn = Mock(spec=sqlite3.Connection)
    mock_cursor = Mock()
    mock_conn.cursor.return_value = mock_cursor
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=None)
    return mock_conn


@pytest.fixture
def db_connection():
    """Fixture que crea una instancia de DatabaseConnection."""
    return DatabaseConnection(":memory:")


class TestSincronizacionGanadorEncabezado:
    """El encabezado de la API trae cuilganador/nombreganador/puntajeganador.

    save_ofertas debe sincronizarlo cuando la fila de BD no tiene ganador
    (caso IGE 4282803: congelada sin designado, el ganador apareció después
    solo en el encabezado y la BD lo perdía). Nunca pisa un ganador ya
    registrado (ni el sincronizado por postulantes con designado='S').
    """

    @staticmethod
    def _cursor_con_ganador(ganador_bd):
        """Cursor fake: fetchone responde según el SELECT ejecutado."""

        class _Cursor:
            def __init__(self):
                self.updates_ganador = []
                self._ultimo_sql = ""

            def execute(self, sql, params=()):
                self._ultimo_sql = sql
                self._ultimos_params = params
                if "UPDATE ofertas" in sql and "cuil_ganador" in sql:
                    self.updates_ganador.append(tuple(params))
                return self

            def fetchone(self):
                if (
                    "cuil_ganador, nombre_ganador" in self._ultimo_sql
                    and "UPDATE" not in self._ultimo_sql
                ):
                    return (ganador_bd, "NOMBRE BD") if ganador_bd else None
                return None

            def __iter__(self):
                return iter([])

            def executemany(self, sql, values):
                pass

        return _Cursor()

    def _guardar(self, mock_connect, oferta_doc, ganador_bd=None):
        mock_conn = Mock()
        cursor = self._cursor_con_ganador(ganador_bd)
        mock_conn.cursor.return_value = cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn
        with DatabaseConnection() as db:
            db.save_ofertas([oferta_doc])
        return cursor

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_encabezado_con_ganador_actualiza_fila_sin_ganador(self, mock_connect):
        """Doc con cuilganador + BD sin ganador: UPDATE con los 3 campos."""
        doc = {
            "ige": 4282803,
            "estado": "RENUNCIADA",
            "cuilganador": "20329871313",
            "nombreganador": "DE LIMA GERVASIO",
            "puntajeganador": 52.05,
        }
        cursor = self._guardar(mock_connect, doc)
        assert cursor.updates_ganador == [("20329871313", "DE LIMA GERVASIO", 52.05, 4282803)]

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_encabezado_sin_ganador_no_toca_la_fila(self, mock_connect):
        """Doc sin cuilganador: nada que sincronizar."""
        cursor = self._guardar(mock_connect, {"ige": 1, "estado": "Publicada"})
        assert cursor.updates_ganador == []

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_ganador_existente_no_se_pisa(self, mock_connect):
        """BD ya tiene ganador (sincronizado por postulantes): no se sobrescribe."""
        doc = {
            "ige": 4282803,
            "estado": "RENUNCIADA",
            "cuilganador": "20329871313",
            "nombreganador": "DE LIMA GERVASIO",
            "puntajeganador": 52.05,
        }
        cursor = self._guardar(mock_connect, doc, ganador_bd="20320473838")
        assert cursor.updates_ganador == []


class TestDatabaseConnection:
    """Tests para DatabaseConnection."""

    def test_inicializacion_con_path_default(self):
        """Verifica inicialización con path por defecto (desde Config)."""
        from apd_scrap.config import DEFAULT_DB_PATH

        db = DatabaseConnection()
        assert db.db_path == DEFAULT_DB_PATH

    def test_inicializacion_con_path_personalizado(self):
        """Verifica inicialización con path personalizado."""
        db = DatabaseConnection(":memory:")
        assert db.db_path == ":memory:"

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_connect_llama_sqlite3_connect(self, mock_connect):
        """Verifica que connect llame a sqlite3.connect."""
        mock_connect.return_value = Mock()
        db = DatabaseConnection(":memory:")
        db.connect()
        mock_connect.assert_called_once_with(":memory:")

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_connect_retorna_conexion(self, mock_connect):
        """Verifica que connect retorne una conexión."""
        mock_conn = Mock()
        mock_connect.return_value = mock_conn
        db = DatabaseConnection(":memory:")
        result = db.connect()
        assert result == mock_conn

    def test_close_cierra_conexion(self):
        """Verifica que close cierre la conexión."""
        db = DatabaseConnection()
        mock_conn = Mock()
        db.connection = mock_conn
        db.close()
        mock_conn.close.assert_called_once()

    def test_context_manager(self):
        """Verifica que DatabaseConnection funcione como context manager."""
        with DatabaseConnection(":memory:") as db:
            assert db is not None
            assert db.connection is not None

    def test_initialize_schema_ejecuta_create_table(self, db_connection):
        """Verifica que initialize_schema ejecute CREATE TABLE."""
        with patch.object(db_connection, "connect", return_value=Mock()) as mock_connect:
            mock_conn = mock_connect.return_value
            mock_cursor = Mock()
            mock_conn.cursor.return_value = mock_cursor

            result = db_connection.initialize_schema()

            assert result is True
            mock_cursor.execute.assert_called()

    def test_initialize_schema_con_error_sqlite(self, db_connection):
        """Verifica manejo de errores SQLite."""
        with patch.object(db_connection, "connect") as mock_connect:
            mock_conn = Mock()
            mock_conn.cursor.side_effect = sqlite3.Error("Error simulado")
            mock_conn.__enter__ = Mock(return_value=mock_conn)
            mock_conn.__exit__ = Mock(return_value=None)
            mock_connect.return_value = mock_conn

            with pytest.raises(SchemaError):
                db_connection.initialize_schema()

    def test_save_ofertas_con_lista_vacia(self, db_connection):
        """Verifica comportamiento con lista vacía."""
        result = db_connection.save_ofertas([])
        assert result == 0

    @staticmethod
    def _mock_cursor():
        """Cursor Mock compatible con save_ofertas: SELECT sin filas (dict vacío
        e fetchone None), como la BD recién creada antes del primer save."""
        cursor = MagicMock()
        cursor.execute.return_value.fetchone.return_value = None
        cursor.execute.return_value.__iter__.return_value = iter([])
        return cursor

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_ofertas_inserta_registros(self, mock_connect):
        """Verifica que save_ofertas inserte registros."""
        mock_conn = Mock()
        mock_cursor = self._mock_cursor()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            ofertas = [{"ige": 1, "estado": "Publicada"}]
            result = db.save_ofertas(ofertas)
            assert result == 1

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_ofertas_con_distrito(self, mock_connect):
        """Verifica logging con distrito."""
        mock_conn = Mock()
        mock_cursor = self._mock_cursor()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            ofertas = [{"ige": 1, "estado": "Publicada"}]
            result = db.save_ofertas(ofertas, distrito="MERLO")
            assert result == 1

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_ofertas_con_error_sqlite(self, mock_connect):
        """Verifica manejo de errores SQLite al guardar."""
        mock_conn = Mock()
        mock_conn.cursor.side_effect = sqlite3.Error("Error simulado")
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            ofertas = [{"ige": 1, "estado": "Publicada"}]
            with pytest.raises(DatabaseError):
                db.save_ofertas(ofertas)

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_get_count(self, mock_connect):
        """Verifica que get_count retorne el total de registros."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = [100]
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            result = db.get_count()
            assert result == 100

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_get_count_con_error(self, mock_connect):
        """get_count propaga DatabaseError (lectura crítica)."""
        mock_conn = Mock()
        mock_conn.cursor.side_effect = sqlite3.Error("Error simulado")
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db, pytest.raises(DatabaseError):
            db.get_count()

    def test_get_count_rechaza_tabla_desconocida(self):
        """get_count solo acepta nombres de tabla en la whitelist."""
        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            with pytest.raises(ValueError, match="tabla desconocida"):
                db.get_count("sqlite_master")

    def test_get_count_acepta_todas_las_tablas_conocidas(self):
        """get_count acepta cada tabla del esquema en la whitelist."""
        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            for tabla in ("ofertas", "postulantes", "estados"):
                assert db.get_count(tabla) == 0

    def test_tabla_asignaturas_autorizadas(self):
        """initialize_schema crea la tabla y populate_asignaturas la llena."""
        from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS

        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            db.populate_asignaturas()
            assert db.get_count("asignaturas_autorizadas") == len(ASIGNATURAS_AUTORIZADAS)

            cursor = db.connect().cursor()
            codigos = {
                row[0] for row in cursor.execute("SELECT codigo FROM asignaturas_autorizadas")
            }
            assert "EIN" in codigos, "EIN debe estar autorizada"
            assert "CCD" not in codigos, "CCD no debe estar autorizada"
            assert codigos == set(ASIGNATURAS_AUTORIZADAS)

    def test_populate_asignaturas_es_idempotente(self):
        """Poblar dos veces no duplica: codigo es PRIMARY KEY."""
        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            db.populate_asignaturas()
            db.populate_asignaturas()
            assert db.get_count("asignaturas_autorizadas") == 246

    def test_la_conexion_sigue_abierta_tras_operaciones(self):
        """Los métodos no cierran la conexión: el context manager es el único dueño."""
        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            conn = db.connection
            db.populate_estados()
            db.save_ofertas([{"ige": 1, "estado": "Publicada"}])
            db.get_count()
            assert db.connection is conn, "la conexión no debe reabrirse ni cerrarse por operación"
            assert conn is not None
        assert db.connection is None, "el context manager cierra al salir"

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_get_distrito_count(self, mock_connect):
        """Verifica que get_distrito_count retorne registros por distrito."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.fetchone.return_value = [50]
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            result = db.get_distrito_count("MERLO")
            assert result == 50

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_get_distrito_count_con_error(self, mock_connect):
        """Verifica get_distrito_count con error."""
        mock_conn = Mock()
        mock_conn.cursor.side_effect = sqlite3.Error("Error simulado")
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            result = db.get_distrito_count("MERLO")
            assert result == 0

    def test_save_ofertas_con_columnas_completas(self):
        """Verifica que se usen todas las columnas definidas."""
        with patch("apd_scrap.database.connection.sqlite3.connect") as mock_connect:
            mock_conn = Mock()
            mock_cursor = self._mock_cursor()
            mock_conn.cursor.return_value = mock_cursor
            mock_conn.__enter__ = Mock(return_value=mock_conn)
            mock_conn.__exit__ = Mock(return_value=None)
            mock_connect.return_value = mock_conn

            with DatabaseConnection() as db:
                # Crear oferta con todas las columnas (con valores None, salvo ige:
                # sin ige la oferta no es guardable y se descarta por deduplicación)
                oferta = dict.fromkeys(COLUMNAS)
                oferta["ige"] = 100
                ofertas = [oferta]

                result = db.save_ofertas(ofertas)

                assert result == 1
                mock_cursor.executemany.assert_called()

    def test_save_postulantes_con_lista_vacia(self, db_connection):
        """Verifica que save_postulantes retorne 0 con lista vacía."""
        result = db_connection.save_postulantes([])
        assert result == 0

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_inserta_registros(self, mock_connect):
        """Verifica que save_postulantes inserte registros."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [{"ige": 4067362, "cuil": "20217355827", "designado": "N"}]
            result = db.save_postulantes(postulantes, ige=4067362)
            assert result == 1

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_con_ige(self, mock_connect):
        """Verifica logging con IGE."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [{"ige": 4067362, "cuil": "20217355827", "designado": "N"}]
            result = db.save_postulantes(postulantes, ige=4067362)
            assert result == 1

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_sin_ige(self, mock_connect):
        """Verifica logging sin IGE."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [{"ige": 4067362, "cuil": "20217355827", "designado": "N"}]
            result = db.save_postulantes(postulantes)
            assert result == 1

    def test_save_postulantes_sincroniza_ganador_sqlite_real(self, tmp_path):
        """El UPDATE del ganador se aplica sobre un SQLite real con el esquema real."""
        db_path = tmp_path / "test.db"
        real_conn = sqlite3.connect(db_path)
        real_conn.executescript("""
            CREATE TABLE ofertas (
                ige INTEGER PRIMARY KEY,
                cuil_ganador TEXT,
                nombre_ganador TEXT,
                puntaje_ganador REAL
            );
        """)
        real_conn.execute(CREATE_TABLE_POSTULANTES_SQL)
        real_conn.execute("INSERT INTO ofertas (ige) VALUES (4445751)")
        real_conn.commit()
        with (
            patch("apd_scrap.database.connection.sqlite3.connect", return_value=real_conn),
            DatabaseConnection() as db,
        ):
            postulantes = [
                {
                    "ige": 4445751,
                    "cuil": "20217355827",
                    "nombres": "IZAGUIRRE JORGE",
                    "puntaje": 30.84,
                    "designado": "S",
                    "idpostulacion": 1,
                },
                {
                    "ige": 4445751,
                    "cuil": "27220868414",
                    "puntaje": 25.0,
                    "designado": "N",
                    "idpostulacion": 2,
                },
            ]
            result = db.save_postulantes(postulantes, ige=4445751)
            assert result == 2

        # save_postulantes cierra la conexión en su finally; reabrir para verificar
        real_conn = sqlite3.connect(db_path)
        fila = real_conn.execute(
            "SELECT cuil_ganador, nombre_ganador, puntaje_ganador FROM ofertas WHERE ige=4445751"
        ).fetchone()
        assert fila == ("20217355827", "IZAGUIRRE JORGE", 30.84)
        # La fila de postulantes quedó persistida
        assert real_conn.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 2
        real_conn.close()

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_sincroniza_ganador_en_ofertas(self, mock_connect):
        """Verifica que con designado='S' se actualice el ganador en ofertas."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [
                {"ige": 4445751, "cuil": "27220868414", "designado": "N"},
                {
                    "ige": 4445751,
                    "cuil": "20217355827",
                    "nombres": "IZAGUIRRE JORGE",
                    "puntaje": 30.84,
                    "designado": "S",
                },
            ]
            result = db.save_postulantes(postulantes, ige=4445751)
            assert result == 2

            # La llamada execute() debe ser el UPDATE del ganador
            mock_cursor.execute.assert_called_once()
            args = mock_cursor.execute.call_args
            sql_ejecutado = args[0][0]
            parametros = args[0][1]
            assert "UPDATE ofertas" in sql_ejecutado
            assert "cuil_ganador" in sql_ejecutado
            assert parametros == (
                "20217355827",
                "IZAGUIRRE JORGE",
                30.84,
                4445751,
            )

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_multiples_designados_no_actualiza_ofertas(self, mock_connect):
        """Con más de 1 designado distinto, no se elige ganador y se reporta."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [
                {"ige": 4086798, "cuil": "20300109854", "puntaje": 48.6, "designado": "S"},
                {"ige": 4086798, "cuil": "27266216640", "puntaje": 51.14, "designado": "S"},
            ]
            with patch(
                "apd_scrap.database.repositories.PostulanteRepository.logger",
                new_callable=PropertyMock,
            ) as mock_logger:
                mock_logger.return_value = MagicMock()
                result = db.save_postulantes(postulantes, ige=4086798)

            # Guarda los postulantes pero NO elige ganador automáticamente
            assert result == 2
            # Los inserts van por executemany; no debe haber ningún execute
            # (el UPDATE del ganador no se emite)
            mock_cursor.execute.assert_not_called()
            # Reporta el conflicto con los CUILs en disputa (enmascarados por PII)
            db_logger = mock_logger.return_value
            mensajes = " ".join(str(c.args) for c in db_logger.error.call_args_list)
            assert "20**54" in mensajes and "27**40" in mensajes

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_designados_duplicados_mismo_cuil_actualiza(self, mock_connect):
        """Designados repetidos del MISMO cuil (duplicados de re-corrida) son un solo ganador."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [
                {"ige": 4445751, "cuil": "20217355827", "designado": "S"},
                {"ige": 4445751, "cuil": "20217355827", "designado": "S"},
            ]
            result = db.save_postulantes(postulantes, ige=4445751)
            assert result == 2
            args = mock_cursor.execute.call_args
            assert "UPDATE ofertas" in str(args[0][0])
            assert args[0][1][0] == "20217355827"

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_sin_designado_no_actualiza_ofertas(self, mock_connect):
        """Verifica que sin designado='S' no se toque la tabla ofertas."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [
                {"ige": 4106211, "cuil": "20217355827", "designado": "N"},
                {"ige": 4106211, "cuil": "20238164436", "designado": None},
            ]
            result = db.save_postulantes(postulantes, ige=4106211)
            assert result == 2

            # Solo hubo executemany (INSERT); ningún UPDATE sobre ofertas
            mock_cursor.execute.assert_not_called()

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_con_error_sqlite(self, mock_connect):
        """Verifica manejo de errores SQLite al guardar postulantes."""
        mock_conn = Mock()
        mock_conn.cursor.side_effect = sqlite3.Error("Error simulado")
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [{"ige": 4067362, "cuil": "20217355827", "designado": "N"}]
            with pytest.raises(DatabaseError):
                db.save_postulantes(postulantes)

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_ofertas_error_commit(self, mock_connect):
        """Verifica manejo de error en commit de save_ofertas."""
        mock_conn = Mock()
        mock_cursor = self._mock_cursor()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.commit.side_effect = sqlite3.Error("Error commit")
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            ofertas = [{"ige": 1, "estado": "Publicada"}]
            with pytest.raises(DatabaseError):
                db.save_ofertas(ofertas)

    @patch("apd_scrap.database.connection.sqlite3.connect")
    def test_save_postulantes_error_commit(self, mock_connect):
        """Verifica manejo de error en commit de save_postulantes."""
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.commit.side_effect = sqlite3.Error("Error commit")
        mock_conn.__enter__ = Mock(return_value=mock_conn)
        mock_conn.__exit__ = Mock(return_value=None)
        mock_connect.return_value = mock_conn

        with DatabaseConnection() as db:
            postulantes = [{"ige": 4067362, "cuil": "20217355827", "designado": "N"}]
            with pytest.raises(DatabaseError):
                db.save_postulantes(postulantes)


class TestIndicesRendimiento:
    """Índices de consultas por distrito y vigencia (S1/S2/S4)."""

    def test_initialize_schema_crea_indices_de_rendimiento(self):
        """initialize_schema crea ambos índices de forma idempotente."""
        with DatabaseConnection(":memory:") as db:
            assert db.initialize_schema() is True
            assert db.initialize_schema() is True
            cursor = db.connect().cursor()
            nombres = {
                fila[0]
                for fila in cursor.execute(
                    "SELECT name FROM sqlite_master WHERE type='index'"
                ).fetchall()
            }
            assert "idx_ofertas_distrito" in nombres
            assert "idx_estado_historico_vigente" in nombres

    def test_consulta_por_distrito_usa_indice(self):
        """La consulta con descdistrito como filtro líder usa idx_ofertas_distrito."""
        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            cursor = db.connect().cursor()
            plan = cursor.execute(
                "EXPLAIN QUERY PLAN SELECT ige, estado FROM ofertas WHERE descdistrito = ?",
                ("MERLO",),
            ).fetchall()
            detalle = " ".join(str(fila) for fila in plan)
            assert "idx_ofertas_distrito" in detalle

    def test_consulta_estados_vigentes_usa_indice_parcial(self):
        """La consulta de estados vigentes usa el índice parcial por ige."""
        with DatabaseConnection(":memory:") as db:
            db.initialize_schema()
            cursor = db.connect().cursor()
            plan = cursor.execute(
                "EXPLAIN QUERY PLAN "
                "SELECT ige, estado FROM estado_historico WHERE visto_hasta IS NULL"
            ).fetchall()
            detalle = " ".join(str(fila) for fila in plan)
            assert "idx_estado_historico_vigente" in detalle


class TestClasificacionCambiosEstado:
    """La deteccion de cambios de estado vive en el repositorio (H1).

    El pipeline no escribe SQL de dominio: pide el snapshot de estados
    vigentes y delega la particion congelar/a-revisar en OfertaRepository.
    """

    @staticmethod
    def _repo():
        from apd_scrap.database.connection import DatabaseConnection
        from apd_scrap.database.repositories import OfertaRepository

        db = DatabaseConnection(":memory:")
        db.connect()
        db.initialize_schema()
        return OfertaRepository(db), db

    def test_estados_vigentes_snapshot_inicial(self):
        repo, _ = self._repo()
        repo.save_ofertas(
            [
                {"ige": 1, "estado": "Publicada"},
                {"ige": 2, "estado": "Publicada"},
            ]
        )
        assert repo.estados_vigentes() == {1: "Publicada", 2: "Publicada"}

    def test_estados_vigentes_refleja_cambio_de_estado(self):
        repo, _ = self._repo()
        repo.save_ofertas([{"ige": 1, "estado": "Publicada"}])
        repo.save_ofertas([{"ige": 1, "estado": "Renunciada"}])
        assert repo.estados_vigentes() == {1: "Renunciada"}

    def test_clasificar_congela_solo_con_ganador(self):
        repo, db = self._repo()
        repo.save_ofertas(
            [
                {"ige": 1, "estado": "Publicada", "cuilganador": "20300000001"},
                {"ige": 2, "estado": "Publicada"},
            ]
        )
        congeladas, a_revisar = repo.clasificar_cambios_estado([1, 2], "2026-12-23T00:00:00Z")
        assert congeladas == [1]
        assert a_revisar == [2]
        filas = db.connect().execute("SELECT ige FROM postulantes_congelado").fetchall()
        assert [f[0] for f in filas] == [1]

    def test_clasificar_es_idempotente(self):
        repo, db = self._repo()
        repo.save_ofertas([{"ige": 1, "estado": "Publicada", "cuilganador": "20300000001"}])
        repo.clasificar_cambios_estado([1], "t1")
        repo.clasificar_cambios_estado([1], "t2")
        filas = (
            db.connect().execute("SELECT ige, congelado_en FROM postulantes_congelado").fetchall()
        )
        assert len(filas) == 1
        assert filas[0][1] == "t1"
