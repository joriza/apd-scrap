"""
Repositorios de consultas y escrituras para APD-Scrap.

Separa la lógica de acceso a datos (ofertas y postulantes) del ciclo de
vida de la conexión, que vive en DatabaseConnection.
"""

import sqlite3
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from typing import Any, Optional, Protocol

from apd_scrap.database.canonical import (
    canonical_descripcion,
    canonical_key,
    canonical_texto,
)
from apd_scrap.database.schema import (
    COLUMNAS,
    COLUMNAS_POSTULANTES,
    CREATE_TABLE_DOCENTES_SQL,
    CREATE_TABLE_ESCUELAS_SQL,
    CREATE_TABLE_MATERIAS_SQL,
    CREATE_TABLE_NIVELES_SQL,
    CREATE_TABLE_OPERADORES_SQL,
    CREATE_TABLE_POSTULACIONES_SQL,
    get_insert_postulantes_sql,
    get_insert_sql,
)
from apd_scrap.exceptions import DatabaseError
from apd_scrap.utils.logging import LoggerMixin
from apd_scrap.utils.validators import mask_cuil


class DatabaseLike(Protocol):
    """Contrato mínimo que un repositorio necesita de su conexión."""

    def connect(self) -> sqlite3.Connection:
        """Devuelve la conexión SQLite activa."""
        ...


def _ejecutar_con_fallback_ddl(
    cursor: sqlite3.Cursor, ddls: Iterable[str], operacion: Callable[[], None]
) -> None:
    """Ejecuta una escritura y reintenta una vez creando DDL si falta una tabla."""
    for intento in range(2):
        try:
            operacion()
            return
        except sqlite3.OperationalError as e:
            if intento == 0 and "no such table" in str(e):
                for ddl in ddls:
                    cursor.execute(ddl)
                continue
            raise


class OfertaRepository(LoggerMixin):
    """Acceso a datos de la tabla de ofertas."""

    def __init__(self, db: DatabaseLike) -> None:
        self.db = db

    def save_ofertas(self, ofertas: list[dict[str, Any]], distrito: Optional[str] = None) -> int:
        """
        Guarda o actualiza una lista de ofertas en la base de datos.

        Este método inserta o actualiza ofertas en la tabla 'ofertas'
        usando INSERT OR REPLACE con batch insert para mejor rendimiento.

        Args:
            ofertas: Lista de diccionarios donde cada diccionario
                representa una oferta con sus campos como claves
            distrito: Nombre del distrito (opcional, solo para logging)

        Returns:
            int: Número de registros guardados/actualizados. Retorna 0
                si la lista está vacía o hubo un error

        Example:
            >>> ofertas = [
            ...     {'ige': 1, 'estado': 'Publicada', 'cargo': 'Profesor'},
            ...     {'ige': 2, 'estado': 'Desierta', 'cargo': 'Ayudante'}
            ... ]
            >>> with DatabaseConnection() as db:
            ...     db.initialize_schema()
            ...     registros = db.save_ofertas(ofertas, distrito='MERLO')
            ...     print(f"Guardados: {registros}")
            Guardados: 2
        """
        if not ofertas:
            self.logger.warning("No hay ofertas para guardar en la base de datos.")
            return 0

        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            sql = get_insert_sql()

            # Capturar estados vigentes ANTES del replace (para el historial)
            # Estados previos: por distrito (parametrizado) o por ige individual
            if distrito:
                estados_previos = dict(
                    cursor.execute(
                        "SELECT ige, estado FROM ofertas WHERE descdistrito=?", (distrito,)
                    )
                )
            else:
                estados_previos = {
                    oferta.get("ige"): cursor.execute(
                        "SELECT estado FROM ofertas WHERE ige=?", (oferta.get("ige"),)
                    ).fetchone()[0]
                    if cursor.execute(
                        "SELECT 1 FROM ofertas WHERE ige=?", (oferta.get("ige"),)
                    ).fetchone()
                    else None
                    for oferta in ofertas
                    if oferta.get("ige") is not None
                }

            # Deduplicar por ige conservando la ÚLTIMA aparición: la API puede
            # devolver el mismo ige varias veces con estados distintos (324
            # duplicados verificados 2026-12-21). El documento más reciente es
            # el válido; procesar intermedios choca con la PK del historial.
            vistos: dict[Any, int] = {}
            for idx, oferta in enumerate(ofertas):
                ige_doc = oferta.get("ige")
                if ige_doc is not None:
                    vistos[ige_doc] = idx
            if len(vistos) != len(ofertas):
                self.logger.warning(
                    "Respuesta con %d documentos duplicados (de %d); se conserva el último por ige",
                    len(ofertas) - len(vistos),
                    len(ofertas),
                )
                ofertas = [ofertas[i] for i in sorted(vistos.values())]

            # Usar executemany para batch insert (más eficiente)
            values_list = [tuple(oferta.get(col) for col in COLUMNAS) for oferta in ofertas]
            cursor.executemany(sql, values_list)

            # Sincronizar ganador desde el encabezado: la API trae cuilganador
            # /nombreganador/puntajeganador en los encabezados de ofertas
            # cerradas (verificado 2026-12-21 con IGE 4282803). Solo completa
            # filas SIN ganador: nunca pisa el ganador ya registrado por la
            # sincronización vía postulantes (designado='S').
            for oferta in ofertas:
                cuil_api = oferta.get("cuilganador")
                if not cuil_api:
                    continue
                ige_doc = oferta.get("ige")
                if ige_doc is None:
                    continue
                fila = cursor.execute(
                    "SELECT cuil_ganador, nombre_ganador FROM ofertas WHERE ige=?", (ige_doc,)
                ).fetchone()
                if fila and fila[0]:
                    # Ya tiene ganador registrado: no se pisa el cuil. Pero si
                    # el nombre está dañado por el histórico U+FFFD (ingestas
                    # previas al fix cp1252) o vacío, y la API trae uno limpio,
                    # se repara solo el nombre/puntaje (2026-12-22).
                    nombre_api = (oferta.get("nombreganador") or "").strip() or None
                    nombre_actual = fila[1] or ""
                    if nombre_api and (not nombre_actual or "\ufffd" in nombre_actual):
                        cursor.execute(
                            "UPDATE ofertas SET nombre_ganador=?, puntaje_ganador=? WHERE ige=?",
                            (nombre_api, oferta.get("puntajeganador"), ige_doc),
                        )
                    continue
                cursor.execute(
                    "UPDATE ofertas SET cuil_ganador=?, nombre_ganador=?, puntaje_ganador=? "
                    "WHERE ige=?",
                    (
                        str(cuil_api).strip(),
                        (oferta.get("nombreganador") or "").strip() or None,
                        oferta.get("puntajeganador"),
                        ige_doc,
                    ),
                )
                self.logger.info(
                    "IGE %s: ganador sincronizado desde encabezado (cuil %s).",
                    ige_doc,
                    mask_cuil(str(cuil_api)),
                )

            # Historial de estados: cerrar intervalo anterior y abrir el nuevo
            # si el estado cambió (o es la primera vez que se ve la oferta).
            ahora = datetime.now(timezone.utc).isoformat()
            for oferta in ofertas:
                ige = oferta.get("ige")
                estado = oferta.get("estado")
                if ige is None or not estado:
                    continue
                vigente = cursor.execute(
                    "SELECT estado FROM estado_historico WHERE ige=? AND visto_hasta IS NULL",
                    (ige,),
                ).fetchone()
                if vigente and vigente[0] == estado:
                    continue  # mismo estado: el intervalo sigue abierto
                if vigente:
                    cursor.execute(
                        "UPDATE estado_historico SET visto_hasta=? "
                        "WHERE ige=? AND visto_hasta IS NULL",
                        (ahora, ige),
                    )
                elif ige in estados_previos:
                    # había un estado previo que nunca se registró (pre-historico):
                    # se reconstruye el intervalo anterior SOLO si difiere del
                    # actual; si es el mismo estado, la oferta estuvo ahí todo
                    # el tiempo y solo corresponde abrir la fila vigente (la
                    # reconstrucción cerrada usaría la misma PK y colisionaría).
                    anterior = estados_previos[ige]
                    if anterior and anterior != estado:
                        cursor.execute(
                            "INSERT INTO estado_historico (ige, estado, visto_desde, visto_hasta) "
                            "VALUES (?,?,?,?)",
                            (ige, anterior, ahora, ahora),
                        )
                cursor.execute(
                    "INSERT INTO estado_historico (ige, estado, visto_desde, visto_hasta) "
                    "VALUES (?,?,?,NULL)",
                    (ige, estado, ahora),
                )

            # Fase 1: escritura dual de catálogos canónicos (materias,
            # escuelas, operadores, niveles). Aditivo e idempotente: `ofertas`
            # conserva sus columnas y valores originales.
            self._guardar_catalogos(cursor, ofertas)

            conn.commit()

            if distrito:
                self.logger.info(
                    f"Distrito {distrito}: {len(ofertas)} registros guardados/actualizados en BD."
                )
            else:
                self.logger.info(
                    f"Guardados/actualizados {len(ofertas)} registros en la base de datos."
                )

            return len(ofertas)

        except sqlite3.Error as e:
            self.logger.error(f"Error al interactuar con la base de datos: {e}")
            raise DatabaseError("Fallo al guardar ofertas en la base de datos") from e

    def _guardar_catalogos(self, cursor: sqlite3.Cursor, ofertas: list[dict[str, Any]]) -> None:
        """Escritura dual de catálogos normalizados (Fase 1, no destructiva).

        Resuelve claves canónicas desde las columnas actuales de `ofertas` y
        hace upsert en `materias`, `escuelas`, `operadores` y `niveles`.
        Claves vacías/NULL se omiten. Descripciones: se conserva la primera
        limpia; una descripción rota (U+FFFD) se reemplaza si llega una limpia.
        """
        materias: dict[str, list[object]] = {}
        escuelas: dict[str, tuple[object, object]] = {}
        operadores: set[str] = set()
        niveles: dict[str, list[object]] = {}
        for oferta in ofertas:
            cod = canonical_key(oferta.get("areaincumbencia"))
            if cod:
                materias.setdefault(cod, []).append(
                    oferta.get("descripcioncargo") or oferta.get("descripcionarea")
                )
            cue = canonical_key(oferta.get("escuela"))
            if cue and cue not in escuelas:
                escuelas[cue] = (
                    canonical_texto(oferta.get("domiciliodesempeno")) or None,
                    canonical_texto(oferta.get("descdistrito")) or None,
                )
            cuil = canonical_texto(oferta.get("cuilautor"))
            if cuil:
                operadores.add(cuil)
            niv = canonical_key(oferta.get("nivelmodalidad"))
            if niv:
                niveles.setdefault(niv, []).append(oferta.get("descnivelmodalidad"))

        ddls_catalogo = (
            CREATE_TABLE_MATERIAS_SQL,
            CREATE_TABLE_ESCUELAS_SQL,
            CREATE_TABLE_OPERADORES_SQL,
            CREATE_TABLE_NIVELES_SQL,
        )

        def _upsert_catalogos() -> None:
            cursor.executemany(
                """INSERT INTO materias (codigo, descripcion_canonica) VALUES (?, ?)
                   ON CONFLICT(codigo) DO UPDATE SET descripcion_canonica =
                     CASE WHEN (materias.descripcion_canonica IS NULL
                                OR materias.descripcion_canonica = ''
                                OR instr(materias.descripcion_canonica, char(65533)) > 0)
                               AND excluded.descripcion_canonica IS NOT NULL
                               AND excluded.descripcion_canonica != ''
                          THEN excluded.descripcion_canonica
                          ELSE materias.descripcion_canonica END""",
                [(c, canonical_descripcion(vs)) for c, vs in materias.items()],
            )
            cursor.executemany(
                """INSERT INTO escuelas (cue, domicilio_canonico, distrito) VALUES (?, ?, ?)
                   ON CONFLICT(cue) DO UPDATE SET
                     domicilio_canonico = CASE
                       WHEN (escuelas.domicilio_canonico IS NULL
                             OR escuelas.domicilio_canonico = '')
                            AND excluded.domicilio_canonico IS NOT NULL
                         THEN excluded.domicilio_canonico
                       ELSE escuelas.domicilio_canonico END,
                     distrito = CASE
                       WHEN (escuelas.distrito IS NULL OR escuelas.distrito = '')
                            AND excluded.distrito IS NOT NULL
                         THEN excluded.distrito
                       ELSE escuelas.distrito END""",
                [(cue, dom, dist) for cue, (dom, dist) in escuelas.items()],
            )
            cursor.executemany(
                "INSERT OR IGNORE INTO operadores (cuil) VALUES (?)",
                [(cuil,) for cuil in sorted(operadores)],
            )
            cursor.executemany(
                """INSERT INTO niveles (codigo, descripcion_canonica) VALUES (?, ?)
                   ON CONFLICT(codigo) DO UPDATE SET descripcion_canonica =
                     CASE WHEN (niveles.descripcion_canonica IS NULL
                                OR niveles.descripcion_canonica = ''
                                OR instr(niveles.descripcion_canonica, char(65533)) > 0)
                               AND excluded.descripcion_canonica IS NOT NULL
                               AND excluded.descripcion_canonica != ''
                          THEN excluded.descripcion_canonica
                          ELSE niveles.descripcion_canonica END""",
                [(n, canonical_descripcion(vs)) for n, vs in niveles.items()],
            )

        _ejecutar_con_fallback_ddl(cursor, ddls_catalogo, _upsert_catalogos)

    def max_ige(self) -> int:
        """Máximo `ige` guardado en ofertas (0 si no hay filas)."""
        try:
            fila = self.db.connect().execute("SELECT MAX(ige) FROM ofertas").fetchone()
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener el máximo ige: {e}")
            raise DatabaseError("Fallo al obtener el máximo ige de ofertas") from e
        return int(fila[0]) if fila and fila[0] is not None else 0

    def get_distrito_count(self, distrito: str) -> int:
        """
        Obtiene el número de registros por distrito.

        Args:
            distrito: Nombre del distrito (se convierte a mayúsculas)

        Returns:
            int: Número de registros para el distrito especificado.
                Retorna 0 si hay un error o no hay registros.

        Example:
            >>> with DatabaseConnection() as db:
            ...     merlo_count = db.get_distrito_count('merlo')
            ...     print(f"Registros de Merlo: {merlo_count}")
        """
        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COUNT(*) FROM ofertas WHERE descdistrito = ?", (distrito.upper(),)
            )
            result = cursor.fetchone()
            return result[0] if result else 0
        except sqlite3.Error:
            # Best-effort: las lecturas de conveniencia conservan el centinela.
            self.logger.error(f"Error al obtener conteo de registros para distrito {distrito}")
            return 0

    def get_ofertas_paginated(
        self,
        offset: int = 0,
        limit: int = 1000,
        distrito: Optional[str] = None,
        estado: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Obtiene ofertas de forma paginada.

        Este método permite obtener grandes cantidades de registros
        en lotes paginados, reduciendo el uso de memoria.

        Args:
            offset: Número de registros a saltar (default: 0)
            limit: Número máximo de registros a retornar (default: 1000)
            distrito: Filtrar por distrito (opcional)
            estado: Filtrar por estado (opcional)

        Returns:
            list[dict[str, Any]]: Lista de ofertas

        Example:
            >>> with DatabaseConnection() as db:
            ...     db.initialize_schema()
            ...     # Obtener primeros 1000 registros
            ...     batch1 = db.get_ofertas_paginated(0, 1000)
            ...     # Obtener siguientes 1000 registros
            ...     batch2 = db.get_ofertas_paginated(1000, 1000)
        """
        try:
            conn = self.db.connect()
            cursor = conn.cursor()

            # Construir query base
            where_clauses = []
            params: list[Any] = []

            if distrito:
                where_clauses.append("descdistrito = ?")
                params.append(distrito.upper())

            if estado:
                where_clauses.append("estado = ?")
                params.append(estado)

            where_sql = "".join([f" WHERE {clause}" for clause in where_clauses])
            params.extend([limit, offset])

            sql = f"SELECT ige, estado, cargo, escuela, descdistrito, iniciooferta, cupof FROM ofertas{where_sql} ORDER BY ige LIMIT ? OFFSET ?"

            cursor.execute(sql, params)
            rows = cursor.fetchall()

            # Convertir a lista de diccionarios
            column_names = [description[0] for description in cursor.description]
            results = [dict(zip(column_names, row)) for row in rows]

            self.logger.debug(
                f"Obtenidos {len(results)} registros (offset={offset}, limit={limit})"
            )
            return results

        except sqlite3.Error as e:
            # Best-effort: las lecturas de conveniencia conservan el centinela.
            self.logger.error(f"Error al obtener ofertas paginadas: {e}")
            return []

    def get_ofertas_by_estado_distrito(
        self, estado: str, distrito: Optional[str] = None
    ) -> list[dict[str, Any]]:
        """
        Obtiene ofertas filtradas por estado y opcionalmente por distrito.

        Usa el índice idx_ofertas_estado_distrito para mejor rendimiento.

        Args:
            estado: Estado a filtrar (ej: 'Publicada', 'DESIGNADA')
            distrito: Filtrar por distrito (opcional)

        Returns:
            list[dict[str, Any]]: Lista de ofertas

        Example:
            >>> with DatabaseConnection() as db:
            ...     db.initialize_schema()
            ...     publicadas = db.get_ofertas_by_estado_distrito('Publicada')
            ...     designadas_merlo = db.get_ofertas_by_estado_distrito('DESIGNADA', 'MERLO')
        """
        try:
            conn = self.db.connect()
            cursor = conn.cursor()

            if distrito:
                sql = "SELECT ige, estado, cargo, escuela, descdistrito, iniciooferta, cupof FROM ofertas WHERE estado = ? AND descdistrito = ?"
                cursor.execute(sql, (estado, distrito.upper()))
            else:
                sql = "SELECT ige, estado, cargo, escuela, descdistrito, iniciooferta, cupof FROM ofertas WHERE estado = ?"
                cursor.execute(sql, (estado,))

            rows = cursor.fetchall()

            # Convertir a lista de diccionarios
            column_names = [description[0] for description in cursor.description]
            results = [dict(zip(column_names, row)) for row in rows]

            self.logger.debug(
                f"Obtenidos {len(results)} ofertas con estado '{estado}'"
                + (f" y distrito '{distrito}'" if distrito else "")
            )
            return results

        except sqlite3.Error as e:
            # Best-effort: las lecturas de conveniencia conservan el centinela.
            self.logger.error(f"Error al obtener ofertas por estado/distrito: {e}")
            return []

    def get_conteo_postulantes(self, ige: int) -> tuple[int, int]:
        """Devuelve (total_postulantes, designados) para una oferta.

        Raises:
            DatabaseError: Si falla la consulta a SQLite.
        """
        try:
            fila = (
                self.db.connect()
                .execute(
                    "SELECT count(*), coalesce(sum(designado='S'), 0) FROM postulantes WHERE ige=?",
                    (ige,),
                )
                .fetchone()
            )
        except sqlite3.Error as e:
            self.logger.error(f"Error al contar postulantes de ige {ige}: {e}")
            raise DatabaseError(f"Fallo al contar postulantes de ige {ige}") from e
        if not fila:
            return 0, 0
        return int(fila[0] or 0), int(fila[1] or 0)

    def get_ofertas_con_conteo_postulantes(
        self, distrito: Optional[str] = None
    ) -> list[tuple[int, str, int, int]]:
        """Ofertas con su conteo de postulantes y designados en una sola consulta.

        Devuelve filas ``(ige, estado, n_postulantes, n_designados)``. Con
        ``distrito`` filtra en SQL por ``descdistrito``.

        Raises:
            DatabaseError: Si falla la consulta a SQLite.
        """
        try:
            con = self.db.connect()
            if distrito:
                filas = con.execute(
                    "SELECT o.ige, COALESCE(o.estado, ''), "
                    "COALESCE(p.n_postulantes, 0), COALESCE(p.n_designados, 0) "
                    "FROM ofertas o LEFT JOIN ("
                    "SELECT ige, COUNT(*) AS n_postulantes, "
                    "SUM(CASE WHEN designado='S' THEN 1 ELSE 0 END) AS n_designados "
                    "FROM postulantes GROUP BY ige"
                    ") p ON p.ige = o.ige WHERE o.descdistrito=?",
                    (distrito,),
                ).fetchall()
            else:
                filas = con.execute(
                    "SELECT o.ige, COALESCE(o.estado, ''), "
                    "COALESCE(p.n_postulantes, 0), COALESCE(p.n_designados, 0) "
                    "FROM ofertas o LEFT JOIN ("
                    "SELECT ige, COUNT(*) AS n_postulantes, "
                    "SUM(CASE WHEN designado='S' THEN 1 ELSE 0 END) AS n_designados "
                    "FROM postulantes GROUP BY ige"
                    ") p ON p.ige = o.ige"
                ).fetchall()
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener ofertas para validación: {e}")
            raise DatabaseError("Fallo al obtener ofertas para validación") from e
        return [
            (int(ige), str(estado or ""), int(n or 0), int(d or 0)) for ige, estado, n, d in filas
        ]

    def get_ganador_postulante(self, ige: int) -> Optional[dict[str, Any]]:
        """
        Obtiene el postulante designado de una oferta.

        Args:
            ige: IGE de la oferta

        Returns:
            Optional[dict[str, Any]]: Postulante designado o None si no existe

        Example:
            >>> with DatabaseConnection() as db:
            ...     ganador = db.get_ganador_postulante(4067362)
            ...     if ganador:
            ...         print(f"Ganador: {ganador['nombres']}")
        """
        try:
            conn = self.db.connect()
            cursor = conn.cursor()

            sql = "SELECT ige, cuil, puntaje, designado, nombres, telefono, email FROM postulantes WHERE ige = ? AND designado = 'S'"
            cursor.execute(sql, (ige,))
            row = cursor.fetchone()

            if row:
                column_names = [description[0] for description in cursor.description]
                result = dict(zip(column_names, row))
                self.logger.debug(f"Ganador encontrado para IGE {ige}")
                return result
            else:
                self.logger.debug(f"No hay ganador para IGE {ige}")
                return None

        except sqlite3.Error as e:
            # Best-effort: las lecturas de conveniencia conservan el centinela.
            self.logger.error(f"Error al obtener ganador para IGE {ige}: {e}")
            return None

    # Métodos para exportación a Excel

    def get_all_ofertas_paginated(
        self, offset: int = 0, limit: Optional[int] = None
    ) -> list[dict[str, Any]]:
        """
        Obtiene todas las ofertas con paginación para exportación.

        Args:
            offset: Número de registros a saltar (default: 0)
            limit: Límite de registros (None para todos)

        Returns:
            list[dict[str, Any]]: Lista de ofertas

        Example:
            >>> with DatabaseConnection() as db:
            ...     # Obtener primeros 10000 registros
            ...     batch = db.get_all_ofertas_paginated(0, 10000)
        """
        if limit is None:
            # Obtener todos los registros sin límite - solo columnes necesarias para exportación
            sql = "SELECT ige, estado, cargo, escuela, descdistrito, iniciooferta, cupof, descripcionarea, descripcioncargo FROM ofertas ORDER BY ige"
        else:
            sql = "SELECT ige, estado, cargo, escuela, descdistrito, iniciooferta, cupof, descripcionarea, descripcioncargo FROM ofertas ORDER BY ige LIMIT ? OFFSET ?"

        try:
            conn = self.db.connect()
            cursor = conn.cursor()

            if limit is None:
                cursor.execute(sql)
            else:
                cursor.execute(sql, (limit, offset))

            rows = cursor.fetchall()

            # Convertir a lista de diccionarios
            column_names = [description[0] for description in cursor.description]
            results = [dict(zip(column_names, row)) for row in rows]

            self.logger.debug(f"Obtenidos {len(results)} ofertas para exportación")
            return results

        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener ofertas para exportación: {e}")
            raise DatabaseError("Fallo al obtener todas las ofertas") from e

    def estados_vigentes(self) -> dict[int, str]:
        """Snapshot ige -> estado vigente (visto_hasta IS NULL).

        Base para detectar cambios de estado entre corridas: el pipeline
        lo consulta antes de guardar y compara con los docs entrantes.
        """
        try:
            filas = (
                self.db.connect()
                .execute("SELECT ige, estado FROM estado_historico WHERE visto_hasta IS NULL")
                .fetchall()
            )
            return {int(ige): estado for ige, estado in filas}
        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener estados vigentes: {e}")
            raise DatabaseError("Fallo al obtener estados vigentes") from e

    def clasificar_cambios_estado(
        self, iges: Iterable[int], congelado_en: str
    ) -> tuple[list[int], list[int]]:
        """Particiona IGEs con cambio de estado en (congeladas, a_revisar).

        Una oferta que cambió de estado y ya tiene designado tiene su
        lista de postulantes completa: se congela (INSERT OR IGNORE en
        postulantes_congelado, idempotente). Las demás quedan a revisar.

        Args:
            iges: IGEs cuyo estado cambió en esta corrida
            congelado_en: Timestamp ISO de la corrida (columna congelado_en)

        Returns:
            tuple: (iges congeladas, iges a revisar postulantes), ambos
                ordenados y sin duplicados
        """
        congeladas: list[int] = []
        a_revisar: list[int] = []
        try:
            conn = self.db.connect()
            for ige in sorted({int(i) for i in iges}):
                fila = conn.execute(
                    "SELECT cuil_ganador FROM ofertas WHERE ige = ?", (ige,)
                ).fetchone()
                if fila and fila[0]:
                    conn.execute(
                        "INSERT OR IGNORE INTO postulantes_congelado "
                        "(ige, congelado_en) VALUES (?, ?)",
                        (ige, congelado_en),
                    )
                    congeladas.append(ige)
                else:
                    a_revisar.append(ige)
        except sqlite3.Error as e:
            self.logger.error(f"Error al clasificar cambios de estado: {e}")
            raise DatabaseError(f"Clasificación de cambios de estado falló: {e}") from e
        return congeladas, a_revisar


class PostulanteRepository(LoggerMixin):
    """Acceso a datos de la tabla de postulantes."""

    def __init__(self, db: DatabaseLike) -> None:
        self.db = db

    def save_postulantes(
        self,
        postulantes: list[dict[str, Any]],
        ige: Optional[int] = None,
    ) -> int:
        """
        Guarda o actualiza postulantes en la base de datos.

        Este metodo hace UPSERT en la tabla 'postulantes' por la PK
        (ige, cuil) con batch insert para mejor rendimiento. En altas nuevas
        no se escribe 'cuilautor' (queda NULL); en filas existentes se
        conserva su valor historico porque la columna queda fuera del SET.
        Adicionalmente, si algun postulante trae designado='S', se
        sincroniza el ganador en la fila correspondiente de 'ofertas'
        (cuil_ganador, nombre_ganador, puntaje_ganador).

        Salvaguarda: si hay más de un designado con CUIL distinto en la
        misma oferta, NO se elige ganador automáticamente. Se registra un
        error con los CUILs en disputa para deduplicar manualmente y el
        ganador previo de la oferta queda intacto. Designados repetidos
        del mismo CUIL (duplicados de re-corrida) son un único ganador.

        Args:
            postulantes: Lista de diccionarios donde cada diccionario
                representa un postulante con sus campos como claves
            ige: IGE de la oferta asociada (opcional, solo para logging)

        Returns:
            int: Numero de registros guardados/reemplazados. Retorna 0
                si la lista esta vacia o hubo un error

        Example:
            >>> postulantes = [
            ...     {'ige': 4067362, 'cuil': '20217355827', 'designado': 'N', ...},
            ...     {'ige': 4067362, 'cuil': '20217355828', 'designado': 'S', ...}
            ... ]
            >>> with DatabaseConnection() as db:
            ...     db.initialize_schema()
            ...     registros = db.save_postulantes(postulantes, ige=4067362)
            ...     print(f"Guardados: {registros}")
            Guardados: 2
        """
        if not postulantes:
            self.logger.debug("No hay postulantes para guardar en la base de datos.")
            return 0

        try:
            conn = self.db.connect()
            cursor = conn.cursor()
            sql = get_insert_postulantes_sql()

            # Usar executemany para batch insert (más eficiente). Si un doc
            # omite 'ige', se completa con el ige del parámetro: la columna es
            # NOT NULL y el postulante pertenece a la oferta consultada.
            values_list = []
            for postulante in postulantes:
                fila = dict(postulante)
                if fila.get("ige") is None and ige is not None:
                    fila["ige"] = ige
                values_list.append(tuple(fila.get(col) for col in COLUMNAS_POSTULANTES))
            cursor.executemany(sql, values_list)

            # Fase 2: escritura dual docentes (persona por cuil) y
            # postulaciones (por idpostulacion). `postulantes` sigue siendo
            # la tabla de respaldo/contrato; esto es aditivo.
            self._guardar_docentes_y_postulaciones(cursor, postulantes, ige)

            # Sincronizar ganador: el origen expone cuil_ganador en el endpoint
            # de encabezados casi siempre en NULL; el ganador real es el
            # postulante con designado='S' en el endpoint de postulantes.
            # El ige del parámetro tiene prioridad: algunos payloads omiten
            # el campo 'ige' en los docs y la sincronización no debe perderse
            # (hallazgo R3-005, verificado 2026-12-21 con el IGE 4443879).
            ganador_ige = (
                ige
                if ige is not None
                else next(
                    (doc.get("ige") for doc in postulantes if doc.get("ige") is not None),
                    None,
                )
            )
            ganadores = [
                doc for doc in postulantes if str(doc.get("designado") or "").strip().upper() == "S"
            ]
            cuils_ganadores = {str(g.get("cuil") or "").strip() for g in ganadores if g.get("cuil")}
            if len(cuils_ganadores) > 1:
                # Más de un designado distinto: el origen reporta ganadores en
                # conflicto (posibles filas duplicadas o más de un cupo). No se
                # elige ganador automáticamente: se reporta para deduplicar
                # manualmente y el ganador anterior queda intacto.
                cuils_enmascarados = ", ".join(sorted(mask_cuil(c) for c in cuils_ganadores))
                self.logger.error(
                    f"IGE {ganador_ige}: {len(cuils_ganadores)} designados distintos "
                    f"({cuils_enmascarados}). NO se sincroniza ganador "
                    "automáticamente: deduplicar manualmente la oferta."
                )
            elif ganadores and ganador_ige:
                ganador = ganadores[0]
                cursor.execute(
                    """
                    UPDATE ofertas
                    SET cuil_ganador = ?,
                        nombre_ganador = ?,
                        puntaje_ganador = ?
                    WHERE ige = ?
                    """,
                    (
                        ganador.get("cuil"),
                        ganador.get("nombres"),
                        ganador.get("puntaje"),
                        ganador_ige,
                    ),
                )
                cuil_masked = mask_cuil(str(ganador.get("cuil") or ""))
                self.logger.info(f"IGE {ganador_ige}: ganador sincronizado (cuil {cuil_masked}).")

            conn.commit()

            if ige:
                self.logger.info(
                    f"IGE {ige}: {len(postulantes)} postulantes guardados/reemplazados en BD."
                )
            else:
                self.logger.info(
                    f"Guardados/reemplazados {len(postulantes)} postulantes en la base de datos."
                )

            return len(postulantes)

        except sqlite3.Error as e:
            self.logger.error(f"Error al guardar postulantes en la base de datos: {e}")
            raise DatabaseError("Fallo al guardar postulantes en la base de datos") from e

    def _guardar_docentes_y_postulaciones(
        self,
        cursor: sqlite3.Cursor,
        postulantes: list[dict[str, Any]],
        ige: Optional[int] = None,
    ) -> None:
        """Escritura dual de la Fase 2 (no destructiva, sin cambiar contratos).

        - `docentes`: un registro por cuil con datos de persona y situación;
          un valor NULL/vacío entrante no pisa el dato bueno existente.
        - `postulaciones`: una fila por idpostulacion (PK); filas sin
          idpostulacion se omiten aquí (quedan en `postulantes`).
        """
        ahora = datetime.now(timezone.utc).isoformat()
        filas_docentes: dict[str, tuple[Any, ...]] = {}
        filas_postulaciones: list[tuple[Any, ...]] = []
        for doc in postulantes:
            fila = dict(doc)
            if fila.get("ige") is None and ige is not None:
                fila["ige"] = ige
            cuil = str(fila.get("cuil") or "").strip()
            if cuil:
                filas_docentes[cuil] = (
                    cuil,
                    fila.get("nombres"),
                    fila.get("telefono"),
                    fila.get("email"),
                    fila.get("fechanacimiento"),
                    fila.get("tienehojaruta"),
                    fila.get("TieneCargoTitular", fila.get("tiene_cargo_titular")),
                    fila.get("pun_titu"),
                    fila.get("pun_res"),
                    fila.get("recalificadoart"),
                    ahora,
                )
            id_post = fila.get("idpostulacion")
            if id_post is not None and fila.get("ige") is not None:
                filas_postulaciones.append(
                    (
                        id_post,
                        fila.get("ige"),
                        cuil or None,
                        fila.get("designado"),
                        fila.get("puntaje"),
                        fila.get("prioridad"),
                        fila.get("estadopostulacion"),
                        fila.get("listadoorigen"),
                        fila.get("cupof"),
                    )
                )

        def _upsert_docentes_y_postulaciones() -> None:
            cursor.executemany(
                """INSERT INTO docentes (
                       cuil, nombres, telefono, email, fechanacimiento,
                       tienehojaruta, tiene_cargo_titular, pun_titu, pun_res,
                       recalificadoart, actualizado_en
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(cuil) DO UPDATE SET
                     nombres = COALESCE(NULLIF(excluded.nombres, ''), docentes.nombres),
                     telefono = COALESCE(NULLIF(excluded.telefono, ''), docentes.telefono),
                     email = COALESCE(NULLIF(excluded.email, ''), docentes.email),
                     fechanacimiento = COALESCE(
                       NULLIF(excluded.fechanacimiento, ''), docentes.fechanacimiento),
                     tienehojaruta = COALESCE(
                       NULLIF(excluded.tienehojaruta, ''), docentes.tienehojaruta),
                     tiene_cargo_titular = COALESCE(
                       NULLIF(excluded.tiene_cargo_titular, ''), docentes.tiene_cargo_titular),
                     pun_titu = COALESCE(excluded.pun_titu, docentes.pun_titu),
                     pun_res = COALESCE(excluded.pun_res, docentes.pun_res),
                     recalificadoart = COALESCE(
                       NULLIF(excluded.recalificadoart, ''), docentes.recalificadoart),
                     actualizado_en = excluded.actualizado_en""",
                list(filas_docentes.values()),
            )
            cursor.executemany(
                """INSERT INTO postulaciones (
                       idpostulacion, ige, cuil, designado, puntaje, prioridad,
                       estadopostulacion, listadoorigen, cupof
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(idpostulacion) DO UPDATE SET
                     ige = excluded.ige,
                     cuil = COALESCE(excluded.cuil, postulaciones.cuil),
                     designado = COALESCE(excluded.designado, postulaciones.designado),
                     puntaje = COALESCE(excluded.puntaje, postulaciones.puntaje),
                     prioridad = COALESCE(excluded.prioridad, postulaciones.prioridad),
                     estadopostulacion = COALESCE(
                       excluded.estadopostulacion, postulaciones.estadopostulacion),
                     listadoorigen = COALESCE(excluded.listadoorigen, postulaciones.listadoorigen),
                     cupof = COALESCE(excluded.cupof, postulaciones.cupof)""",
                filas_postulaciones,
            )

        _ejecutar_con_fallback_ddl(
            cursor,
            (CREATE_TABLE_DOCENTES_SQL, CREATE_TABLE_POSTULACIONES_SQL),
            _upsert_docentes_y_postulaciones,
        )

    def congelar(self, ige: int, congelado_en: str) -> None:
        """Congela una oferta cerrada para no volver a consultar sus postulantes.

        Idempotente (INSERT OR IGNORE por PK ige).
        """
        try:
            conn = self.db.connect()
            conn.execute(
                "INSERT OR IGNORE INTO postulantes_congelado (ige, congelado_en) VALUES (?, ?)",
                (ige, congelado_en),
            )
            conn.commit()
        except sqlite3.Error as e:
            self.logger.error(f"Error al congelar postulantes de ige {ige}: {e}")
            raise DatabaseError(f"No se pudo congelar postulantes de ige {ige}: {e}") from e

    def get_postulantes_paginated(
        self,
        ige: int,
        offset: int = 0,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        Obtiene postulantes de un IGE de forma paginada.

        Este método permite obtener grandes cantidades de postulantes
        en lotes paginados, reduciendo el uso de memoria.

        Args:
            ige: IGE de la oferta
            offset: Número de registros a saltar (default: 0)
            limit: Número máximo de registros a retornar (default: 100)

        Returns:
            list[dict[str, Any]]: Lista de postulantes

        Example:
            >>> with DatabaseConnection() as db:
            ...     db.initialize_schema()
            ...     # Obtener primeros 100 postulantes
            ...     batch1 = db.get_postulantes_paginated(4067362, 0, 100)
            ...     # Obtener siguientes 100 postulantes
            ...     batch2 = db.get_postulantes_paginated(4067362, 100, 100)
        """
        try:
            conn = self.db.connect()
            cursor = conn.cursor()

            sql = "SELECT ige, cuil, puntaje, designado, nombres, telefono, email FROM postulantes WHERE ige = ? ORDER BY ige LIMIT ? OFFSET ?"
            cursor.execute(sql, (ige, limit, offset))
            rows = cursor.fetchall()

            # Convertir a lista de diccionarios
            column_names = [description[0] for description in cursor.description]
            results = [dict(zip(column_names, row)) for row in rows]

            self.logger.debug(
                f"IGE {ige}: Obtenidos {len(results)} postulantes (offset={offset}, limit={limit})"
            )
            return results

        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener postulantes paginados para IGE {ige}: {e}")
            return []

    def get_all_postulantes_paginated(
        self, offset: int = 0, limit: Optional[int] = None
    ) -> list[dict[str, Any]]:
        """
        Obtiene todos los postulantes con paginación para exportación.

        Args:
            offset: Número de registros a saltar (default: 0)
            limit: Límite de registros (None para todos)

        Returns:
            list[dict[str, Any]]: Lista de postulantes

        Example:
            >>> with DatabaseConnection() as db:
            ...     # Obtener primeros 10000 registros
            ...     batch = db.get_all_postulantes_paginated(0, 10000)
        """
        if limit is None:
            # Obtener todos los registros sin límite - solo columnes necesarias para exportación
            sql = "SELECT ige, cuil, puntaje, designado, nombres, telefono, email, prioridad, estadopostulacion FROM postulantes ORDER BY ige, cuil"
        else:
            sql = "SELECT ige, cuil, puntaje, designado, nombres, telefono, email, prioridad, estadopostulacion FROM postulantes ORDER BY ige, cuil LIMIT ? OFFSET ?"

        try:
            conn = self.db.connect()
            cursor = conn.cursor()

            if limit is None:
                cursor.execute(sql)
            else:
                cursor.execute(sql, (limit, offset))

            rows = cursor.fetchall()

            # Convertir a lista de diccionarios
            column_names = [description[0] for description in cursor.description]
            results = [dict(zip(column_names, row)) for row in rows]

            self.logger.debug(f"Obtenidos {len(results)} postulantes para exportación")
            return results

        except sqlite3.Error as e:
            self.logger.error(f"Error al obtener postulantes para exportación: {e}")
            raise DatabaseError("Fallo al obtener todos los postulantes") from e
