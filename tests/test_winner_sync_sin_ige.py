"""Sincronización de ganador cuando el payload omite el campo 'ige'."""

from apd_scrap.database.connection import DatabaseConnection

DOCS_SIN_IGE = [
    {
        "cuil": "27279863556",
        "nombres": "ANDRUSYZSYN EDIT ALICIA",
        "puntaje": 54.6,
        "designado": "S",
    },
    {
        "cuil": "27385646068",
        "nombres": "ROLDAN MARIA DE FATIMA",
        "puntaje": 51.35,
        "designado": "N",
    },
]


def test_ganador_se_sincroniza_aunque_el_payload_omite_ige(tmp_path):
    """save_postulantes(docs sin 'ige', ige=X) debe setear cuil_ganador en X."""
    ruta = str(tmp_path / "test.db")
    db = DatabaseConnection(ruta)
    db.initialize_schema()
    conn = db.connect()
    conn.execute("INSERT INTO ofertas (ige, estado) VALUES (4443879, 'DESIGNADA')")
    conn.commit()

    registros = db.save_postulantes(DOCS_SIN_IGE, ige=4443879)
    assert registros == 2

    fila = conn.execute(
        "SELECT cuil_ganador, nombre_ganador, puntaje_ganador FROM ofertas WHERE ige=4443879"
    ).fetchone()
    conn.close()
    assert fila == ("27279863556", "ANDRUSYZSYN EDIT ALICIA", 54.6)
