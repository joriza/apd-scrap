"""Backup de la base de datos como dump SQL comprimido.

Genera un archivo .sql.gz en el directorio de salida (por defecto
backups/, ignorado por Git) usando el API de backup consistente de
SQLite para no capturar una copia a mitad de transacción.
"""

import gzip
import os
import sqlite3
import tempfile
from datetime import datetime

# ruff: noqa: T201  -- script CLI: el progreso en consola es intencional


def crear_backup(db_path: str, dir_salida: str = "backups") -> str:
    """
    Crea un dump SQL comprimido (.sql.gz) de la base de datos.

    Usa sqlite3.Connection.backup() para obtener una copia consistente
    (segura incluso si otro proceso está escribiendo la BD) y luego la
    vuelca con iterdump() comprimida en gzip.

    Args:
        db_path: ruta de la base de datos SQLite a respaldar
        dir_salida: directorio donde escribir el dump (se crea si falta)

    Returns:
        str: ruta del archivo .sql.gz generado
    """
    try:
        os.makedirs(dir_salida, exist_ok=True)
    except OSError as e:
        raise RuntimeError(f"No se pudo crear el directorio de backup {dir_salida}: {e}") from e
    marca = datetime.now().strftime("%Y%m%d-%H%M")
    ruta_dump = os.path.join(dir_salida, f"apd-{marca}.sql.gz")

    origen = sqlite3.connect(db_path)
    try:
        # Copia consistente a archivo temporal (tolera escrituras concurrentes)
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
            ruta_tmp = tmp.name
        copia = sqlite3.connect(ruta_tmp)
        origen.backup(copia)
        copia.close()
    finally:
        origen.close()

    try:
        copia = sqlite3.connect(ruta_tmp)
        with gzip.open(ruta_dump, "wt", encoding="utf-8") as f:
            for linea in copia.iterdump():
                f.write(linea + "\n")
        copia.close()
    finally:
        os.unlink(ruta_tmp)

    print(f"Backup generado: {ruta_dump} ({os.path.getsize(ruta_dump) / 1e6:.1f} MB)")
    return ruta_dump


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Backup SQL comprimido de la BD")
    parser.add_argument("--db", default="apd.db", help="Ruta de la BD (defecto: apd.db)")
    parser.add_argument("--salida", default="backups", help="Directorio de salida")
    args = parser.parse_args()
    crear_backup(args.db, args.salida)
