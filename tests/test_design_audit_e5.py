"""Tests de la etapa E5 (S5: H9, H10, H13)."""

import logging
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from openpyxl import load_workbook

from apd_scrap.config import Config
from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.database.schema import COLUMNAS, COLUMNAS_POSTULANTES
from apd_scrap.exporters.excel_exporter import ExcelExporter
from apd_scrap.exceptions import ExportError
from apd_scrap.listener import TelegramListener
from apd_scrap.utils import telegram
from apd_scrap.utils.ssl_adapter import CIPHERS, CustomHttpAdapter


# ---------------------------------------------------------------------------
# H9 - ExcelExporter configurado por Config, columnas reales y except acotado
# ---------------------------------------------------------------------------


def _config_yaml(tmp_path: Path, *, batch_size: int, output_dir: str) -> str:
    ruta = tmp_path / "config.yaml"
    ruta.write_text(
        "database:\n"
        f"  batch_size: {batch_size}\n"
        "output:\n"
        f"  directory: '{output_dir}'\n",
        encoding="utf-8",
    )
    return str(ruta)


class _FuenteFake:
    """Fuente paginada mínima que registra los límites pedidos."""

    def __init__(self, filas_ofertas=None, filas_postulantes=None, error=None):
        self.filas_ofertas = filas_ofertas or []
        self.filas_postulantes = filas_postulantes or []
        self.error = error
        self.limites: list[int] = []

    def get_count(self, table_name="ofertas"):
        if self.error is not None:
            raise self.error
        return len(self.filas_ofertas if table_name == "ofertas" else self.filas_postulantes)

    def get_all_ofertas_paginated(self, offset=0, limit=1000):
        self.limites.append(limit)
        return self.filas_ofertas[offset : offset + limit]

    def get_all_postulantes_paginated(self, offset=0, limit=1000):
        self.limites.append(limit)
        return self.filas_postulantes[offset : offset + limit]


def test_h9_exporter_usa_batch_size_y_output_dir_de_config(tmp_path):
    out_dir = tmp_path / "salida"
    out_dir.mkdir()
    cfg = Config(config_path=_config_yaml(tmp_path, batch_size=2, output_dir=str(out_dir)))
    filas = [{"ige": i, "estado": "Publicada"} for i in range(5)]
    fuente = _FuenteFake(filas_ofertas=filas)
    exporter = ExcelExporter(fuente, config=cfg)

    assert exporter.batch_size == 2
    salida = exporter.export_data("ofertas")

    assert Path(salida).parent == out_dir
    assert fuente.limites and all(limite == 2 for limite in fuente.limites)


def test_h9_metadatos_usan_columnas_reales_del_esquema(tmp_path):
    cfg = Config(config_path=_config_yaml(tmp_path, batch_size=100, output_dir=str(tmp_path)))
    with DatabaseConnection(str(tmp_path / "e5.db")) as db:
        db.initialize_schema()
        exporter = ExcelExporter(db, config=cfg)
        salida = exporter.export_data(
            export_type="both", output_path=str(tmp_path / "datos.xlsx")
        )

    wb = load_workbook(salida)
    try:
        hoja = wb["Metadatos"]
        valores = {
            hoja.cell(row=f, column=1).value: hoja.cell(row=f, column=2).value
            for f in range(1, hoja.max_row + 1)
        }
    finally:
        wb.close()

    assert valores["Columnas Tabla Ofertas"] == len(COLUMNAS)
    assert valores["Columnas Tabla Postulantes"] == len(COLUMNAS_POSTULANTES)


def test_h9_error_de_programacion_no_se_convierte_en_export_error(tmp_path):
    out_dir = tmp_path / "salida"
    out_dir.mkdir()
    cfg = Config(config_path=_config_yaml(tmp_path, batch_size=10, output_dir=str(out_dir)))
    fuente = _FuenteFake(error=RuntimeError("bug interno"))
    exporter = ExcelExporter(fuente, config=cfg)

    with pytest.raises(RuntimeError, match="bug interno"):
        exporter.export_data("ofertas")


def test_h9_error_de_escritura_sigue_siendo_export_error(tmp_path, monkeypatch):
    out_dir = tmp_path / "salida"
    out_dir.mkdir()
    cfg = Config(config_path=_config_yaml(tmp_path, batch_size=10, output_dir=str(out_dir)))
    fuente = _FuenteFake(filas_ofertas=[{"ige": 1}])
    exporter = ExcelExporter(fuente, config=cfg)

    def boom(*args, **kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr("apd_scrap.exporters.excel_exporter.Workbook.save", boom)
    with pytest.raises(ExportError):
        exporter.export_data("ofertas")


# ---------------------------------------------------------------------------
# H10 - ciphers inyectables y wiring de Config.ssl.ciphers
# ---------------------------------------------------------------------------


@patch("apd_scrap.utils.ssl_adapter.create_urllib3_context")
@patch("apd_scrap.utils.ssl_adapter.HTTPAdapter.init_poolmanager")
def test_h10_custom_adapter_default_preserva_constante(
    mock_super, mock_create_context
):
    mock_create_context.return_value = Mock()
    adapter = CustomHttpAdapter()
    mock_create_context.reset_mock()
    adapter.init_poolmanager(connections=1, maxsize=1)
    assert mock_create_context.call_args.kwargs["ciphers"] == CIPHERS


@patch("apd_scrap.utils.ssl_adapter.create_urllib3_context")
@patch("apd_scrap.utils.ssl_adapter.HTTPAdapter.init_poolmanager")
def test_h10_custom_adapter_acepta_ciphers_inyectados(mock_super, mock_create_context):
    mock_create_context.return_value = Mock()
    adapter = CustomHttpAdapter(ciphers="ECDHE-RSA-AES256-GCM-SHA384")
    adapter.init_poolmanager(connections=1, maxsize=1)
    assert mock_create_context.call_args.kwargs["ciphers"] == "ECDHE-RSA-AES256-GCM-SHA384"


def test_h10_scraper_inyecta_ciphers_de_config(tmp_path):
    from apd_scrap.scrapers.apd_scraper import APDScraper

    ruta = tmp_path / "config.yaml"
    ruta.write_text(
        "ssl:\n  ciphers: 'ECDHE-RSA-AES256-GCM-SHA384'\n", encoding="utf-8"
    )
    cfg = Config(config_path=str(ruta), env_path=str(tmp_path / "no.env"))
    with patch("apd_scrap.scrapers.apd_scraper.CustomHttpAdapter") as mock_adapter:
        scraper = APDScraper(config=cfg)
        try:
            assert mock_adapter.called
            assert mock_adapter.call_args.kwargs["ciphers"] == "ECDHE-RSA-AES256-GCM-SHA384"
        finally:
            scraper.close()


# ---------------------------------------------------------------------------
# H13 - transporte Telegram comun con sesion inyectable
# ---------------------------------------------------------------------------


class _RespuestaFake:
    def __init__(self, datos):
        self._datos = datos

    def json(self):
        return self._datos

    def raise_for_status(self):
        pass


class _SesionFake:
    def __init__(self, respuesta=None):
        self.llamadas = []
        self._respuesta = respuesta or {"ok": True, "result": []}

    def post(self, url, **kwargs):
        self.llamadas.append(("POST", url, kwargs))
        return _RespuestaFake(self._respuesta)

    def get(self, url, **kwargs):
        self.llamadas.append(("GET", url, kwargs))
        return _RespuestaFake(self._respuesta)


def test_h13_send_mensaje_usa_sesion_inyectada_y_timeout(tmp_path):
    sesion = _SesionFake({"ok": True, "result": {}})
    ok = telegram.send_mensaje(
        "hola", 42, token="tok", timeout=7, session=sesion
    )
    assert ok is True
    assert len(sesion.llamadas) == 1
    metodo, url, kwargs = sesion.llamadas[0]
    assert metodo == "POST"
    assert url.endswith("/bot tok/sendMessage".replace(" ", ""))
    assert kwargs["timeout"] == 7
    assert kwargs["data"] == {"chat_id": 42, "text": "hola"}


def test_h13_send_document_usa_sesion_inyectada(tmp_path):
    pdf = tmp_path / "informe.pdf"
    pdf.write_bytes(b"%PDF")
    sesion = _SesionFake({"ok": True, "result": {}})
    ok = telegram.send_document(
        pdf, 42, "cap", token="tok", timeout=9, session=sesion
    )
    assert ok is True
    metodo, url, kwargs = sesion.llamadas[0]
    assert metodo == "POST"
    assert url.endswith("/bot tok/sendDocument".replace(" ", ""))
    assert kwargs["timeout"] == 9
    assert kwargs["files"]["document"][0] == "informe.pdf"


def test_h13_listener_usa_transporte_comun_para_updates_y_comandos():
    sesion = _SesionFake({"ok": True, "result": []})
    listener = TelegramListener(
        "tok",
        [],
        logger=logging.getLogger("test.e5"),
        session=sesion,
    )
    assert listener._get_updates() == []
    listener.registrar_comandos()

    metodos = [(m, url.rsplit("/", 1)[-1]) for m, url, _ in sesion.llamadas]
    assert metodos == [
        ("GET", "getUpdates"),
        ("POST", "setMyCommands"),
    ]
    _, _, kwargs_updates = sesion.llamadas[0]
    assert kwargs_updates["params"]["timeout"] == 25
    _, _, kwargs_cmds = sesion.llamadas[1]
    assert kwargs_cmds["json"]["commands"]
