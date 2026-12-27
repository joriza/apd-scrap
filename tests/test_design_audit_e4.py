"""Tests E4 (S4 / H6, H7, H8, H14): dominio limpio y duplicaciones."""

from __future__ import annotations

import ast
import json
import logging
import subprocess
import sys
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent


# --- H7: dominio puro, embudo sin docentes/yaml ---------------------------


def test_dominio_contiene_vigencia_y_docentes_las_reexporta():
    from apd_scrap import docentes, dominio

    assert callable(dominio._aplica_rango)
    assert callable(dominio.vigente_en)
    assert docentes.vigente_en is dominio.vigente_en
    assert docentes._aplica_rango is dominio._aplica_rango

    rangos = [{"modo": "incluir", "desde": "02-10", "hasta": "12-15"}]
    assert dominio.vigente_en(rangos, date(2027, 6, 1)) is True
    assert dominio.vigente_en(rangos, date(2027, 12, 20)) is False

    fuente = (ROOT / "apd_scrap" / "dominio.py").read_text(encoding="utf-8")
    arbol = ast.parse(fuente)
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            assert all(not a.name.startswith("apd_scrap") for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            assert nodo.module is None or not nodo.module.startswith("apd_scrap")


def test_embudo_importa_vigencia_desde_dominio_sin_docentes_ni_yaml():
    from apd_scrap import dominio, embudo

    assert embudo.vigente_en is dominio.vigente_en

    fuente = (ROOT / "apd_scrap" / "embudo.py").read_text(encoding="utf-8")
    arbol = ast.parse(fuente)
    modulos: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            modulos.extend(a.name for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            modulos.append(nodo.module)
    assert "apd_scrap.docentes" not in modulos
    assert "yaml" not in modulos

    codigo = "import sys; import apd_scrap.embudo; print('apd_scrap.docentes' in sys.modules)"
    salida = subprocess.check_output([sys.executable, "-c", codigo], cwd=ROOT, text=True).strip()
    assert salida == "False"


# --- H6: iges_con_cambio_estado único + escritura por repositorio ---------


def test_iges_con_cambio_estado_existe_una_sola_vez_y_conserva_comportamiento():
    from apd_scrap import dominio, pipeline, pipeline_core, stateful

    assert stateful.iges_con_cambio_estado is dominio.iges_con_cambio_estado
    assert pipeline_core.iges_con_cambio_estado is dominio.iges_con_cambio_estado
    assert pipeline.iges_con_cambio_estado is dominio.iges_con_cambio_estado

    previos = {1: "Publicada", 2: "Publicada", 3: "Publicada"}
    docs = [
        {"ige": 3, "estado": "Anulada"},
        {"ige": 1, "estado": "Designada"},
        {"ige": 2, "estado": "Publicada"},
        {"ige": 4, "estado": "Publicada"},
        {"ige": 1, "estado": "Designada"},
        {"ige": 5, "estado": ""},
    ]
    assert dominio.iges_con_cambio_estado(previos, docs) == [1, 3]


def test_volcar_a_tabla_escribe_por_oferta_repository(monkeypatch):
    from apd_scrap import stateful

    guardado: dict[str, object] = {}

    class _FakeRepo:
        def __init__(self, db):
            self.db = db

        def estados_vigentes(self):
            return {1: "Publicada"}

        def save_ofertas(self, docs, distrito):
            guardado["docs"] = docs
            guardado["distrito"] = distrito
            return len(docs)

        def clasificar_cambios_estado(self, cambiados, ahora):
            guardado["cambiados"] = cambiados
            return [], []

    class _DbSinSave:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def initialize_schema(self):
            pass

        def populate_estados(self):
            pass

        def save_ofertas(self, *a, **k):
            raise AssertionError("volcar_a_tabla no debe llamar db.save_ofertas")

    monkeypatch.setattr(stateful, "OfertaRepository", _FakeRepo)
    docs = [{"ige": 1, "estado": "Anulada"}]
    res = stateful.volcar_a_tabla(lambda: _DbSinSave(), {"MERLO": docs}, ["MERLO"])

    assert guardado == {"docs": docs, "distrito": "MERLO", "cambiados": [1]}
    assert res["guardados"]["MERLO"] == 1
    assert res["cambiados"]["MERLO"] == [1]


# --- H8: config_informe reutiliza materias_de_oblea -----------------------


def test_config_informe_cuenta_materias_de_oblea_normalizadas():
    from apd_scrap.config_informe import mensaje_configuracion
    from apd_scrap.docentes import Docente

    docente = Docente(nombre="Ana", distritos=["MERLO"], chat_id=1)
    filas = [
        {"cargoarea": " *ra "},
        {"cargoarea": "*RA"},
        {"cargoarea": " nti"},
        {"cargoarea": "   "},
        {"cargoarea": None},
        "fila-ilegible",
    ]
    msg = mensaje_configuracion(docente, filas, anio_oblea="2026")
    assert "Asignaturas autorizadas (oblea 2026): 2" in msg


# --- H14: ruta base de obleas en Config e inyectada -----------------------


def test_config_expone_oblea_dir_con_default_y_override_env(monkeypatch, tmp_path):
    from apd_scrap.config import Config

    monkeypatch.delenv("APD_OBLEA_DIR", raising=False)
    base = Config(config_path=str(tmp_path / "inexistente.yaml"))
    assert base.get("oblea_dir") == "docentes/obleas"

    monkeypatch.setenv("APD_OBLEA_DIR", str(tmp_path / "obleas_env"))
    con_env = Config(config_path=str(tmp_path / "inexistente.yaml"))
    assert con_env.get("oblea_dir") == str(tmp_path / "obleas_env")


def _config_con_oblea_dir(tmp_path, base: Path):
    from apd_scrap.config import Config

    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        f"oblea_anio: 2026\noblea_dir: {json.dumps(str(base))}\n",
        encoding="utf-8",
    )
    return Config(config_path=str(cfg_path))


def _escribir_oblea(base: Path, slug: str, anio: str, filas: list[dict]):
    base.mkdir(parents=True, exist_ok=True)
    (base / f"{slug}-{anio}.json").write_text(
        json.dumps({"anio": int(anio), "filas": filas}), encoding="utf-8"
    )


def test_main_informe_usa_oblea_dir_de_config_independiente_del_cwd(monkeypatch, tmp_path):
    import main as main_mod
    from apd_scrap.docentes import Docente

    cwd = tmp_path / "cwd_sin_obleas"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.delenv("APD_OBLEA_DIR", raising=False)

    base = tmp_path / "obleas_configuradas"
    _escribir_oblea(
        base,
        "ana",
        "2026",
        [{"cargoarea": " *ra "}, {"cargoarea": "NTI"}],
    )
    config = _config_con_oblea_dir(tmp_path, base)
    docente = Docente(nombre="Ana", distritos=["MERLO"], chat_id=111)
    enviados: list[str] = []

    def fake_enviar(self, texto):
        enviados.append(texto)
        return True

    with (
        patch("apd_scrap.docentes.cargar_docentes", return_value=[docente]),
        patch("apd_scrap.notificador.Notificador.enviar_texto", new=fake_enviar),
    ):
        assert (
            main_mod._ejecutar_informe_config("docentes", None, config, logging.getLogger("t")) == 0
        )

    assert len(enviados) == 1
    assert "Asignaturas autorizadas (oblea 2026): 2" in enviados[0]


def test_listener_usa_oblea_dir_inyectado_independiente_del_cwd(monkeypatch, tmp_path):
    from apd_scrap.docentes import Docente
    from apd_scrap.listener import TelegramListener

    cwd = tmp_path / "cwd_sin_obleas"
    cwd.mkdir()
    monkeypatch.chdir(cwd)

    base = tmp_path / "obleas_listener"
    _escribir_oblea(base, "ana", "2026", [{"cargoarea": "*RA"}])
    docente = Docente(nombre="Ana", distritos=["MERLO"], chat_id=111)
    listener = TelegramListener(
        "TOKEN-FAKE",
        [docente],
        oblea_anio="2026",
        oblea_dir=str(base),
    )
    msg = listener._configuracion_para(docente)
    assert "Asignaturas autorizadas (oblea 2026): 1" in msg


def test_pipeline_docentes_usa_oblea_dir_de_config_independiente_del_cwd(monkeypatch, tmp_path):
    from apd_scrap.docentes import Docente
    from apd_scrap.pipeline import ScrapingPipeline

    cwd = tmp_path / "cwd_sin_obleas"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.delenv("APD_OBLEA_DIR", raising=False)

    base = tmp_path / "obleas_pipeline"
    _escribir_oblea(base, "ana", "2026", [{"cargoarea": "*RA"}])
    config = _config_con_oblea_dir(tmp_path, base)
    docente = Docente(
        nombre="Ana",
        distritos=["MERLO"],
        chat_id=1,
        materias=["*RA"],
        materias_modo="incluir",
    )

    scraper = MagicMock()
    scraper.__enter__.return_value = scraper
    scraper.__exit__.return_value = None
    scraper.fetch_all_records.return_value = {
        "response": {
            "docs": [
                {
                    "ige": 100,
                    "estado": "Publicada",
                    "areaincumbencia": "*RA",
                    "escuela": "ESC",
                    "domiciliodesempeno": "DOM",
                    "supl_revista": "S",
                    "lunes": "08:00",
                    "martes": "",
                    "miercoles": "",
                    "jueves": "",
                    "viernes": "",
                    "sabado": "",
                    "timestamp": "2026-10-30T00:00:00Z",
                }
            ]
        }
    }
    rutas: list[Path] = []

    def fake_cargar_filas(ruta):
        rutas.append(Path(ruta))
        return []

    with patch("apd_scrap.escalafon.cargar_filas_oblea", side_effect=fake_cargar_filas):
        p = ScrapingPipeline(config=config, scraper=scraper)
        p.run_lectura_docentes([docente], enviar=False)

    assert rutas
    assert rutas[0] == base / "ana-2026.json"
