"""save_ofertas con IGEs duplicados en la respuesta de la API."""


from apd_scrap.database.connection import DatabaseConnection


def test_save_ofertas_deduplica_ige_repetido_con_estados_alternados(tmp_path):
    """La API puede repetir un ige con estados distintos; gana el último doc
    y el historial no debe chocar con la PK (ige, estado, visto_desde)."""
    ruta = str(tmp_path / "test.db")
    db = DatabaseConnection(ruta)
    db.initialize_schema()

    docs = [
        {"ige": 100, "estado": "DESIGNADA", "descdistrito": "MERLO"},
        {"ige": 100, "estado": "Desierta", "descdistrito": "MERLO"},
        {"ige": 100, "estado": "DESIGNADA", "descdistrito": "MERLO"},  # vuelve atrás
        {"ige": 200, "estado": "Publicada", "descdistrito": "MERLO"},
    ]
    registros = db.save_ofertas(docs, "MERLO")

    assert registros >= 1
    conn = db.connect()
    fila = conn.execute("SELECT estado FROM ofertas WHERE ige=100").fetchone()
    abiertos = conn.execute(
        "SELECT estado FROM estado_historico WHERE ige=100 AND visto_hasta IS NULL"
    ).fetchall()
    conn.close()

    assert fila[0] == "DESIGNADA"  # gana el último documento
    assert len(abiertos) == 1  # una sola fila de historial abierta


def test_save_ofertas_backfill_sin_cambio_de_estado_no_colisiona(tmp_path):
    """Oferta existente con historial vacío y estado SIN cambio: debe crear la
    fila abierta del historial sin chocar con la PK (caso real 2026-12-21)."""
    ruta = str(tmp_path / "test.db")
    db = DatabaseConnection(ruta)
    db.initialize_schema()
    conn = db.connect()
    conn.execute(
        "INSERT INTO ofertas (ige, estado, descdistrito) VALUES (300, 'DESIGNADA', 'MERLO')"
    )
    conn.commit()

    registros = db.save_ofertas(
        [{"ige": 300, "estado": "DESIGNADA", "descdistrito": "MERLO"}], "MERLO"
    )

    assert registros >= 1
    abiertos = conn.execute(
        "SELECT estado, visto_hasta FROM estado_historico WHERE ige=300 AND visto_hasta IS NULL"
    ).fetchall()
    conn.close()
    assert abiertos == [("DESIGNADA", None)]
