"""Tests de la ronda de auditoría de diseño 2026-12-27 (etapas E1-E8)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _cargar_script(nombre: str):
    ruta = ROOT / "scripts" / f"{nombre}.py"
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# --- E1: rutas de BD consistentes (H1, H2) ---


def test_resolve_db_path_default_igual_a_config(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APD_DB_PATH", raising=False)
    from apd_scrap.config import Config, resolve_db_path

    assert (
        resolve_db_path()
        == Config().get("database.path")
        == Config.DEFAULT_CONFIG["database"]["path"]
    )


def test_resolve_db_path_override_y_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    from apd_scrap.config import resolve_db_path

    monkeypatch.setenv("APD_DB_PATH", "env.db")
    assert resolve_db_path() == "env.db"
    assert resolve_db_path("cli.db") == "cli.db"


def test_database_connection_default_usa_config(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APD_DB_PATH", raising=False)
    from apd_scrap.config import DEFAULT_DB_PATH
    from apd_scrap.database.connection import DatabaseConnection

    assert DatabaseConnection().db_path == DEFAULT_DB_PATH
    assert DEFAULT_DB_PATH == "data/apd.db"


def test_main_backup_usa_config(monkeypatch, tmp_path):
    """--backup resuelve database.path desde Config (data/apd.db), no apd.db."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APD_DB_PATH", raising=False)
    import main as main_mod

    llamado = {}
    from apd_scrap.database import backup as backup_mod

    monkeypatch.setattr(
        backup_mod, "crear_backup", lambda ruta, *a, **k: llamado.setdefault("ruta", ruta)
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["main.py", "--backup"],
    )
    main_mod.main()
    assert llamado["ruta"] == "data/apd.db"
