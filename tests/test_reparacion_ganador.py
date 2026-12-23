"""Reparación de nombre_ganador dañado (U+FFFD) desde encabezados.

S1 de la reparación U+FFFD (docs/MAPA_REPARACION_UFFFD.md): filas con
cuil_ganador ya registrado pero nombre_ganador dañado por las ingestas
previas al fix cp1252 deben repararse desde el encabezado de la API,
sin pisar el cuil.
"""

from apd_scrap.database.connection import DatabaseConnection

DOC_CON_GANADOR = {
    "ige": 3796249,
    "estado": "DESIGNADA",
    "cuilganador": "23357246474",
    "nombreganador": "DOMINGUEZ MARIA BELÉN",
    "puntajeganador": 30.4,
}


def _db_con_oferta(tmp_path, cuil, nombre):
    ruta = str(tmp_path / "test.db")
    db = DatabaseConnection(ruta)
    db.initialize_schema()
    conn = db.connect()
    conn.execute(
        "INSERT INTO ofertas (ige, estado, cuil_ganador, nombre_ganador) "
        "VALUES (?, 'DESIGNADA', ?, ?)",
        (3796249, cuil, nombre),
    )
    conn.commit()
    return db, conn


def test_repara_nombre_danado_sin_pisar_cuil(tmp_path):
    db, conn = _db_con_oferta(tmp_path, "23357246474", "DOMINGUEZ MARIA BEL\ufffdN")
    db.save_ofertas([DOC_CON_GANADOR], "MERLO")
    fila = conn.execute(
        "SELECT cuil_ganador, nombre_ganador, puntaje_ganador FROM ofertas WHERE ige=3796249"
    ).fetchone()
    assert fila[0] == "23357246474"  # cuil intacto
    assert fila[1] == "DOMINGUEZ MARIA BELÉN"
    assert fila[2] == 30.4


def test_no_pisa_nombre_limpio_existente(tmp_path):
    db, conn = _db_con_oferta(tmp_path, "23357246474", "OTRO NOMBRE VALIDO")
    db.save_ofertas([DOC_CON_GANADOR], "MERLO")
    fila = conn.execute(
        "SELECT cuil_ganador, nombre_ganador FROM ofertas WHERE ige=3796249"
    ).fetchone()
    assert fila[0] == "23357246474"
    assert fila[1] == "OTRO NOMBRE VALIDO"  # nombre válido: no se cambia


def test_completa_nombre_vacio(tmp_path):
    db, conn = _db_con_oferta(tmp_path, "23357246474", None)
    db.save_ofertas([DOC_CON_GANADOR], "MERLO")
    fila = conn.execute(
        "SELECT nombre_ganador FROM ofertas WHERE ige=3796249"
    ).fetchone()
    assert fila[0] == "DOMINGUEZ MARIA BELÉN"


def test_sin_ganador_previo_sincroniza_completo(tmp_path):
    db, conn = _db_con_oferta(tmp_path, None, None)
    db.save_ofertas([DOC_CON_GANADOR], "MERLO")
    fila = conn.execute(
        "SELECT cuil_ganador, nombre_ganador, puntaje_ganador FROM ofertas WHERE ige=3796249"
    ).fetchone()
    assert fila == ("23357246474", "DOMINGUEZ MARIA BELÉN", 30.4)
