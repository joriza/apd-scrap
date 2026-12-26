"""
Pipeline de scraping de APD-Scrap.

Orquesta el flujo completo: obtencion de datos de la API, guardado en
JSON, persistencia en base de datos y exportacion opcional a Excel.
Fachada que compone los mixins por modo; `main.py` queda reducido a
adapter de CLI y codigos de salida.
"""

import time

from apd_scrap.database.connection import DatabaseConnection
from apd_scrap.notificador import Notificador
from apd_scrap.pipeline_core import CoreMixin, _NullContext, iges_con_cambio_estado
from apd_scrap.pipeline_docentes import DocentesMixin
from apd_scrap.pipeline_lectura import LecturaMixin
from apd_scrap.pipeline_run import RunMixin

# Re-exports deliberados de compatibilidad (los tests parchan
# apd_scrap.pipeline.Notificador / apd_scrap.pipeline.time.sleep). La
# fábrica del notificador sigue siendo inyectable vía `_notif_factory`.
__all__ = [
    "ScrapingPipeline",
    "iges_con_cambio_estado",
    "_NullContext",
    "Notificador",
    "DatabaseConnection",
    "time",
]


class ScrapingPipeline(RunMixin, DocentesMixin, LecturaMixin, CoreMixin):
    """
    Caso de uso de scraping: API -> JSON -> base de datos -> Excel opcional.

    Recibe dependencias inyectables (scraper, conexion a base de datos)
    para facilitar pruebas; por defecto las construye desde `Config`.
    """
