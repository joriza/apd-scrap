"""Tests del Bloque A de la auditoría de diseño (A1–A14)."""

import json
import logging
import sqlite3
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


# --- A2: fetch_postulantes combina idoferta y designado --------------------


def _scraper_postulantes_fake(monkeypatch, tmp_path):
    from apd_scrap.scrapers.apd_scraper import APDScraper

    monkeypatch.chdir(tmp_path)
    llamadas = []

    class RespuestaFake:
        content = b'{"response": {"numFound": 0, "docs": []}}'

        def raise_for_status(self):
            return None

    class SesionFake:
        def get(self, url, params=None, timeout=None):
            llamadas.append(dict(params or {}))
            return RespuestaFake()

    from typing import Any, cast

    scraper = APDScraper(config=Config())
    scraper._postulantes_session = cast("Any", SesionFake())
    scraper.rate_limiter_postulantes = cast("Any", None)
    return scraper, llamadas


def test_a2_fetch_postulantes_sin_designado_conserva_fq(monkeypatch, tmp_path):
    scraper, llamadas = _scraper_postulantes_fake(monkeypatch, tmp_path)
    scraper.fetch_postulantes(123)
    assert llamadas[0]["fq"] == "idoferta:123"


def test_a2_fetch_postulantes_combina_idoferta_y_designado(monkeypatch, tmp_path):
    scraper, llamadas = _scraper_postulantes_fake(monkeypatch, tmp_path)
    scraper.fetch_postulantes(123, designado="S")
    assert llamadas[0]["fq"] == "idoferta:123 AND designado:S"


# --- A8: embudo no muta la fila de entrada --------------------------------


def _fila_ilegible():
    return {
        "ige": 1,
        "areaincumbencia": "X",
        "escuela": "0071DM0467",
        "lunes": "horario roto",
        "martes": "",
        "miercoles": "",
        "jueves": "",
        "viernes": "",
        "sabado": "",
    }


def test_a8_evaluar_no_muta_dict_de_entrada():
    from apd_scrap.embudo import evaluar

    fila = _fila_ilegible()
    cand, elegidos, _causas = evaluar([fila], autorizadas={"X"})
    assert "_horario_ilegible" not in fila
    assert cand[0]["_horario_ilegible"] is True
    assert elegidos == [(1, "0071DM0467", {})]


def test_a8_evaluar_acepta_sqlite3_row_ilegible():
    import sqlite3

    from apd_scrap.embudo import evaluar

    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    columnas = [
        "ige",
        "areaincumbencia",
        "escuela",
        "iniciooferta",
        "finoferta",
        "lunes",
        "martes",
        "miercoles",
        "jueves",
        "viernes",
        "sabado",
    ]
    con.execute(f"CREATE TABLE ofertas ({', '.join(columnas)})")
    con.execute(
        "INSERT INTO ofertas VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (1, "X", "0071DM0467", None, None, "horario roto", "", "", "", "", ""),
    )
    fila = con.execute("SELECT * FROM ofertas").fetchone()
    cand, elegidos, _causas = evaluar([fila], autorizadas={"X"})
    assert isinstance(cand[0], dict)
    assert cand[0]["_horario_ilegible"] is True
    assert elegidos == [(1, "0071DM0467", {})]
    con.close()


# --- A9: timeout multi-docente retorna 1 y notifica -----------------------


def test_a9_timeout_multi_docente_retorna_1_y_notifica(monkeypatch, tmp_path):
    from unittest.mock import patch

    from apd_scrap.exceptions import TimeoutCorridaError

    monkeypatch.chdir(tmp_path)
    avisos = []

    class NotifFake:
        def __init__(self, logger=None, chat_id=None):
            self.chat_id = chat_id

        def timeout_corrida(self, minutos, distrito):
            avisos.append((self.chat_id, distrito))
            return True

    class Doc:
        nombre = "A"
        distritos = ["MERLO"]
        chat_id = 11
        archivo = "1-a.yaml"
        materias = []
        materias_modo = "incluir"
        horarios_ocupados = {}
        escuela_actual = None
        escuelas_excluidas = []

    class GuardiaFake:
        max_seg = 60

        def verificar(self):
            raise TimeoutCorridaError("timeout")

    scraper = MagicMock()
    scraper.__enter__ = MagicMock(return_value=scraper)
    scraper.__exit__ = MagicMock(return_value=None)

    from typing import Any, cast

    with patch("apd_scrap.notificador.Notificador", NotifFake):
        p = ScrapingPipeline(scraper=scraper)
        p._guardia_corrida = cast("Any", lambda: GuardiaFake())
        rc = p.run_lectura_docentes([Doc()], enviar=True)
    assert rc == 1
    assert avisos == [(11, "MERLO")]


# --- A4: lecturas críticas de repositorio levantan DatabaseError -----------


class _DbFalla:
    def connect(self):
        raise sqlite3.OperationalError("boom")


def test_a4_lecturas_criticas_levantan_database_error():
    import pytest

    from apd_scrap.database.repositories import OfertaRepository, PostulanteRepository
    from apd_scrap.exceptions import DatabaseError

    repo = OfertaRepository(_DbFalla())
    with pytest.raises(DatabaseError):
        repo.estados_vigentes()
    with pytest.raises(DatabaseError):
        repo.get_all_ofertas_paginated()
    with pytest.raises(DatabaseError):
        PostulanteRepository(_DbFalla()).get_all_postulantes_paginated()


def test_a4_connection_get_count_levanta_database_error():
    from unittest.mock import Mock, patch

    import pytest

    from apd_scrap.exceptions import DatabaseError

    mock_conn = Mock()
    mock_conn.cursor.side_effect = sqlite3.Error("Error simulado")
    mock_conn.__enter__ = Mock(return_value=mock_conn)
    mock_conn.__exit__ = Mock(return_value=None)
    with (
        patch("apd_scrap.database.connection.sqlite3.connect", return_value=mock_conn),
        DatabaseConnection(":memory:") as db,
        pytest.raises(DatabaseError),
    ):
        db.get_count()


def test_a4_lecturas_de_conveniencia_conservan_best_effort():
    from apd_scrap.database.repositories import OfertaRepository

    repo = OfertaRepository(_DbFalla())
    assert repo.get_distrito_count("MERLO") == 0
    assert repo.get_ofertas_paginated() == []
    assert repo.get_ganador_postulante(1) is None


# --- A11: retry valida parámetros al construirse ---------------------------


def test_a11_retry_valida_parametros():
    import pytest

    from apd_scrap.utils.retry import retry_conditionally, retry_with_backoff

    with pytest.raises(ValueError):
        retry_with_backoff(max_retries=0)
    with pytest.raises(ValueError):
        retry_with_backoff(max_retries=-1)
    with pytest.raises(ValueError):
        retry_with_backoff(backoff_factor=0)
    with pytest.raises(ValueError):
        retry_conditionally(lambda attempt, exc: True, max_retries=0)


# --- A13: validador robusto y con conexión cerrada -------------------------


def _con_validador():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE ofertas (ige INTEGER, estado TEXT, descdistrito TEXT)")
    con.execute("CREATE TABLE postulantes (ige INTEGER, designado TEXT)")
    return con


def test_a13_clasificar_estado_desconocido_no_revienta():
    from apd_scrap.validador import clasificar

    con = _con_validador()
    con.execute("INSERT INTO ofertas VALUES (9000100, 'Nueva', 'MERLO')")
    con.execute("INSERT INTO postulantes VALUES (9000100, 'N')")
    clase, detalle = clasificar(con, 9000100, "Nueva")
    assert clase == "NO_VERIFICABLE"
    assert "Nueva" in detalle
    con.close()


def test_a13_auditar_filtrado_solo_mira_el_distrito():
    from apd_scrap.validador import auditar_filtrado

    con = _con_validador()
    con.executemany(
        "INSERT INTO ofertas VALUES (?,?,?)",
        [(9000201, "Publicada", "MERLO"), (9000202, "Publicada", "MORON")],
    )
    con.executemany(
        "INSERT INTO postulantes VALUES (?,?)",
        [(9000201, "S"), (9000202, "S")],
    )
    rep = auditar_filtrado(con, "MERLO")
    assert [e["ige"] for e in rep["errores"]] == [9000201]
    assert rep["ok"] == 0
    assert "ok_iges" not in rep
    con.close()


def test_a13_main_cierra_conexion(monkeypatch):
    import sys

    import apd_scrap.validador as val

    cerrada = []

    class ConFake:
        def close(self):
            cerrada.append(True)

    rep_vacio = {
        "verificadas": 0,
        "ok": 0,
        "ok_iges": [],
        "errores": [],
        "revisar": [],
        "no_verificables": [],
    }
    monkeypatch.setattr(val.sqlite3, "connect", lambda *a, **k: ConFake())
    monkeypatch.setattr(val, "auditar", lambda con: rep_vacio)
    monkeypatch.setattr(sys, "argv", ["validador"])
    assert val.main() == 0
    assert cerrada == [True]


# --- A6: regla de materias autorizadas pura -------------------------------


def test_a6_autorizadas_para_reglas():
    from apd_scrap.database.schema import ASIGNATURAS_AUTORIZADAS
    from apd_scrap.embudo import autorizadas_para

    primera = sorted(ASIGNATURAS_AUTORIZADAS)[0]
    # incluir sin lista y sin oblea: piso global completo
    assert autorizadas_para([], "incluir", None) == set(ASIGNATURAS_AUTORIZADAS)
    # incluir con lista y sin oblea: intersección con el piso global
    assert autorizadas_para([primera, "NOEXISTE"], "incluir", None) == {primera}
    # excluir vacío sin oblea: sin incumbencias
    assert autorizadas_para([], "excluir", None) == set()
    # oblea define el piso: incluir con lista interseca con oblea
    assert autorizadas_para(["MTM"], "incluir", {"MTM", "LEN"}) == {"MTM"}
    # excluir con lista descuenta del piso de la oblea
    assert autorizadas_para(["MTM"], "excluir", {"MTM", "LEN"}) == {"LEN"}
    # incluir sin lista con oblea: piso de la oblea
    assert autorizadas_para([], "incluir", {"MTM"}) == {"MTM"}
    # warning sin oblea en excluir identifica al docente (multi-docente)
    avisos = []

    class LogFake(logging.Logger):
        def warning(self, mensaje, *args, **kwargs):
            avisos.append(mensaje % args if args else mensaje)

    assert autorizadas_para([], "excluir", None, log=LogFake("test"), docente="Ana") == set()
    assert "Ana" in avisos[0]


# --- A7: slug y ruta de oblea únicos ---------------------------------------


def test_a7_slug_y_ruta_oblea_unicos():
    from apd_scrap import listener
    from apd_scrap.docentes import ruta_oblea_docente, slug_docente
    from apd_scrap.pipeline_docentes import DocentesMixin

    assert listener.slug_docente is slug_docente
    assert listener.ruta_oblea_docente is ruta_oblea_docente
    assert slug_docente("José Pérez") == "jose-perez"
    assert str(ruta_oblea_docente("José Pérez", "2026")) == (
        str(__import__("pathlib").Path("docentes/obleas") / "jose-perez-2026.json")
    )
    assert not hasattr(DocentesMixin, "_slug_docente")


# --- A10: notificador inyectable y enviar_texto público --------------------


def test_a10_notificador_tiene_enviar_texto_publico():
    from unittest.mock import patch

    from apd_scrap.notificador import Notificador
    from apd_scrap.pipeline import Notificador as NotificadorPipeline

    assert NotificadorPipeline is Notificador

    with patch("apd_scrap.utils.telegram.send_mensaje", return_value=True) as mock_send:
        assert Notificador(chat_id=1).enviar_texto("hola") is True
    assert mock_send.call_count == 1


def test_a10_pipeline_inyecta_fabrica_de_notificador():
    creados = []

    class NotifFake:
        def __init__(self, logger=None, chat_id=None):
            creados.append(chat_id)

        def sin_ofertas(self, distrito):
            return True

        def vacio_global(self, distrito):
            return True

    scraper = MagicMock()
    scraper.fetch_all_records.return_value = None
    scraper.__enter__ = MagicMock(return_value=scraper)
    scraper.__exit__ = MagicMock(return_value=None)

    p = ScrapingPipeline(scraper=scraper, notificador_factory=NotifFake)
    assert p.run_lectura("MERLO", enviar=True) == 0
    assert creados == [None]


# --- A14: listener envía por el transporte común ---------------------------


def test_a14_listener_usa_transporte_comun_de_telegram():
    from unittest.mock import patch

    from apd_scrap.docentes import Docente
    from apd_scrap.listener import TelegramListener

    docente = Docente(nombre="A", distritos=["MERLO"], chat_id=55)
    listener = TelegramListener(bot_token="tok", docentes=[docente])
    con_transporte = []
    con_post_directo = []

    def fake_send(texto, chat_id, token=None):
        con_transporte.append((texto, chat_id, token))
        return True

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"ok": True}

    def fake_post(*a, **k):
        con_post_directo.append(1)
        return Resp()

    with (
        patch("apd_scrap.utils.telegram.send_mensaje", side_effect=fake_send),
        patch("apd_scrap.listener.requests.post", side_effect=fake_post),
    ):
        assert listener._send_message(55, "hola") is True
    assert con_transporte == [("hola", 55, "tok")]
    assert con_post_directo == []


def test_a12_metadatos_excel_usan_version_texto(tmp_path):
    from openpyxl import load_workbook

    from apd_scrap.exporters.excel_exporter import ExcelExporter

    db_path = str(tmp_path / "v.db")
    with DatabaseConnection(db_path) as db:
        db.initialize_schema()
        db.populate_asignaturas()
        exporter = ExcelExporter(db)
        salida = exporter.export_data(export_type="ofertas", output_path=str(tmp_path / "v.xlsx"))
    wb = load_workbook(salida)
    hoja = wb["Metadatos"]
    valores = [hoja.cell(row=f, column=2).value for f in range(1, hoja.max_row + 1)]
    assert version_texto() in valores
