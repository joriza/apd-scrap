"""Backup de la base de datos como dump SQL comprimido.

Genera un archivo .sql.gz en el directorio de salida (por defecto
backups/, ignorado por Git) usando el API de backup consistente de
SQLite para no capturar una copia a mitad de transacción. Opcionalmente
lo pushea a un repositorio privado de backups, solo si la BD cambió
(comparación de hash contra el último backup pusheado).
"""

import gzip
import hashlib
import os
import sqlite3
import subprocess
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


def _hash_dump(ruta_dump: str) -> str:
    """SHA-256 del contenido descomprimido del dump (estable entre corridas)."""
    h = hashlib.sha256()
    with gzip.open(ruta_dump, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _git(repo_dir: str, *args: str) -> None:
    subprocess.run(
        ["git", "-C", repo_dir, *args],
        check=True,
        capture_output=True,
        text=True,
    )


def pushear_backup(
    ruta_dump: str,
    repo_url: str = "https://github.com/joriza/apd-backup.git",
    dir_repo: str = "backups/repo",
) -> bool:
    """
    Pushea el dump al repositorio privado de backups si la BD cambió.

    Compara el SHA-256 del contenido del dump contra el último pusheado
    (registrado en .ultimo_hash dentro del repo): si es igual, no hace
    nada. Si cambió, copia el archivo, actualiza el hash, commitea y
    pushea.

    Returns:
        bool: True si se pusheó un backup nuevo; False si no cambió nada.
    """
    if not os.path.isdir(dir_repo):
        subprocess.run(
            ["git", "clone", repo_url, dir_repo],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        _git(dir_repo, "pull", "--ff-only")

    hash_actual = _hash_dump(ruta_dump)
    ruta_hash = os.path.join(dir_repo, ".ultimo_hash")
    try:
        if os.path.exists(ruta_hash):
            with open(ruta_hash, encoding="ascii") as f:
                if f.read().strip() == hash_actual:
                    print("Backup sin cambios respecto al ultimo pusheado: no se pushea")
                    return False

        destino = os.path.join(dir_repo, os.path.basename(ruta_dump))
        with open(ruta_dump, "rb") as origen, open(destino, "wb") as dest:
            dest.write(origen.read())
        with open(ruta_hash, "w", encoding="ascii") as f:
            f.write(hash_actual)
    except OSError as e:
        raise RuntimeError(f"Error de E/S preparando el backup en {dir_repo}: {e}") from e

    _git(dir_repo, "add", "-A")
    _git(dir_repo, "commit", "-m", f"backup {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    _git(dir_repo, "push")
    print(f"Backup pusheado a {repo_url}")
    return True


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Backup SQL comprimido de la BD")
    parser.add_argument(
        "--db",
        default=None,
        help="Ruta de la BD (defecto: la resuelta por Config, data/apd.db)",
    )
    parser.add_argument("--salida", default="backups", help="Directorio de salida")
    parser.add_argument(
        "--push",
        action="store_true",
        help=(
            "Pushear el dump al repositorio privado de backups, "
            "solo si la BD cambió desde el último backup pusheado"
        ),
    )
    args = parser.parse_args()
    from apd_scrap.config import resolve_db_path

    dump = crear_backup(resolve_db_path(args.db), args.salida)
    if args.push:
        pushear_backup(dump)
