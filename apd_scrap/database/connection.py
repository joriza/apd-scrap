"""
Gestión de conexión y operaciones con la base de datos SQLite.

Este módulo proporciona una clase para manejar todas las operaciones
de base de datos, incluyendo inicialización e inserción de ofertas.
"""

import sqlite3
from typing import Any, Optional

from apd_scrap.database.repositories import (
    OfertaRepository,
    PostulanteRepository,
)
from apd_scrap.database.schema import (
    CREATE_TABLE_ASIGNATURAS_SQL,
    CREATE_TABLE_DOCENTES_SQL,
    CREATE_TABLE_ESCUELAS_SQL,
    CREATE_TABLE_ESTADO_HISTORICO_SQL,
    CREATE_TABLE_ESTADOS_SQL,
    CREATE_TABLE_MATERIAS_SQL,
    CREATE_TABLE_NIVELES_SQL,
    CREATE_TABLE_OPERADORES_SQL,
    CREATE_TABLE_POSTULACIONES_SQL,
    CREATE_TABLE_POSTULANTES_SQL,
    CREATE_TABLE_SQL,
    get_asignaturas_values,
    get_create_indexes_sql,
    get_estados_values,
    get_insert_asignaturas_sql,
    get_insert_estados_sql,
)
from apd_scrap.exceptions import DatabaseError, SchemaError
from apd_scrap.utils.logging import LoggerMixin


class DatabaseConnection(LoggerMixin):
    """
    Maneja la conexión y operaciones con la base de datos SQLite.

    Esta clase proporciona una interfaz orientada a objetos para interactuar
    con la base de datos de APD-Scrap. Implementa el protocolo de context
    manager para manejo automático de conexiones y soporta transacciones
    implícitas a través de commits.

    Attributes:
        db_path (str): Ruta al archivo de base de datos SQLite
        connection (Optional[sqlite3.Connection]): Conexión activa o None

    Example:
        >>> # Uso simple
        >>> db = DatabaseConnection("my_database.db")
        >>> db.initialize_schema()
        >>> ofertas = [{'ige': 1, 'estado': 'Publicada'}]
        >>> db.save_ofertas(ofertas)
        >>> db.close()

        >>> # Uso con context manager (recomendado)
        >>> with DatabaseConnection() as db:
        ...     db.initialize_schema()
        ...     ofertas = [{'ige': 1, 'estado': 'Publicada'}]
        ...     registros = db.save_ofertas(ofertas, distrito='MERLO')

        >>> # Consultar datos
        >>> with DatabaseConnection() as db:
        ...     total = db.get_count()
        ...     merlo_count = db.get_distrito_count('MERLO')
    """

    def __init__(self, db_path: str | None = None) -> None:
        """
        Inicializa una nueva conexión a la base de datos.

        Args:
            db_path: Ruta al archivo de base de datos SQLite. Si no existe,
                se creará al ejecutar initialize_schema()
                (default: ``DEFAULT_DB_PATH`` de config, "data/apd.db")

        Example:
            >>> # Usar path por defecto
            >>> db = DatabaseConnection()

            >>> # Usar path personalizado
            >>> db = DatabaseConnection("/path/to/database.db")

            >>> # Base de datos en memoria (útil para tests)
            >>> db = DatabaseConnection(":memory:")
        """
        if db_path is None:
            from apd_scrap.config import DEFAULT_DB_PATH

            db_path = DEFAULT_DB_PATH
        self.db_path: str = db_path
        self.connection: Optional[sqlite3.Connection] = None

    def connect(self) -> sqlite3.Connection:
        """
        Establece una conexión con la base de datos.

        Este método abre una conexión SQLite y la guarda en el atributo
        `connection`. Si ya existe una conexión, la cierra antes de crear
        una nueva.

        Returns:
            sqlite3.Connection: Conexión SQLite activa y abierta

        Raises:
            sqlite3.Error: Si hay un error al abrir la base de datos

        Note:
            Es recomendable usar el context manager (`with statement`) en
            lugar de llamar a connect() y close() manualmente.

        Example:
            >>> db = DatabaseConnection()
            >>> conn = db.connect()
            >>> # Usar conn para operaciones SQL
            >>> db.close()
        """
        """Devuelve la conexión activa, creándola solo si no existe.

        Este método es idempotente: si ya hay una conexión abierta, la
        devuelve sin recrearla. El cierre de la conexión es responsabilidad
        exclusiva de `close()` / del context manager.

        Returns:
            sqlite3.Connection: Conexión SQLite activa y abierta

        Raises:
            sqlite3.Error: Si hay un error al abrir la base de datos

        Note:
            Es recomendable usar el context manager (`with statement`) en
            lugar de llamar a connect() y close() manualmente.

        Example:
            >>> db = DatabaseConnection()
            >>> conn = db.connect()
            >>> assert db.connect() is conn  # idempotente
            >>> db.close()
        """
        if self.connection is not None:
            return self.connection
        if self.db_path not in (":memory:", "") and not self.db_path.startswith("file:"):
            from pathlib import Path

            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.db_path)
        return self.connection

    def close(self) -> None:
        """
        Cierra la conexión con la base de datos.

        Este método cierra la conexión activa si existe y establece
        `self.connection` a None. Es seguro llamarlo múltiples veces
        o cuando no hay conexión activa.

        Example:
            >>> db = DatabaseConnection()
            >>> db.connect()
            >>> db.close()
            >>> db.close()  # Llamada adicional, no hay error
        """
        if self.connection:
            self.connection.close()
            self.connection = None

    def __enter__(self) -> "DatabaseConnection":
        """
        Context manager entry - establece conexión.

        Returns:
            DatabaseConnection: La instancia misma para usar en with block

        Example:
            >>> with DatabaseConnection() as db:
            ...     # db.connection ya está establecida
            ...     db.initialize_schema()
        """
        self.connect()
        return self

    def __exit__(
        self, exc_type: Optional[type], exc_val: Optional[BaseException], exc_tb: Optional[Any]
    ) -> None:
        """
        Context manager exit - cierra conexión.

        Args:
            exc_type: Tipo de excepción si ocurrió
            exc_val: Valor de excepción si ocurrió
            exc_tb: Traceback de excepción si ocurrió

        Note:
            Las excepciones no se suprimen, se propagan normalmente.
        """
        self.close()

    def initialize_schema(self) -> bool:
        """
        Inicializa el esquema de la base de datos si no existe.

        Este método ejecuta la sentencia SQL CREATE TABLE IF NOT EXISTS
        para crear la tabla 'estados' y la tabla 'ofertas' con todas las
        columnas necesarias, y crea los indexes de rendimiento.

        Returns:
            bool: True si el esquema se inicializó correctamente,
                False si hubo un error

        Example:
            >>> db = DatabaseConnection(":memory:")
            >>> success = db.initialize_schema()
            >>> print(f"Esquema inicializado: {success}")
            Esquema inicializado: True
        """
        try:
            conn = self.connect()
            cursor = conn.cursor()
            cursor.execute(CREATE_TABLE_ESTADOS_SQL)
            cursor.execute(CREATE_TABLE_ESTADO_HISTORICO_SQL)
            cursor.execute(CREATE_TABLE_SQL)
            cursor.execute(CREATE_TABLE_POSTULANTES_SQL)
            cursor.execute(CREATE_TABLE_ASIGNATURAS_SQL)
            cursor.execute(CREATE_TABLE_MATERIAS_SQL)
            cursor.execute(CREATE_TABLE_ESCUELAS_SQL)
            cursor.execute(CREATE_TABLE_OPERADORES_SQL)
            cursor.execute(CREATE_TABLE_NIVELES_SQL)
            cursor.execute(CREATE_TABLE_DOCENTES_SQL)
            cursor.execute(CREATE_TABLE_POSTULACIONES_SQL)
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS postulantes_congelado (
                    ige INTEGER PRIMARY KEY,
                    congelado_en TEXT NOT NULL
                );
                """
            )

            # Crear indexes de rendimiento
            for index_sql in get_create_indexes_sql():
                cursor.execute(index_sql)

            conn.commit()
            self.logger.debug("Esquema de base de datos inicializado correctamente")
            return True
        except sqlite3.Error as e:
            self.logger.error(f"Error al inicializar el esquema: {e}")
            raise SchemaError("No se pudo inicializar el esquema de la base de datos") from e

    def populate_estados(self) -> bool:
        """
        Puebla la tabla de estados con los valores válidos.

        Este método inserta todos los estados válidos definidos en
        ESTADOS_VALIDOS en la tabla 'estados'.

        Returns:
            bool: True si los estados se insertaron correctamente,
                False si hubo un error

        Example:
            >>> db = DatabaseConnection(":memory:")
            >>> db.initialize_schema()
            >>> success = db.populate_estados()
            >>> print(f"Estados insertados: {success}")
            Estados insertados: True
        """
        try:
            conn = self.connect()
            cursor = conn.cursor()
            sql = get_insert_estados_sql()
            estados_values = get_estados_values()
            cursor.execute(sql, estados_values)
            conn.commit()
            self.logger.debug(f"Tabla de estados poblada con {len(estados_values)} estados válidos")
            return True
        except sqlite3.Error as e:
            self.logger.error(f"Error al poblar la tabla de estados: {e}")
            raise SchemaError("No se pudo poblar la tabla de estados") from e

    def save_ofertas(self, ofertas: list[dict[str, Any]], distrito: Optional[str] = None) -> int:
        """
        Guarda o actualiza ofertas. Delega en OfertaRepository.

        Args:
            ofertas: Lista de diccionarios con los campos de cada oferta
            distrito: Nombre del distrito (opcional, solo para logging)

        Returns:
            int: Cantidad de registros guardados/actualizados

        Raises:
            apd_scrap.exceptions.DatabaseError: Si falla la escritura
        """
        return OfertaRepository(self).save_ofertas(ofertas, distrito)

    def get_distrito_count(self, distrito: str) -> int:
        """Cuenta ofertas de un distrito. Delega en OfertaRepository."""
        return OfertaRepository(self).get_distrito_count(distrito)

    def save_postulantes(self, postulantes: list[dict[str, Any]], ige: Optional[int] = None) -> int:
        """
        Guarda postulantes de una oferta. Delega en PostulanteRepository.

        Raises:
            apd_scrap.exceptions.DatabaseError: Si falla la escritura
        """
        return PostulanteRepository(self).save_postulantes(postulantes, ige)

    def get_ofertas_paginated(
        self,
        offset: int = 0,
        limit: int = 1000,
        distrito: Optional[str] = None,
        estado: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Ofertas paginadas. Delega en OfertaRepository."""
        repo = OfertaRepository(self)
        return repo.get_ofertas_paginated(
            offset=offset, limit=limit, distrito=distrito, estado=estado
        )

    def get_postulantes_paginated(
        self, ige: int, offset: int = 0, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Postulantes paginados. Delega en PostulanteRepository."""
        return PostulanteRepository(self).get_postulantes_paginated(ige, offset, limit)

    def get_ofertas_by_estado_distrito(self, estado: str, distrito: str) -> list[dict[str, Any]]:
        """Ofertas por estado y distrito. Delega en OfertaRepository."""
        return OfertaRepository(self).get_ofertas_by_estado_distrito(estado, distrito)

    def get_ganador_postulante(self, ige: int) -> Optional[dict[str, Any]]:
        """Ganador de una oferta por IGE. Delega en OfertaRepository."""
        return OfertaRepository(self).get_ganador_postulante(ige)

    # Whitelist de tablas válidas para consultas genéricas (previene inyección
    # en el nombre de tabla, que no puede ir parametrizado en SQLite).
    TABLAS_VALIDAS = ("ofertas", "postulantes", "estados", "asignaturas_autorizadas")

    def populate_asignaturas(self) -> bool:
        """
        Puebla la tabla de asignaturas autorizadas con los códigos definidos.

        La fuente de verdad es ASIGNATURAS_AUTORIZADAS en schema.py; la tabla
        se sincroniza con INSERT OR REPLACE en cada inicialización.

        Returns:
            bool: True si los códigos se insertaron correctamente, False si
                hubo un error

        Example:
            >>> db = DatabaseConnection(":memory:")
            >>> db.initialize_schema()
            >>> success = db.populate_asignaturas()
            >>> print(success)
            True
        """
        try:
            conn = self.connect()
            cursor = conn.cursor()
            sql = get_insert_asignaturas_sql()
            valores = get_asignaturas_values()
            cursor.execute(sql, valores)
            conn.commit()
            self.logger.debug(f"Tabla asignaturas_autorizadas poblada con {len(valores)} códigos")
            return True
        except sqlite3.Error as e:
            self.logger.error(f"Error al poblar asignaturas_autorizadas: {e}")
            raise SchemaError("No se pudo poblar la tabla asignaturas_autorizadas") from e

    def get_count(self, table_name: str = "ofertas") -> int:
        """
        Obtiene el número total de registros en una tabla específica.

        Args:
            table_name: Nombre de la tabla (default: "ofertas")

        Returns:
            int: Número total de registros en la tabla especificada

        Raises:
            DatabaseError: Si falla la consulta a SQLite

        Example:
            >>> with DatabaseConnection() as db:
            ...     total_ofertas = db.get_count("ofertas")
            ...     total_postulantes = db.get_count("postulantes")
        """
        if table_name not in self.TABLAS_VALIDAS:
            raise ValueError(f"tabla desconocida: {table_name!r}")
        try:
            conn = self.connect()
            cursor = conn.cursor()
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            result = cursor.fetchone()
            return result[0] if result else 0
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener conteo de tabla {table_name}: {e}")
            raise DatabaseError(f"Fallo al obtener conteo de tabla {table_name}") from e

    def get_all_ofertas_paginated(
        self, offset: int = 0, limit: Optional[int] = None
    ) -> list[dict[str, Any]]:
        """Todas las ofertas paginadas (exportación). Delega en OfertaRepository."""
        return OfertaRepository(self).get_all_ofertas_paginated(offset, limit)

    def get_all_postulantes_paginated(
        self, offset: int = 0, limit: Optional[int] = None
    ) -> list[dict[str, Any]]:
        """Todos los postulantes paginados (exportación). Delega en PostulanteRepository."""
        return PostulanteRepository(self).get_all_postulantes_paginated(offset, limit)
