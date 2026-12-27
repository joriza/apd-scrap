"""Fixtures comunes de la suite.

Fixtures nombradas (sin ``autouse`` global) para que cada archivo decida su
alcance. ``notificador_fake`` provee un fake grabador inyectable vía
``notificador_factory`` de ``CoreMixin``.

Puntos de parche considerados estables:

- ``apd_scrap.database.connection.sqlite``
- ``apd_scrap.notificador.Notificador``
- ``apd_scrap.reporte.generar_pdf``
- ``apd_scrap.pipeline.time.sleep`` (vía fachada ``pipeline.py``)
"""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def cargar_script():
    """Carga un script de ``scripts/<nombre>.py`` como módulo aislado."""

    def _cargar(nombre: str):
        ruta = ROOT / "scripts" / f"{nombre}.py"
        spec = importlib.util.spec_from_file_location(nombre, ruta)
        assert spec is not None and spec.loader is not None
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo

    return _cargar


@pytest.fixture
def aislar_cwd(tmp_path, monkeypatch):
    """Aísla el directorio de trabajo del test en un ``tmp_path``."""
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def notificador_fake():
    """Factory compatible con ``notificador_factory`` de ``CoreMixin``.

    Crea un fake grabador con constructor ``(logger, chat_id)`` y la superficie
    usada por los pipelines: ``api_caida``, ``reporte_vacio``, ``sin_ofertas``,
    ``sin_ofertas_materias``, ``reporte``, ``timeout_corrida`` y
    ``vacio_global``. Registra cada llamada en ``factory.llamadas`` como
    ``(chat_id, metodo, args)`` y en ``factory.envios`` como
    ``(chat_id, distrito)`` cuando la llamada identifica un distrito.
    """
    instancias = []
    llamadas = []
    envios = []

    class _NotificadorFake:
        def __init__(self, logger=None, chat_id=None):
            self.logger = logger
            self.chat_id = chat_id
            self.llamadas = []
            self.ok = True
            instancias.append(self)

        def _registrar(self, metodo, args, distrito=None):
            self.llamadas.append((metodo, args))
            llamadas.append((self.chat_id, metodo, args))
            if distrito is not None:
                envios.append((self.chat_id, distrito))
            return self.ok

        def api_caida(self, distrito):
            return self._registrar("api_caida", (distrito,), distrito)

        def reporte_vacio(self, fecha_label, distrito, *args, **kwargs):
            return self._registrar("reporte_vacio", (fecha_label, distrito, *args), distrito)

        def sin_ofertas(self, distrito):
            return self._registrar("sin_ofertas", (distrito,), distrito)

        def sin_ofertas_materias(self, distrito, publicadas=0):
            return self._registrar("sin_ofertas_materias", (distrito, publicadas), distrito)

        def reporte(self, fecha_label, distrito, *args, **kwargs):
            return self._registrar("reporte", (fecha_label, distrito, *args), distrito)

        def timeout_corrida(self, minutos, contexto=""):
            return self._registrar("timeout_corrida", (minutos, contexto))

        def vacio_global(self, distrito):
            return self._registrar("vacio_global", (distrito,), distrito)

    class _Factory:
        def __init__(self):
            self.llamadas = llamadas
            self.envios = envios
            self.instancias = instancias

        def __call__(self, logger=None, chat_id=None):
            return _NotificadorFake(logger=logger, chat_id=chat_id)

    return _Factory()
