"""Tests de la CLI --informar-config (Bloque 2, T2 / S2).

Mockean el envío (Notificador._enviar_texto) y la carga de docentes:
ninguna llamada de red real.
"""

import logging
from typing import Any
from unittest.mock import patch

import pytest

from apd_scrap.cli.commands import create_parser
from apd_scrap.docentes import Docente


def _docente(nombre: str, chat_id: Any, distritos: list[str] | None = None) -> Docente:
    """Docente mínimo para tests de CLI."""
    return Docente(
        nombre=nombre,
        chat_id=chat_id,
        distritos=distritos or ["MERLO"],
        materias=["MAT"],
        materias_modo="incluir",
        horarios_ocupados={"lunes": "08:00-12:00"},
    )


class TestParserInformarConfig:
    def test_informar_config_sin_valor_usa_directorio_default(self):
        args = create_parser().parse_args(["--informar-config"])
        assert args.informar_config == "docentes"

    def test_informar_config_con_directorio_personalizado(self):
        args = create_parser().parse_args(["--informar-config", "mis_docentes"])
        assert args.informar_config == "mis_docentes"

    def test_sin_informar_config_es_none(self):
        args = create_parser().parse_args([])
        assert args.informar_config is None
        assert args.docente is None

    def test_docente_opcion(self):
        args = create_parser().parse_args(["--informar-config", "--docente", "Juan Pérez"])
        assert args.docente == "Juan Pérez"
        assert args.informar_config == "docentes"


class TestMainInformarConfig:
    """main() con --informar-config: flujo completo mockeado."""

    def _correr(self, monkeypatch, argv, docentes):
        """Corre main() con argv dado y docentes mockeados.

        Devuelve (exit_code, lista de textos enviados).
        """
        import main as main_mod

        enviados: list[str] = []

        def fake_enviar(self, texto: str) -> bool:
            enviados.append(texto)
            return True

        monkeypatch.setattr("sys.argv", ["main.py"] + argv)
        with (
            patch("apd_scrap.docentes.cargar_docentes", return_value=docentes),
            patch(
                "apd_scrap.notificador.Notificador._enviar_texto",
                new=fake_enviar,
            ),
            patch(
                "apd_scrap.escalafon.cargar_filas_oblea",
                return_value=[
                    {"cargoarea": "C1024", "denominacion": "SECUNDARIA (E)", "total": "90.00"}
                ],
            ),
        ):
            code = main_mod.main()
        return code, enviados

    def test_envia_configuracion_a_docente_con_chat(self, monkeypatch, caplog):
        docentes = [_docente("Ana García", 111)]
        with caplog.at_level(logging.INFO):
            code, enviados = self._correr(monkeypatch, ["--informar-config"], docentes)
        assert code == 0
        assert len(enviados) == 1
        mensaje = enviados[0]
        assert "configuración" in mensaje.lower()
        assert "distritos" in mensaje.lower()
        # Privacidad: sin CUIL ni chat_id en el mensaje
        assert "111" not in mensaje

    def test_docente_sin_chat_no_envia_y_es_warning(self, monkeypatch, caplog):
        docentes = [_docente("Sin Alta", None)]
        with caplog.at_level(logging.WARNING):
            code, enviados = self._correr(monkeypatch, ["--informar-config"], docentes)
        assert code == 0
        assert enviados == []
        assert any("sin alta" in r.message.lower() for r in caplog.records)

    def test_docente_chat_cero_tampoco_envia(self, monkeypatch, caplog):
        docentes = [_docente("Pendiente", 0)]
        with caplog.at_level(logging.WARNING):
            code, enviados = self._correr(monkeypatch, ["--informar-config"], docentes)
        assert code == 0
        assert enviados == []
        assert any("sin alta" in r.message.lower() for r in caplog.records)

    def test_docente_inexistente_en_filtro_es_error(self, monkeypatch, caplog):
        docentes = [_docente("Ana García", 111)]
        with caplog.at_level(logging.ERROR):
            code, enviados = self._correr(
                monkeypatch,
                ["--informar-config", "--docente", "Nadie"],
                docentes,
            )
        assert code == 1
        assert enviados == []
        assert any("nadie" in r.message.lower() for r in caplog.records)

    def test_filtro_docente_envia_solo_a_ese(self, monkeypatch):
        docentes = [
            _docente("Ana García", 111),
            _docente("Bruno Díaz", 222),
        ]
        code, enviados = self._correr(
            monkeypatch,
            ["--informar-config", "--docente", "  bruno diaz  "],
            docentes,
        )
        assert code == 0
        assert len(enviados) == 1

    def test_fallo_de_envio_es_exit_1(self, monkeypatch):
        import main as main_mod

        docentes = [_docente("Ana García", 111)]
        monkeypatch.setattr("sys.argv", ["main.py", "--informar-config"])

        def fake_falla(self, texto: str) -> bool:
            return False

        with (
            patch("apd_scrap.docentes.cargar_docentes", return_value=docentes),
            patch(
                "apd_scrap.notificador.Notificador._enviar_texto",
                new=fake_falla,
            ),
            patch("apd_scrap.escalafon.cargar_filas_oblea", return_value=[]),
        ):
            code = main_mod.main()
        assert code == 1

    def test_directorio_sin_docentes_es_error(self, monkeypatch, caplog):
        with caplog.at_level(logging.ERROR):
            code, enviados = self._correr(monkeypatch, ["--informar-config"], [])
        assert code == 1
        assert enviados == []

    def test_incluye_conteo_de_asignaturas_de_oblea(self, monkeypatch):
        docentes = [_docente("Ana García", 111)]
        code, enviados = self._correr(monkeypatch, ["--informar-config"], docentes)
        assert code == 0
        assert any("1" in t for t in enviados)  # 1 asignatura autorizada


class TestMainEscuchar:
    """main() con --escuchar: instancia el listener y corre en foreground."""

    def test_escuchar_arranca_listener(self, monkeypatch):
        import main as main_mod
        from apd_scrap.listener import TelegramListener

        docentes = [_docente("Ana García", 111), _docente("Sin Alta", None)]
        corriendo: list[bool] = []

        class FakeListener(TelegramListener):
            def run(self) -> None:
                corriendo.append(True)

        class _ConfigStub:
            """Stub de Config: sin .env (que traería el token real)."""

            LOG_NAME = "test"
            LOG_LEVEL = "INFO"
            LOG_FILE = None
            LOG_MAX_BYTES = 1_000_000
            LOG_BACKUP_COUNT = 1
            LOG_CONSOLE_OUTPUT = False
            DB_PATH = "test.db"

            def get(self, key: str, default: Any = None) -> Any:
                return default

        monkeypatch.setattr("sys.argv", ["main.py", "--escuchar"])
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "TEST-TOKEN")
        monkeypatch.setattr(main_mod, "Config", _ConfigStub)
        with (
            patch("apd_scrap.docentes.cargar_docentes", return_value=docentes),
            patch("apd_scrap.listener.TelegramListener", FakeListener),
        ):
            code = main_mod.main()
        assert code == 0
        assert corriendo == [True]

    def test_escuchar_sin_token_es_error(self, monkeypatch):
        import main as main_mod

        docentes = [_docente("Ana García", 111)]
        monkeypatch.setattr("sys.argv", ["main.py", "--escuchar"])
        monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)

        class _ConfigSinToken:
            """Stub de Config: sin .env (que traería el token real)."""

            LOG_NAME = "test"
            LOG_LEVEL = "INFO"
            LOG_FILE = None
            LOG_MAX_BYTES = 1_000_000
            LOG_BACKUP_COUNT = 1
            LOG_CONSOLE_OUTPUT = False
            DB_PATH = "test.db"

            def get(self, key: str, default: Any = None) -> Any:
                return default

        monkeypatch.setattr(main_mod, "Config", _ConfigSinToken)
        with patch("apd_scrap.docentes.cargar_docentes", return_value=docentes):
            code = main_mod.main()
        assert code == 1

    def test_escuchar_advierte_docentes_sin_alta(self, monkeypatch, caplog):
        import main as main_mod

        docentes = [_docente("Ana García", 111), _docente("Sin Alta", None)]
        monkeypatch.setattr("sys.argv", ["main.py", "--escuchar"])
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "TEST-TOKEN")

        class FakeListener:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                pass

            def registrar_comandos(self) -> None:
                pass

            def run(self) -> None:
                pass

        with (
            patch("apd_scrap.docentes.cargar_docentes", return_value=docentes),
            patch("apd_scrap.listener.TelegramListener", FakeListener),
            caplog.at_level(logging.WARNING),
        ):
            code = main_mod.main()
        assert code == 0
        assert any("alta" in r.message.lower() for r in caplog.records)


@pytest.mark.parametrize(
    ("nombre", "esperado"),
    [
        ("Ana García", "ana-garcia"),
        ("Ángel Múñoz", "angel-munoz"),
        ("Ñandú Pérez", "nandu-perez"),
    ],
)
def test_slug_docente(nombre: str, esperado: str):
    """Slug ascii de nombre de docente para el artefacto de oblea."""
    from apd_scrap.listener import slug_docente

    assert slug_docente(nombre) == esperado
