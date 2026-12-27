"""
Definición del esquema de base de datos.

Este módulo contiene todas las definiciones relacionadas con el esquema
de la base de datos de APD-Scrap.
"""

# Lista de columnas de la tabla ofertas
COLUMNAS: list[str] = [
    "ige",
    "estado",
    "tipooferta",
    "jornada",
    "miercoles",
    "martes",
    "acargodireccion",
    "cuilautor",
    "supl_hasta",
    "turno",
    "idoferta",
    "sabado",
    "id",
    "iddetalle",
    "cargo",
    "tomaposesion",
    "supl_revista",
    "domiciliodesempeno",
    "reemp_apeynom",
    "numdistrito",
    "areaincumbencia",
    "finoferta",
    "observaciones",
    "cupof",
    "tipooferta_id",
    "supl_desde",
    "reemp_cuil",
    "escuela",
    "iniciooferta",
    "hsmodulos",
    "cursodivision",
    "idsuna",
    "descnivelmodalidad",
    "lunes",
    "infectocontagiosa",
    "reemp_motivo",
    "descdistrito",
    "jueves",
    "nivelmodalidad",
    "viernes",
    "descripcionarea",
    "descripcioncargo",
    "ult_movimiento",
    "_version_",
    "timestamp",
]

# Estados válidos para las ofertas
ESTADOS_VALIDOS: list[str] = [
    "Anulada",
    "Desierta",
    "DESIGNADA",
    "RENUNCIADA",
    "Finalizada",
    "Publicada",
    "Cerrada",
]

# Columnas de la tabla postulantes
COLUMNAS_POSTULANTES: list[str] = [
    "ige",
    "cuil",
    "puntaje",
    "designado",
    "nombres",
    "idpostulacion",
    "areaincumbencia",
    "cargo",
    "telefono",
    "fechanacimiento",
    "listadoorigen",
    "cupof",
    "estadopostulacion",
    "recalificadoart",
    "pun_titu",
    "prioridad",
    "email",
    "TieneCargoTitular",
    "pun_res",
    "tienehojaruta",
    "cuilautor",
]

# SQL para crear la tabla de estados
CREATE_TABLE_ESTADOS_SQL: str = """
CREATE TABLE IF NOT EXISTS estados (
    estado TEXT PRIMARY KEY
);
"""

# SQL para crear la tabla de ofertas congeladas (postulantes definitivos).
# Una oferta cerrada (Cerrada/Designada/Desierta/Finalizada/Anulada/Renunciada)
# ya no acepta postulantes: tras la pasada final que captura los inscriptos
# hasta el cierre, se marca aquí y nunca se vuelve a consultar la API.
CREATE_TABLE_POSTULANTES_CONGELADO_SQL: str = """
CREATE TABLE IF NOT EXISTS postulantes_congelado (
    ige INTEGER PRIMARY KEY,
    congelado_en TEXT NOT NULL
);
"""

# SQL para crear la tabla de historial de estados de ofertas.
# Se alimenta automáticamente en cada save_ofertas: si una oferta llega con
# un estado distinto al vigente, se cierra el intervalo anterior (visto_hasta)
# y se abre el nuevo (visto_desde). El estado vigente es el de visto_hasta NULL.
CREATE_TABLE_ESTADO_HISTORICO_SQL: str = """
CREATE TABLE IF NOT EXISTS estado_historico (
    ige INTEGER NOT NULL,
    estado TEXT NOT NULL,
    visto_desde TEXT NOT NULL,
    visto_hasta TEXT,
    PRIMARY KEY (ige, estado, visto_desde)
);
"""

# SQL para crear la tabla de ofertas
CREATE_TABLE_SQL: str = """
CREATE TABLE IF NOT EXISTS ofertas (
    ige INTEGER PRIMARY KEY,
    estado TEXT,
    tipooferta TEXT,
    jornada TEXT,
    miercoles TEXT,
    martes TEXT,
    acargodireccion TEXT,
    cuilautor TEXT,
    supl_hasta TEXT,
    turno TEXT,
    idoferta INTEGER,
    sabado TEXT,
    id TEXT,
    iddetalle INTEGER,
    cargo TEXT,
    tomaposesion TEXT,
    supl_revista TEXT,
    domiciliodesempeno TEXT,
    reemp_apeynom TEXT,
    numdistrito INTEGER,
    areaincumbencia TEXT,
    finoferta TEXT,
    observaciones TEXT,
    cupof INTEGER,
    tipooferta_id INTEGER,
    supl_desde TEXT,
    reemp_cuil TEXT,
    escuela TEXT,
    iniciooferta TEXT,
    hsmodulos INTEGER,
    cursodivision TEXT,
    idsuna INTEGER,
    descnivelmodalidad TEXT,
    lunes TEXT,
    infectocontagiosa BOOLEAN,
    reemp_motivo TEXT,
    descdistrito TEXT,
    jueves TEXT,
    nivelmodalidad TEXT,
    viernes TEXT,
    descripcionarea TEXT,
    descripcioncargo TEXT,
    ult_movimiento TEXT,
    _version_ INTEGER,
    timestamp TEXT,
    cuil_puntero TEXT,
    puntaje_puntero REAL,
    nombre_puntero TEXT,
    cuil_ganador TEXT,
    puntaje_ganador REAL,
    nombre_ganador TEXT,
    FOREIGN KEY (estado) REFERENCES estados(estado)
);
"""

# SQL para crear la tabla de postulantes
CREATE_TABLE_POSTULANTES_SQL: str = """
CREATE TABLE IF NOT EXISTS postulantes (
    ige INTEGER NOT NULL,
    cuil TEXT,
    puntaje REAL,
    designado TEXT,
    nombres TEXT,
    idpostulacion INTEGER,
    areaincumbencia TEXT,
    cargo TEXT,
    telefono TEXT,
    fechanacimiento TEXT,
    listadoorigen TEXT,
    cupof INTEGER,
    estadopostulacion TEXT,
    recalificadoart TEXT,
    pun_titu REAL,
    prioridad INTEGER,
    email TEXT,
    TieneCargoTitular TEXT,
    pun_res REAL,
    tienehojaruta TEXT,
    cuilautor TEXT,
    PRIMARY KEY (ige, cuil),
    FOREIGN KEY (ige) REFERENCES ofertas(ige) ON DELETE CASCADE
);
"""

# Catálogos normalizados (Fase 1): claves canónicas que referencian las
# columnas texto de `ofertas` (escritura dual; las columnas actuales quedan).
CREATE_TABLE_MATERIAS_SQL: str = """
CREATE TABLE IF NOT EXISTS materias (
    codigo TEXT PRIMARY KEY,
    descripcion_canonica TEXT
);
"""

CREATE_TABLE_ESCUELAS_SQL: str = """
CREATE TABLE IF NOT EXISTS escuelas (
    cue TEXT PRIMARY KEY,
    domicilio_canonico TEXT,
    distrito TEXT
);
"""

CREATE_TABLE_OPERADORES_SQL: str = """
CREATE TABLE IF NOT EXISTS operadores (
    cuil TEXT PRIMARY KEY
);
"""

CREATE_TABLE_NIVELES_SQL: str = """
CREATE TABLE IF NOT EXISTS niveles (
    codigo TEXT PRIMARY KEY,
    descripcion_canonica TEXT
);
"""

# Fase 2: personas (un registro por cuil) y postulaciones (una por
# idpostulacion). Aditivas: `postulantes` queda como respaldo sin cambios.
CREATE_TABLE_DOCENTES_SQL: str = """
CREATE TABLE IF NOT EXISTS docentes (
    cuil TEXT PRIMARY KEY,
    nombres TEXT,
    telefono TEXT,
    email TEXT,
    fechanacimiento TEXT,
    tienehojaruta TEXT,
    tiene_cargo_titular TEXT,
    pun_titu REAL,
    pun_res REAL,
    recalificadoart TEXT,
    actualizado_en TEXT
);
"""

CREATE_TABLE_POSTULACIONES_SQL: str = """
CREATE TABLE IF NOT EXISTS postulaciones (
    idpostulacion INTEGER PRIMARY KEY,
    ige INTEGER NOT NULL,
    cuil TEXT,
    designado TEXT,
    puntaje REAL,
    prioridad INTEGER,
    estadopostulacion TEXT,
    listadoorigen TEXT,
    cupof INTEGER
);
"""

# SQL para crear indexes de rendimiento
CREATE_INDEXES_SQL: list[str] = [
    """CREATE INDEX IF NOT EXISTS idx_ofertas_estado_distrito
       ON ofertas (estado, descdistrito);""",
    """CREATE INDEX IF NOT EXISTS idx_ofertas_distrito
       ON ofertas (descdistrito);""",
    """CREATE INDEX IF NOT EXISTS idx_estado_historico_vigente
       ON estado_historico (ige) WHERE visto_hasta IS NULL;""",
    """CREATE INDEX IF NOT EXISTS idx_ofertas_inicio
       ON ofertas (iniciooferta);""",
    """CREATE INDEX IF NOT EXISTS idx_postulantes_ige
       ON postulantes (ige);""",
    """CREATE INDEX IF NOT EXISTS idx_postulantes_designado
       ON postulantes (designado);""",
    # Unicidad de la postulación: evita duplicados por re-corridas del scraper
    # (INSERT OR REPLACE no pisa porque la PK real es el id autoincremental).
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_postulantes_ige_cuil_idpostulacion
       ON postulantes (ige, cuil, idpostulacion);""",
]


def get_insert_sql() -> str:
    """
    Genera la sentencia SQL para insertar/actualizar ofertas.

    Esta función genera un UPSERT parametrizado con las columnas de
    COLUMNAS. Al conflictuar el ige, actualiza SOLO esas columnas: las
    columnas de ganador/puntero (que la API de encabezados no trae) se
    preservan intactas. INSERT OR REPLACE las anulaba a NULL en cada
    refresco de encabezados (bug verificado 2026-12-21).

    Returns:
        str: Sentencia SQL preparada con placeholders

    Example:
        >>> sql = get_insert_sql()
        >>> print(sql)
        INSERT INTO ofertas (ige, estado, ...) VALUES (?, ?, ...) ON CONFLICT(ige) DO UPDATE SET ...
    """
    placeholders: str = ", ".join(["?"] * len(COLUMNAS))
    columns: str = ", ".join(COLUMNAS)
    actualizables: str = ", ".join(f"{col}=excluded.{col}" for col in COLUMNAS if col != "ige")
    return (
        f"INSERT INTO ofertas ({columns}) VALUES ({placeholders}) "
        f"ON CONFLICT(ige) DO UPDATE SET {actualizables}"
    )


def get_insert_estados_sql() -> str:
    """
    Genera la sentencia SQL para insertar estados válidos.

    Returns:
        str: Sentencia SQL para insertar estados válidos

    Example:
        >>> sql = get_insert_estados_sql()
        >>> print(sql)
        INSERT OR REPLACE INTO estados (estado) VALUES (?), (?), ...
    """
    placeholders: str = ", ".join(["(?)"] * len(ESTADOS_VALIDOS))
    return f"INSERT OR REPLACE INTO estados (estado) VALUES {placeholders}"


def get_estados_values() -> list[str]:
    """
    Obtiene la lista de valores de estados válidos.

    Returns:
        list[str]: Lista de estados válidos

    Example:
        >>> estados = get_estados_values()
        >>> print(estados)
        ['Anulada', 'Desierta', 'DESIGNADA', ...]
    """
    return ESTADOS_VALIDOS[:]


def get_insert_postulantes_sql() -> str:
    """
    Genera la sentencia SQL para insertar/actualizar postulantes.

    Esta función genera dinámicamente la sentencia INSERT OR REPLACE
    utilizando todas las columnas definidas en COLUMNAS_POSTULANTES
    con el número apropiado de placeholders '?'.

    Returns:
        str: Sentencia SQL preparada con placeholders

    Example:
        >>> sql = get_insert_postulantes_sql()
        >>> print(sql)
        INSERT OR REPLACE INTO postulantes (ige, cuil, ...) VALUES (?, ?, ...)
    """
    placeholders: str = ", ".join(["?"] * len(COLUMNAS_POSTULANTES))
    columns: str = ", ".join(COLUMNAS_POSTULANTES)
    return f"INSERT OR REPLACE INTO postulantes ({columns}) VALUES ({placeholders})"


def get_create_indexes_sql() -> list[str]:
    """
    Obtiene la lista de sentencias SQL para crear indexes.

    Returns:
        list[str]: Lista de sentencias SQL CREATE INDEX

    Example:
        >>> indexes = get_create_indexes_sql()
        >>> for sql in indexes:
        ...     print(sql)
        CREATE INDEX IF NOT EXISTS idx_ofertas_estado_distrito ON ofertas (estado, descdistrito);
        ...
    """
    return CREATE_INDEXES_SQL[:]


# Asignaturas autorizadas (lista del usuario, cambia ~1 vez al año).
# Fuente de verdad en código; se sincroniza a la tabla asignaturas_autorizadas.
ASIGNATURAS_AUTORIZADAS: tuple[str, ...] = (
    "*RA",
    "*TM",
    "+3Z",
    "+4I",
    "+5L",
    "+5O",
    "+6D",
    "-4I",
    "-8L",
    "-8O",
    "-Q3",
    "/HO",
    "/LA",
    "/MS",
    "/PA",
    "/RA",
    "/TM",
    "AAE",
    "AAG",
    "ADW",
    "APE",
    "BDD",
    "C3Z",
    "C4I",
    "CBP",
    "CDE",
    "CDL",
    "CDR",
    "CEN",
    "CMA",
    "CME",
    "CPR",
    "CUU",
    "CYA",
    "CZ3",
    "CZD",
    "CZZ",
    "DAC",
    "DPD",
    "DTA",
    "DTE",
    "DWD",
    "DWE",
    "EAL",
    "EAU",
    "ECP",
    "EEM",
    "EER",
    "EFF",
    "EIN",
    "ELD",
    "ELI",
    "EME",
    "EMI",
    "EMQ",
    "ENS",
    "ESQ",
    "EYE",
    "FCM",
    "FIS",
    "FQA",
    "GAD",
    "GER",
    "IAF",
    "IBT",
    "ICM",
    "IDA",
    "IE",
    "IEF",
    "IHA",
    "IHD",
    "IIM",
    "IMC",
    "IMO",
    "IMR",
    "IMU",
    "IND",
    "INM",
    "INS",
    "INT",
    "IOO",
    "IPP",
    "IRI",
    "ISC",
    "J3Z",
    "J4I",
    "JAM",
    "JBA",
    "JBP",
    "JCD",
    "JDL",
    "JFI",
    "JIC",
    "JIE",
    "JIF",
    "JJS",
    "JLM",
    "JLP",
    "JMA",
    "JOM",
    "JOS",
    "JPK",
    "JSP",
    "JUU",
    "JZD",
    "JZZ",
    "LAP",
    "LCC",
    "LDB",
    "LDW",
    "LEE",
    "LEI",
    "LHW",
    "LME",
    "LPR",
    "LRI",
    "LSO",
    "LT1",
    "LT2",
    "LTE",
    "LTR",
    "LTS",
    "MAE",
    "MAQ",
    "MCA",
    "MCC",
    "MCE",
    "MCI",
    "MDI",
    "MDS",
    "MEA",
    "MEE",
    "MEF",
    "MEM",
    "MEN",
    "MIN",
    "MIS",
    "MME",
    "MMO",
    "MMT",
    "MOE",
    "MOS",
    "MOX",
    "MQE",
    "MSE",
    "MTM",
    "MYA",
    "MYS",
    "NIA",
    "NIC",
    "NTI",
    "OFQ",
    "OI",
    "OIS",
    "OME",
    "OMM",
    "OPE",
    "OPM",
    "OTR",
    "OUG",
    "OYM",
    "OYV",
    "PCE",
    "PCS",
    "PCT",
    "PD4",
    "PD5",
    "PD6",
    "PDN",
    "PDS",
    "PIA",
    "PLI",
    "PMI",
    "PMO",
    "POO",
    "PPI",
    "PPQ",
    "PPR",
    "PPU",
    "PPV",
    "PQP",
    "PQT",
    "PRA",
    "PRM",
    "PRN",
    "PSR",
    "PT1",
    "PWD",
    "PYD",
    "PYR",
    "PYY",
    "REM",
    "RGG",
    "RMA",
    "RMO",
    "RPG",
    "SA",
    "SCT",
    "SD",
    "SEE",
    "SGA",
    "SHN",
    "SI",
    "SLE",
    "SM",
    "SP",
    "SS",
    "ST1",
    "ST2",
    "ST4",
    "STR",
    "STS",
    "TAM",
    "TAN",
    "TCN",
    "TCO",
    "TCT",
    "TDN",
    "TEM",
    "TER",
    "TET",
    "TGM",
    "TGS",
    "TIC",
    "TLI",
    "TLM",
    "TML",
    "TMT",
    "TQG",
    "TTM",
    "UYC",
    "VEN",
    "VMA",
    "WAS",
    "WIF",
    "WLA",
    "WMT",
    "WOP",
    "WPB",
    "WSL",
    "WTM",
    "WTR",
    "WUU",
    "YFF",
    "YLI",
    "YNM",
)

# SQL de creación de la tabla asignaturas_autorizadas
CREATE_TABLE_ASIGNATURAS_SQL = """
CREATE TABLE IF NOT EXISTS asignaturas_autorizadas (
    codigo TEXT PRIMARY KEY
)
"""


def get_insert_asignaturas_sql() -> str:
    """
    Genera la sentencia SQL para poblar la tabla asignaturas_autorizadas.

    Returns:
        str: Sentencia INSERT OR REPLACE con placeholders por código

    Example:
        >>> sql = get_insert_asignaturas_sql()
        >>> print(sql)
        INSERT OR REPLACE INTO asignaturas_autorizadas (codigo) VALUES (?), (?), ...
    """
    placeholders: str = ", ".join(["(?)"] * len(ASIGNATURAS_AUTORIZADAS))
    return f"INSERT OR REPLACE INTO asignaturas_autorizadas (codigo) VALUES {placeholders}"


def get_asignaturas_values() -> list[str]:
    """
    Obtiene la lista de códigos de asignaturas autorizadas.

    Returns:
        list[str]: Códigos autorizados

    Example:
        >>> valores = get_asignaturas_values()
        >>> "EIN" in valores
        True
    """
    return list(ASIGNATURAS_AUTORIZADAS)
