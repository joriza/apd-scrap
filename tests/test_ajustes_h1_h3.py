"""Tests de H1 (inyección de Config) y H3 (repositorio/validador/pendientes)."""

import json
import logging
import sqlite3
from unittest.mock import MagicMock

from apd_scrap.config import Config
from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.repositories import OfertaRepository
from apd_scrap.pipeline import ScrapingPipeline


class FakeConfig:
    """Config inyectada mínima: si el pipeline construye Config(), falla."""

    def __init__(self):
        self.values = {
            "max_duracion_corrida_min": 5,
            "traslados_activos": True,
            "oblea_anio": 2027,
            "output.pendientes_cambio_estado": "ruta/configurada.txt",
        }
        self.LECTURA_REINTENTOS_CORRIDA_MIN = [1.5, 2.5]

    def get(self, key, default=None):
        return self.values.get(key, default)


def test_pipeline_usa_config_inyectada_para_corrida():
    cfg = FakeConfig()
    pipeline = ScrapingPipeline(config=cfg)

    assert pipeline.config is cfg
    assert pipeline._esperas_corrida() == [90.0, 150.0]
    assert pipeline._guardia_corrida().max_seg == 5 * 60
    assert pipeline._traslados_activos() is True


def test_main_pasa_config_al_pipeline(monkeypatch, tmp_path):
    import main as main_mod

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["main.py", "-d", "merlo"])
    capturado = {}

    class FakePipeline:
        def __init__(self, **kwargs):
            capturado.update(kwargs)

        def run(self, *args, **kwargs):
            return 0

    monkeypatch.setattr(main_mod, "ScrapingPipeline", FakePipeline)
    assert main_mod.main() == 0
    assert isinstance(capturado.get("config"), Config)


def test_scraper_por_defecto_recibe_la_config_del_pipeline(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    cfg = FakeConfig()
    pipeline = ScrapingPipeline(config=cfg)
    capturado = {}

    class FakeScraper:
        def __init__(self, **kwargs):
            capturado.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return None

        def fetch_all_records(self, *a, **k):
            return None

    monkeypatch.setattr("apd_scrap.pipeline_lectura.APDScraper", FakeScraper)
    pipeline.run_lectura("MERLO")
    assert capturado.get("config") is cfg


def test_repo_max_ige_centraliza_el_maximo(tmp_path):
    with DatabaseConnection(str(tmp_path / "t.db")) as db:
        db.initialize_schema()
        repo = OfertaRepository(db)
        assert repo.max_ige() == 0
        repo.save_ofertas([{"ige": 7, "estado": "Publicada"}], "MERLO")
        assert repo.max_ige() == 7


def test_run_incremental_consulta_max_ige_por_repositorio(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    db_path = str(tmp_path / "t.db")
    with DatabaseConnection(db_path) as db:
        db.initialize_schema()
        OfertaRepository(db).save_ofertas([{"ige": 10, "estado": "Publicada"}], "MERLO")

    scraper = MagicMock()
    scraper.fetch_all_records.return_value = None
    scraper.__enter__ = MagicMock(return_value=scraper)
    scraper.__exit__ = MagicMock(return_value=None)

    pipeline = ScrapingPipeline(scraper=scraper, db_path=db_path)
    assert pipeline.run("MERLO", incremental=True) == 0
    assert scraper.fetch_all_records.call_args.kwargs["ige_minimo"] == 10


def test_log_validador_usa_conexion_recibida(caplog):
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE ofertas (ige INTEGER, estado TEXT, descdistrito TEXT)")
    con.execute("CREATE TABLE postulantes (ige INTEGER, designado TEXT)")
    con.execute("INSERT INTO ofertas VALUES (3800000, 'Publicada', 'MERLO')")
    con.execute("INSERT INTO postulantes VALUES (3800000, 'S')")
    con.commit()

    pipeline = ScrapingPipeline(db_path="ruta/que/no/existe.db")
    with caplog.at_level(logging.INFO, logger="apd_scrap"):
        pipeline._log_validador("MERLO", con)

    assert con.execute("SELECT 1").fetchone() == (1,)  # no la cerró
    assert any("Validador MERLO: 1 verificadas" in r.getMessage() for r in caplog.records)
    con.close()


def test_pendientes_cambio_estado_usa_ruta_configurada(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    db_path = str(tmp_path / "t.db")
    with DatabaseConnection(db_path) as db:
        db.initialize_schema()
        OfertaRepository(db).save_ofertas([{"ige": 1, "estado": "Publicada"}], "MERLO")

    ruta_cfg = tmp_path / "custom" / "pendientes.txt"
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text(
        f"output:\n  pendientes_cambio_estado: '{ruta_cfg.as_posix()}'\n",
        encoding="utf-8",
    )
    cfg = Config(config_path=str(yaml_path))

    api_data = {"response": {"docs": [{"ige": 1, "estado": "DESIGNADA"}]}}
    json_path = tmp_path / "out.json"
    json_path.write_text(json.dumps(api_data), encoding="utf-8")
    scraper = MagicMock()
    scraper.fetch_all_records.return_value = api_data
    scraper.save_to_json.return_value = str(json_path)
    scraper.__enter__ = MagicMock(return_value=scraper)
    scraper.__exit__ = MagicMock(return_value=None)

    pipeline = ScrapingPipeline(config=cfg, scraper=scraper, db_path=db_path)
    assert pipeline.run("MERLO", detectar_cambios=True) == 0
    assert ruta_cfg.exists()
    assert not (tmp_path / "pendientes_cambio_estado.txt").exists()
