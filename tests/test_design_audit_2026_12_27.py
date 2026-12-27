"""Tests de la ronda de auditoría de diseño 2026-12-27 (etapas E1-E8)."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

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


# --- E2: errores y cierre de recursos (H3, H5) ---


def test_script_postulantes_congela_via_repo_y_cierra(tmp_path, monkeypatch):
    from apd_scrap.database.connection import DatabaseConnection

    db_path = tmp_path / "data" / "apd.db"
    with DatabaseConnection(str(db_path)) as db:
        db.initialize_schema()
        db.save_ofertas(
            [{"ige": 5000, "estado": "DESIGNADA", "descdistrito": "MERLO"}],
            distrito="MERLO",
        )

    modulo = _cargar_script("actualizar_postulantes")
    cerrado = {"scraper": False}

    class _ScraperFake:
        def fetch_postulantes(self, ige):
            return {"response": {"docs": [{"ige": ige, "cuil": "20123456789", "designado": "N"}]}}

        def close(self):
            cerrado["scraper"] = True

    monkeypatch.setattr(modulo, "APDScraper", _ScraperFake)
    monkeypatch.setattr(modulo.time, "sleep", lambda _s: None)
    stats = modulo.actualizar_postulantes(1, db_path=str(db_path))

    assert stats["errores"] == 0
    assert stats["postulantes_guardados"] == 1
    assert cerrado["scraper"] is True
    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT ige FROM postulantes_congelado").fetchall() == [(5000,)]
    finally:
        con.close()


def test_script_postulantes_main_devuelve_1_con_errores(monkeypatch):
    modulo = _cargar_script("actualizar_postulantes")
    monkeypatch.setattr(
        modulo,
        "actualizar_postulantes",
        lambda *a, **k: {"ofertas_procesadas": 0, "postulantes_guardados": 0, "errores": 1},
    )
    monkeypatch.setattr(sys, "argv", ["actualizar_postulantes.py", "--ige-minimo", "1"])
    assert modulo.main() == 1


def test_esperas_corrida_config_invalida_usa_default_y_loguea(caplog):
    import logging

    from apd_scrap.exceptions import ConfigError
    from apd_scrap.pipeline_core import CoreMixin

    class _ConfigRota:
        def __getattr__(self, nombre):
            if nombre == "LECTURA_REINTENTOS_CORRIDA_MIN":
                raise ConfigError("malformada")
            raise AttributeError(nombre)

    logger = logging.getLogger("test_design_audit")
    mixin = CoreMixin(config=_ConfigRota(), logger=logger)
    with caplog.at_level(logging.WARNING, logger="test_design_audit"):
        assert mixin._esperas_corrida() == [300.0, 900.0, 1800.0]
    assert any(r.exc_info for r in caplog.records)


def test_completar_desde_bd_propaga_error_de_bd(tmp_path):
    from apd_scrap.exceptions import DatabaseError
    from apd_scrap.stateful import completar_desde_bd

    class _FactoryRota:
        def __enter__(self):
            raise DatabaseError("bd caída")

        def __exit__(self, *a):
            return False

    with pytest.raises(DatabaseError):
        completar_desde_bd({}, ["MERLO"], _FactoryRota)
