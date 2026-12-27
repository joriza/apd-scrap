"""Tests de suspensión global de envíos (feature suspension-global-envios).

Cubre S2 (config), S3 (precedencia global pisa particular), S4 (aviso único
por corrida), S5 (suspensión por docente intacta) y los 6 casos de S6 a
través de la interfaz pública (Config, cargar_docentes y pipeline).
"""

import logging
from unittest.mock import MagicMock, patch

import pytest

from apd_scrap.config import Config
from apd_scrap.docentes import Docente, cargar_docentes
from apd_scrap.exceptions import ConfigError
from apd_scrap.pipeline import ScrapingPipeline


def _config(tmp_path, contenido: str = "") -> Config:
    ruta = tmp_path / "config.yaml"
    ruta.write_text(contenido, encoding="utf-8")
    return Config(config_path=str(ruta))


def _doc(nombre="Docente A", chat_id=1, distritos=("MERLO",)) -> Docente:
    return Docente(nombre=nombre, chat_id=chat_id, distritos=list(distritos))


def _docs(ige_base=100, n=2):
    return [
        {
            "ige": ige_base + i,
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
        }
        for i in range(n)
    ]


def _scraper(por_distrito):
    fake = MagicMock()
    fake.__enter__.return_value = fake
    fake.__exit__.return_value = None
    fake.fetch_all_records.side_effect = lambda distrito, estado=None, ige_minimo=None: {
        "response": {"docs": por_distrito.get(distrito, [])}
    }
    return fake


def _escribir_docente(directorio, nombre_archivo, nombre, chat_id, activo=True):
    (directorio / nombre_archivo).write_text(
        f'nombre: "{nombre}"\n'
        f"chat_id: {chat_id}\n"
        f"distritos: [MERLO]\n"
        f"activo: {str(activo).lower()}\n",
        encoding="utf-8",
    )


@pytest.fixture
def pdf_patch():
    with patch("apd_scrap.reporte.generar_pdf", lambda *a, **k: None):
        yield


class TestConfigEnviosSuspendidos:
    def test_default_false(self, tmp_path):
        config = _config(tmp_path)
        assert config.get("envios_suspendidos") is False
        assert config.validate() is True

    @pytest.mark.parametrize(
        "yaml_content",
        [
            "envios_suspendidos: 'false'\n",
            "envios_suspendidos: 1\n",
            "envios_suspendidos: []\n",
        ],
    )
    def test_valor_no_booleano_error_claro(self, tmp_path, yaml_content):
        config = _config(tmp_path, yaml_content)
        with pytest.raises(ConfigError, match="envios_suspendidos debe ser booleano"):
            config.validate()

    @pytest.mark.parametrize("valor", ["true", "false"])
    def test_booleano_valido(self, tmp_path, valor):
        config = _config(tmp_path, f"envios_suspendidos: {valor}\n")
        assert config.validate() is True


class TestSuspensionGlobalPipeline:
    def test_a_default_false_funciona_igual_que_hoy(
        self, tmp_path, monkeypatch, pdf_patch, notificador_fake
    ):
        monkeypatch.chdir(tmp_path)
        config = _config(tmp_path)
        pipeline = ScrapingPipeline(
            config=config,
            scraper=_scraper({"MERLO": _docs()}),
            notificador_factory=notificador_fake,
        )
        rc = pipeline.run_lectura_docentes([_doc()], enviar=True)
        assert rc == 0
        assert notificador_fake.envios == [(1, "MERLO")]

    def test_c_global_true_docente_activo_no_envia(
        self, tmp_path, monkeypatch, pdf_patch, notificador_fake
    ):
        monkeypatch.chdir(tmp_path)
        config = _config(tmp_path, "envios_suspendidos: true\n")
        docente = Docente(nombre="Activo", chat_id=1, distritos=["MERLO"], activo=True)
        pipeline = ScrapingPipeline(
            config=config,
            scraper=_scraper({"MERLO": _docs()}),
            notificador_factory=notificador_fake,
        )
        rc = pipeline.run_lectura_docentes([docente], enviar=True)
        assert rc == 0
        assert notificador_fake.envios == []

    def test_c_global_true_modo_lectura_single_no_envia(
        self, tmp_path, monkeypatch, pdf_patch, notificador_fake
    ):
        monkeypatch.chdir(tmp_path)
        config = _config(tmp_path, "envios_suspendidos: true\n")
        pipeline = ScrapingPipeline(
            config=config,
            scraper=_scraper({"MERLO": _docs()}),
            notificador_factory=notificador_fake,
        )
        rc = pipeline.run_lectura("MERLO", enviar=True)
        assert rc == 0
        assert notificador_fake.envios == []

    def test_d_global_false_docente_inactivo_no_envia(
        self, tmp_path, monkeypatch, pdf_patch, notificador_fake
    ):
        monkeypatch.chdir(tmp_path)
        config = _config(tmp_path, "envios_suspendidos: false\n")
        docentes_dir = tmp_path / "docentes"
        docentes_dir.mkdir()
        _escribir_docente(docentes_dir, "activo.yaml", "Activo", 1, activo=True)
        _escribir_docente(docentes_dir, "inactivo.yaml", "Inactivo", 2, activo=False)
        docentes = cargar_docentes(docentes_dir)
        pipeline = ScrapingPipeline(
            config=config,
            scraper=_scraper({"MERLO": _docs()}),
            notificador_factory=notificador_fake,
        )
        rc = pipeline.run_lectura_docentes(docentes, enviar=True)
        assert rc == 0
        assert notificador_fake.envios == [(1, "MERLO")]

    def test_e_global_false_docente_activo_envia_normal(
        self, tmp_path, monkeypatch, pdf_patch, notificador_fake
    ):
        monkeypatch.chdir(tmp_path)
        config = _config(tmp_path, "envios_suspendidos: false\n")
        pipeline = ScrapingPipeline(
            config=config,
            scraper=_scraper({"MERLO": _docs()}),
            notificador_factory=notificador_fake,
        )
        rc = pipeline.run_lectura_docentes([_doc()], enviar=True)
        assert rc == 0
        assert notificador_fake.envios == [(1, "MERLO")]

    def test_f_global_activa_registra_aviso_unico_por_corrida(
        self, tmp_path, monkeypatch, pdf_patch, notificador_fake, caplog
    ):
        monkeypatch.chdir(tmp_path)
        config = _config(tmp_path, "envios_suspendidos: true\n")
        logger = logging.getLogger("test_suspension_global")
        pipeline = ScrapingPipeline(
            config=config,
            logger=logger,
            scraper=_scraper({"MERLO": _docs()}),
            notificador_factory=notificador_fake,
        )
        docentes = [_doc("A", 1), _doc("B", 2)]
        with caplog.at_level(logging.WARNING, logger="test_suspension_global"):
            rc = pipeline.run_lectura_docentes(docentes, enviar=True)
        assert rc == 0
        assert notificador_fake.envios == []
        avisos = [r for r in caplog.records if "suspendidos" in r.getMessage().lower()]
        assert len(avisos) == 1
