"""Backup de la BD como dump SQL comprimido."""

import gzip
import sqlite3

from apd_scrap.database.backup import crear_backup


def _preparar_bd(tmp_path):
    ruta = str(tmp_path / "test.db")
    conn = sqlite3.connect(ruta)
    conn.executescript(
        """
        CREATE TABLE ofertas (ige INTEGER PRIMARY KEY, estado TEXT);
        INSERT INTO ofertas VALUES (111, 'Publicada');
        """
    )
    conn.commit()
    conn.close()
    return ruta


def test_crear_backup_genera_gzip_restaurable(tmp_path):
    ruta_bd = _preparar_bd(tmp_path)
    dir_salida = str(tmp_path / "backups")

    ruta_dump = crear_backup(ruta_bd, dir_salida)

    assert ruta_dump.endswith(".sql.gz")
    assert "apd-" in ruta_dump
    with gzip.open(ruta_dump, "rt", encoding="utf-8") as f:
        contenido = f.read()
    assert "INSERT INTO" in contenido
    assert "111" in contenido

    # Restaurar en una BD nueva y verificar el dato
    restaurada = str(tmp_path / "restaurada.db")
    conn = sqlite3.connect(restaurada)
    conn.executescript(contenido)
    fila = conn.execute("SELECT ige, estado FROM ofertas WHERE ige=111").fetchone()
    conn.close()
    assert fila == (111, "Publicada")


def test_crear_backup_crea_directorio_si_no_existe(tmp_path):
    ruta_bd = _preparar_bd(tmp_path)
    dir_salida = str(tmp_path / "no" / "existe")
    ruta_dump = crear_backup(ruta_bd, dir_salida)
    assert ruta_dump.startswith(dir_salida)
