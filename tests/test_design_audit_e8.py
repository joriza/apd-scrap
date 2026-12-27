"""Tests de la etapa E8 de la auditoría de diseño (S8 / H19, H20)."""

from __future__ import annotations

import logging
import sqlite3
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent

METODOS_MUERTOS = (
    "format_numeric_columns",
    "format_date_columns",
    "add_filter_and_sort",
    "highlight_alternate_rows",
    "create_summary_row",
)


# --- H20: main.py importa los helpers desde apd_scrap.docentes ---


def test_main_no_importa_slug_ni_ruta_desde_listener():
    fuente = (ROOT / "main.py").read_text(encoding="utf-8")
    assert "from apd_scrap.listener import slug_docente" not in fuente
    assert "from apd_scrap.listener import ruta_oblea_docente" not in fuente
    assert "from apd_scrap.docentes import slug_docente" in fuente
    assert "from apd_scrap.docentes import ruta_oblea_docente" in fuente


def test_filter_docente_usa_slug_de_docentes_sin_listener(monkeypatch):
    import apd_scrap.listener as listener_mod
    import main as main_mod

    def prohibido(*args, **kwargs):
        raise AssertionError("main no debe usar apd_scrap.listener para slug_docente")

    monkeypatch.setattr(listener_mod, "slug_docente", prohibido)
    docente = type("D", (), {"nombre": "José Pérez"})()
    resultado = main_mod._filtrar_docente(
        cast("Any", [docente]), "jose-perez", logging.getLogger("test_e8")
    )
    assert resultado == [docente]


def test_informe_config_usa_ruta_oblea_de_docentes_sin_listener(monkeypatch, tmp_path):
    import apd_scrap.config_informe as config_informe
    import apd_scrap.docentes as docentes_mod
    import apd_scrap.escalafon as escalafon_mod
    import apd_scrap.listener as listener_mod
    import apd_scrap.notificador as notificador_mod
    import main as main_mod

    def prohibido(*args, **kwargs):
        raise AssertionError("main no debe usar apd_scrap.listener para ruta_oblea_docente")

    llamadas = []

    def ruta_fake(nombre, anio, base=None):
        llamadas.append((nombre, anio, base))
        return tmp_path / "oblea.json"

    monkeypatch.setattr(listener_mod, "ruta_oblea_docente", prohibido)
    monkeypatch.setattr(docentes_mod, "ruta_oblea_docente", ruta_fake)
    docente = type("D", (), {"nombre": "José Pérez", "chat_id": 1})()
    monkeypatch.setattr(docentes_mod, "cargar_docentes", lambda _d: [docente])
    monkeypatch.setattr(escalafon_mod, "cargar_filas_oblea", lambda _p: [])
    monkeypatch.setattr(config_informe, "mensaje_configuracion", lambda *a, **k: "msg")

    class _NotificadorFake:
        def __init__(self, **kwargs):
            pass

        def enviar_texto(self, mensaje):
            return True

    monkeypatch.setattr(notificador_mod, "Notificador", _NotificadorFake)

    class _ConfigFake:
        def get(self, clave, default=None):
            return {
                "oblea_anio": 2026,
                "oblea_dir": "obleas",
                "traslados_activos": False,
            }.get(clave, default)

    codigo = main_mod._ejecutar_informe_config(
        "docentes", None, cast("Any", _ConfigFake()), logging.getLogger("test_e8")
    )
    assert codigo == 0
    assert llamadas == [("José Pérez", "2026", "obleas")]


# --- H19: código muerto de formatters eliminado ---


def test_formatter_no_tiene_metodos_muertos():
    from apd_scrap.exporters.formatters import ExcelFormatter

    fuente = (ROOT / "apd_scrap" / "exporters" / "formatters.py").read_text(encoding="utf-8")
    for nombre in METODOS_MUERTOS:
        assert not hasattr(ExcelFormatter, nombre)
        assert f"def {nombre}" not in fuente


def test_formatter_conserva_metodos_usados():
    from openpyxl import Workbook

    from apd_scrap.exporters.formatters import ExcelFormatter

    fmt = ExcelFormatter()
    wb = Workbook()
    ws = cast("Any", wb.active)
    ws.append(["Nombre", "Valor"])
    ws.append(["Ana", "1234"])
    ws.append(["Beto", "56"])

    fmt.format_headers(ws, "Ofertas")
    assert ws.title == "Ofertas"
    assert ws.freeze_panes == "A2"
    assert ws["A1"].font.bold is True

    fmt.auto_adjust_columns(ws)
    assert ws.column_dimensions["A"].width >= 7

    ws_summary = wb.create_sheet("Resumen")
    ws_summary.append(["Resumen"])
    ws_summary.append([])
    ws_summary.append(["Categoría", "Total"])
    fmt.format_summary_headers(ws_summary)
    assert ws_summary["A1"].font.bold is True

    ws_meta = wb.create_sheet("Metadatos")
    ws_meta.append(["Metadatos"])
    ws_meta.append([])
    ws_meta.append(["Campo", "Valor"])
    fmt.format_metadata_headers(ws_meta)
    assert ws_meta["A1"].font.bold is True
    wb.close()


# --- H19: scripts que escriben en BD con base temporal y carga común ---


def _crear_db(path: Path) -> None:
    from apd_scrap.database.connection import DatabaseConnection

    with DatabaseConnection(str(path)) as db:
        db.initialize_schema()
        db.save_ofertas(
            [{"ige": 4000000, "estado": "DESIGNADA", "descdistrito": "MERLO"}],
            distrito="MERLO",
        )


def test_actualizar_postulantes_happy_path_en_db_temporal(tmp_path, monkeypatch, cargar_script):
    db_path = tmp_path / "temporal.db"
    _crear_db(db_path)
    modulo = cargar_script("actualizar_postulantes")
    monkeypatch.chdir(tmp_path)
    cerrado = {"n": 0}

    class _ScraperFake:
        def fetch_postulantes(self, ige):
            assert ige == 4000000
            return {"response": {"docs": [{"ige": ige, "cuil": "20123456789", "designado": "N"}]}}

        def close(self):
            cerrado["n"] += 1

    monkeypatch.setattr(modulo, "APDScraper", _ScraperFake)
    monkeypatch.setattr(modulo.time, "sleep", lambda _s: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["actualizar_postulantes.py", "--ige-minimo", "1", "--db", str(db_path)],
    )

    assert modulo.main() == 0
    assert cerrado["n"] == 1
    assert not (tmp_path / "data" / "apd.db").exists()
    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 1
        assert con.execute("SELECT ige FROM postulantes_congelado").fetchall() == [(4000000,)]
    finally:
        con.close()


def test_actualizar_postulantes_error_devuelve_1_sin_modificar_db(
    tmp_path, monkeypatch, cargar_script
):
    db_path = tmp_path / "temporal.db"
    _crear_db(db_path)
    modulo = cargar_script("actualizar_postulantes")
    monkeypatch.chdir(tmp_path)
    cerrado = {"n": 0}

    class _ScraperFalla:
        def fetch_postulantes(self, ige):
            raise RuntimeError("API caída")

        def close(self):
            cerrado["n"] += 1

    monkeypatch.setattr(modulo, "APDScraper", _ScraperFalla)
    monkeypatch.setattr(modulo.time, "sleep", lambda _s: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["actualizar_postulantes.py", "--ige-minimo", "1", "--db", str(db_path)],
    )

    assert modulo.main() == 1
    assert cerrado["n"] == 1
    assert not (tmp_path / "data" / "apd.db").exists()
    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT COUNT(*) FROM postulantes").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM postulantes_congelado").fetchone()[0] == 0
        assert con.execute("SELECT estado FROM ofertas WHERE ige=4000000").fetchone()[0] == (
            "DESIGNADA"
        )
    finally:
        con.close()


def test_reparar_ufffd_happy_path_en_db_temporal(tmp_path, monkeypatch, cargar_script):
    from apd_scrap.database.connection import DatabaseConnection

    db_path = tmp_path / "temporal.db"
    with DatabaseConnection(str(db_path)) as db:
        db.initialize_schema()
        db.save_ofertas(
            [
                {
                    "ige": 4000000,
                    "estado": "Publicada",
                    "descdistrito": "MERLO",
                    "descripcioncargo": "Secund\ufffdria",
                }
            ],
            distrito="MERLO",
        )

    modulo = cargar_script("reparar_ufffd_ventana")
    monkeypatch.chdir(tmp_path)
    salidas = []

    class _ScraperFake:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            salidas.append("cerrado")
            return False

        def fetch_all_records(self, distrito, ige_minimo=0):
            assert distrito == "MERLO"
            assert ige_minimo == 3793999
            return {
                "response": {
                    "docs": [
                        {
                            "ige": 4000000,
                            "estado": "Publicada",
                            "descdistrito": "MERLO",
                            "descripcioncargo": "Secundaria",
                        }
                    ]
                }
            }

    monkeypatch.setattr(modulo, "APDScraper", _ScraperFake)
    monkeypatch.setattr(
        sys,
        "argv",
        ["reparar_ufffd_ventana.py", "MERLO", "3793999", str(db_path)],
    )

    assert modulo.main() == 0
    assert salidas == ["cerrado"]
    assert not (tmp_path / "apd.db").exists()
    con = sqlite3.connect(db_path)
    try:
        assert (
            con.execute("SELECT descripcioncargo FROM ofertas WHERE ige=4000000").fetchone()[0]
            == "Secundaria"
        )
    finally:
        con.close()


def test_reparar_ufffd_api_vacia_devuelve_1_sin_modificar_db(tmp_path, monkeypatch, cargar_script):
    db_path = tmp_path / "temporal.db"
    _crear_db(db_path)
    modulo = cargar_script("reparar_ufffd_ventana")
    monkeypatch.chdir(tmp_path)

    class _ScraperVacio:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def fetch_all_records(self, distrito, ige_minimo=0):
            return None

    monkeypatch.setattr(modulo, "APDScraper", _ScraperVacio)
    monkeypatch.setattr(
        sys,
        "argv",
        ["reparar_ufffd_ventana.py", "MERLO", "3793999", str(db_path)],
    )

    assert modulo.main() == 1
    assert not (tmp_path / "apd.db").exists()
    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT COUNT(*) FROM ofertas").fetchone()[0] == 1
        assert con.execute("SELECT estado FROM ofertas WHERE ige=4000000").fetchone()[0] == (
            "DESIGNADA"
        )
    finally:
        con.close()
