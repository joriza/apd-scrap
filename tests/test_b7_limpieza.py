"""Tests de limpieza B7: repositorios, exportador y formateador."""

import logging
import os

import pytest
from openpyxl import load_workbook

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import OfertaRepository
from apd_scrap.exporters.excel_exporter import ExcelExporter


def _exporter(tmp_path):
    db = DatabaseConnection(str(tmp_path / "b7.db"))
    db.initialize_schema()
    return db, ExcelExporter(db)


def test_oferta_repository_no_tiene_tablas_validas():
    assert not hasattr(OfertaRepository, "TABLAS_VALIDAS")


def test_get_count_valido_y_value_error_siguen_igual():
    with DatabaseConnection(":memory:") as db:
        db.initialize_schema()
        assert db.get_count("ofertas") == 0
        assert db.get_count("postulantes") == 0
        with pytest.raises(ValueError, match="tabla desconocida"):
            db.get_count("sqlite_master")


def test_validate_export_safety_pasa_directorio_de_salida(monkeypatch, tmp_path):
    db, exporter = _exporter(tmp_path)
    try:
        capturado = []

        def fake_disk_space(path):
            capturado.append(path)
            return 1024 * 1024 * 1024

        monkeypatch.setattr(exporter, "_get_available_disk_space", fake_disk_space)
        output_path = str(tmp_path / "salida.xlsx")
        exporter._validate_export_safety(output_path)
    finally:
        db.close()

    assert capturado == [os.path.dirname(output_path)]


def test_get_available_disk_space_mide_path_en_posix(monkeypatch, tmp_path):
    db, exporter = _exporter(tmp_path)
    try:
        capturado = {}

        class Stat:
            f_bavail = 10
            f_frsize = 20

        def fake_statvfs(path):
            capturado["path"] = path
            return Stat()

        original_name = os.name
        monkeypatch.setattr(os, "name", "posix")
        monkeypatch.setattr(os, "statvfs", fake_statvfs, raising=False)
        try:
            espacio = exporter._get_available_disk_space(str(tmp_path))
        finally:
            monkeypatch.setattr(os, "name", original_name)
    finally:
        db.close()

    assert espacio == 200
    assert capturado["path"] == str(tmp_path)


def test_get_available_disk_space_fallback_y_warning_ante_excepcion(monkeypatch, tmp_path, caplog):
    db, exporter = _exporter(tmp_path)
    try:

        def boom(_path):
            raise OSError("statvfs boom")

        original_name = os.name
        monkeypatch.setattr(os, "name", "posix")
        monkeypatch.setattr(os, "statvfs", boom, raising=False)
        try:
            with caplog.at_level(logging.WARNING, logger="apd_scrap"):
                espacio = exporter._get_available_disk_space(str(tmp_path))
        finally:
            monkeypatch.setattr(os, "name", original_name)
    finally:
        db.close()

    assert espacio == 1024 * 1024 * 1024
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def test_export_data_both_crea_hojas_y_tablas_esperadas(tmp_path):
    db, exporter = _exporter(tmp_path)
    try:
        db.save_ofertas(
            [{"ige": 1, "estado": "Publicada", "cargo": "Profesor", "descdistrito": "MERLO"}],
            "MERLO",
        )
        db.save_postulantes(
            [{"ige": 1, "cuil": "20111111111", "nombres": "ANA", "designado": "N"}], ige=1
        )
        salida = exporter.export_data("both", str(tmp_path / "salida.xlsx"))
    finally:
        db.close()

    wb = load_workbook(salida)
    try:
        assert {"Ofertas", "Postulantes", "Resumen"} <= set(wb.sheetnames)
        assert "TableOfertas" in wb["Ofertas"].tables
        assert "TablePostulantes" in wb["Postulantes"].tables
    finally:
        wb.close()


def test_save_ofertas_conserva_dedup_y_estado_del_ultimo(tmp_path, caplog):
    with DatabaseConnection(str(tmp_path / "dedup.db")) as db:
        db.initialize_schema()
        docs = [
            {"ige": 10, "estado": "Publicada", "descdistrito": "MERLO"},
            {"ige": 10, "estado": "DESIGNADA", "descdistrito": "MERLO"},
        ]
        with caplog.at_level(logging.WARNING, logger="apd_scrap"):
            registros = OfertaRepository(db).save_ofertas(docs, "MERLO")
        fila = db.connect().execute("SELECT estado FROM ofertas WHERE ige=10").fetchone()

    assert registros == 1
    assert fila[0] == "DESIGNADA"
    assert any("duplicados" in r.getMessage() for r in caplog.records)


def test_fallback_ddl_recrea_tablas_ausentes(tmp_path):
    with DatabaseConnection(str(tmp_path / "ddl.db")) as db:
        db.initialize_schema()
        conn = db.connect()
        conn.execute("DROP TABLE materias")
        conn.execute("DROP TABLE docentes")
        conn.commit()

        repo = OfertaRepository(db)
        assert repo.save_ofertas([{"ige": 2, "estado": "Publicada", "areaincumbencia": "X"}]) == 1
        assert db.connect().execute("SELECT COUNT(*) FROM materias").fetchone()[0] >= 1

        assert (
            db.save_postulantes(
                [{"ige": 2, "cuil": "20222222222", "nombres": "B", "designado": "N"}], ige=2
            )
            == 1
        )
        assert db.connect().execute("SELECT COUNT(*) FROM docentes").fetchone()[0] >= 1
