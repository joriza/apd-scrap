"""Tests del Bloque A de la auditoría de diseño (A1–A14)."""

import json
import logging
from unittest.mock import MagicMock

from apd_scrap.config import Config
from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.pipeline import ScrapingPipeline
from apd_scrap.version import version_texto


def _scraper_con_docs(api_data, json_path):
    scraper = MagicMock()
    scraper.fetch_all_records.return_value = api_data
    scraper.save_to_json.return_value = str(json_path)
    scraper.__enter__ = MagicMock(return_value=scraper)
    scraper.__exit__ = MagicMock(return_value=None)
    return scraper


# --- A1: el pipeline usa database.path de Config ---------------------------


def test_a1_pipeline_toma_db_path_de_config(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text("database:\n  path: 'datos/custom.db'\n", encoding="utf-8")
    cfg = Config(config_path=str(yaml_path))

    api_data = {"response": {"docs": [{"ige": 1, "estado": "Publicada"}]}}
    json_path = tmp_path / "out.json"
    json_path.write_text(json.dumps(api_data), encoding="utf-8")
    scraper = _scraper_con_docs(api_data, json_path)

    pipeline = ScrapingPipeline(config=cfg, scraper=scraper)
    assert pipeline.db_path == "datos/custom.db"
    assert pipeline.run("MERLO") == 0
    with DatabaseConnection("datos/custom.db") as db:
        assert db.get_count("ofertas") == 1
    assert not (tmp_path / "apd.db").exists()


def test_a1_db_path_explicito_tiene_precedencia(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text("database:\n  path: 'datos/custom.db'\n", encoding="utf-8")
    cfg = Config(config_path=str(yaml_path))
    pipeline = ScrapingPipeline(config=cfg, db_path="explicita.db")
    assert pipeline.db_path == "explicita.db"


# --- A5: Config reexpone atributos después de las env vars ----------------


def test_a5_config_reexpone_atributos_tras_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # sin config.yaml
    monkeypatch.setenv("APD_DB_PATH", "env.db")
    monkeypatch.setenv("APD_LOG_FILE", "env.log")
    monkeypatch.setenv("APD_OUTPUT_DIR", "salida")
    monkeypatch.setenv("APD_ENVIRONMENT", "production")
    cfg = Config(env_path=str(tmp_path / "no-existe.env"))

    assert cfg.DB_PATH == cfg.get("database.path") == "env.db"
    assert cfg.LOG_FILE == "env.log"
    assert cfg.OUTPUT_DIR == "salida"
    assert cfg.ENVIRONMENT == "production"


# --- A12: versión única en log de inicio y metadatos Excel -----------------


def test_a12_log_de_inicio_usa_version_del_paquete(monkeypatch, tmp_path, caplog):
    import main as main_mod

    monkeypatch.chdir(tmp_path)

    class PipelineFake:
        def __init__(self, **kwargs):
            pass

        def run(self, *a, **k):
            return 0

    monkeypatch.setattr(main_mod, "ScrapingPipeline", PipelineFake)
    with caplog.at_level(logging.INFO, logger="apd_scrap"):
        monkeypatch.setattr("sys.argv", ["main.py", "-d", "merlo"])
        assert main_mod.main() == 0
    mensajes = "\n".join(r.getMessage() for r in caplog.records)
    assert version_texto() in mensajes
    assert "2.3.0" not in mensajes


def test_a3_export_error_es_la_de_exceptions():
    from apd_scrap.exceptions import APDScrapError, ExportError
    from apd_scrap.exporters import excel_exporter

    assert excel_exporter.ExportError is ExportError
    assert issubclass(ExportError, APDScrapError)


def test_a3_export_data_invalido_lanza_export_error_de_dominio(tmp_path):
    import pytest

    from apd_scrap.exceptions import APDScrapError
    from apd_scrap.exporters.excel_exporter import ExcelExporter

    db_path = str(tmp_path / "e.db")
    with DatabaseConnection(db_path) as db:
        db.initialize_schema()
        with pytest.raises(APDScrapError):
            ExcelExporter(db).export_data(
                export_type="invalido", output_path=str(tmp_path / "x.xlsx")
            )


def test_a12_metadatos_excel_usan_version_texto(tmp_path):
    from openpyxl import load_workbook

    from apd_scrap.exporters.excel_exporter import ExcelExporter

    db_path = str(tmp_path / "v.db")
    with DatabaseConnection(db_path) as db:
        db.initialize_schema()
        db.populate_asignaturas()
        exporter = ExcelExporter(db)
        salida = exporter.export_data(
            export_type="ofertas", output_path=str(tmp_path / "v.xlsx")
        )
    wb = load_workbook(salida)
    hoja = wb["Metadatos"]
    valores = [hoja.cell(row=f, column=2).value for f in range(1, hoja.max_row + 1)]
    assert version_texto() in valores
