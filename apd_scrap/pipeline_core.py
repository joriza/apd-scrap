"""Nucleo compartido del pipeline: dependencias inyectables y helpers de corrida.."""

import logging
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Optional, cast

import requests

from apd_scrap.config import Config
from apd_scrap.dominio import iges_con_cambio_estado  # noqa: F401 - reexport
from apd_scrap.exceptions import ConfigError, FetchError
from apd_scrap.notificador import Notificador
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.guardia_corrida import GuardiaCorrida
from apd_scrap.utils.retry import RetryError


class CoreMixin:
    """Nucleo compartido (attrs y helpers) para los mixins de modo."""

    def __init__(
        self,
        config: Optional[Any] = None,
        logger: Optional[logging.Logger] = None,
        scraper: Optional[APDScraper] = None,
        db_path: Optional[str] = None,
        notificador_factory: Optional[Any] = None,
    ) -> None:
        """
        Inicializa el pipeline.

        Args:
            config: Configuración inyectada; si None, se crea una
            logger: Logger a usar; si None, se usa el logger raíz de APD
            scraper: APDScraper inyectado (tests); si None, se crea uno
            db_path: Ruta de la base de datos
        """
        self.logger = logger or logging.getLogger("apd_scrap")
        self._config: Any = config
        self._scraper = scraper
        self._db_path: Optional[str] = db_path
        self._notif_factory = notificador_factory
        self._notif: Optional[Notificador] = None

    @property
    def config(self) -> Any:
        """Config del pipeline: la inyectada o una creada al primer uso."""
        if self._config is None:
            self._config = Config()
        return self._config

    @property
    def db_path(self) -> str:
        """Ruta de la BD: la explícita o `database.path` de Config.

        Si la ruta configurada tiene directorio padre, se asegura de que
        exista antes de abrir SQLite.
        """
        if self._db_path is not None:
            return self._db_path
        ruta = str(self.config.get("database.path", "apd.db"))
        if ruta != ":memory:":
            padre = Path(ruta).parent
            if str(padre) not in ("", "."):
                padre.mkdir(parents=True, exist_ok=True)
        return ruta

    def _crear_notificador(self, chat_id: Optional[int] = None) -> Notificador:
        """Crea un Notificador: fábrica inyectada o la implementación real."""
        if self._notif_factory is not None:
            return cast("Notificador", self._notif_factory(logger=self.logger, chat_id=chat_id))
        from apd_scrap import notificador as _notif_mod

        return _notif_mod.Notificador(logger=self.logger, chat_id=chat_id)

    def _notificador(self) -> Notificador:
        """Notificador compartido de esta corrida (credenciales leídas una vez)."""
        if self._notif is None:
            self._notif = self._crear_notificador()
        return self._notif

    def _guardia_corrida(self) -> GuardiaCorrida:
        """Guardia de tiempo de corrida desde config (S6, Fase 2).

        Default 120 min; 0 = sin límite (no recomendado).
        """
        max_min = self.config.get("max_duracion_corrida_min", 120)
        try:
            max_min = float(max_min)
        except (TypeError, ValueError):
            self.logger.warning(
                "max_duracion_corrida_min inválido (%r); uso default 120",
                max_min,
            )
            max_min = 120.0
        return GuardiaCorrida(max_min=max_min)

    def _traslados_activos(self) -> bool:
        """Capa haversine ON/OFF por config (6ª ronda: OFF por default)."""
        return bool(self.config.get("traslados_activos", False))

    def _envios_suspendidos(self) -> bool:
        """Suspensión global de envíos ON/OFF por config (default OFF)."""
        return bool(self.config.get("envios_suspendidos", False))

    def _aplicar_suspension_global(self, enviar: bool) -> bool:
        """Gate de envíos: la suspensión global pisa a la particular.

        Con `envios_suspendidos: true` desactiva todos los envíos de la corrida
        y registra un único aviso claro, aunque haya varios docentes activos.
        """
        if not self._envios_suspendidos():
            return enviar
        self.logger.warning(
            "Envíos globalmente suspendidos (envios_suspendidos: true): "
            "no se enviará ninguna notificación en esta corrida"
        )
        return False

    def _esperas_corrida(self) -> list[float]:
        """Esperas entre reintentos de corrida completa (segundos).

        Fuente única: Config (yaml lectura.reintentos_corrida_min + env
        APD_LECTURA_REINTENTOS_MIN); por defecto 5, 15 y 30 minutos
        (límite total ~50 min adicionales, para no solapar la corrida
        siguiente del timer).
        """
        try:
            return [m * 60 for m in self.config.LECTURA_REINTENTOS_CORRIDA_MIN]
        except (AttributeError, KeyError, TypeError, ValueError, ConfigError) as e:
            self.logger.warning(
                "Config de esperas de corrida no disponible (%s): uso valores por defecto",
                e,
                exc_info=True,
            )
            return [5.0 * 60, 15.0 * 60, 30.0 * 60]

    def _correr_con_reintentos(
        self,
        correr: Callable[[], int],
        avisar_api_caida: Callable[[], int],
    ) -> int:
        """Ejecuta una corrida completa con reintentos crecientes ante caída de API."""
        esperas = self._esperas_corrida()
        intentos = len(esperas) + 1
        for intento in range(1, intentos + 1):
            try:
                return correr()
            except (requests.exceptions.RequestException, RetryError, FetchError) as e:
                if intento == intentos:
                    self.logger.critical(
                        "La API no respondió tras %d corrida%s: %s",
                        intentos,
                        "" if intentos == 1 else "s",
                        e,
                    )
                    return avisar_api_caida()
                espera = esperas[intento - 1]
                self.logger.warning(
                    "API caída (corrida %d/%d): %s. Reintentando en %.0f min...",
                    intento,
                    intentos,
                    e,
                    espera / 60,
                )
                time.sleep(espera)
        return 1  # inalcanzable: el bucle siempre retorna o lanza

    def _ruta_pdf_salida(self, nombre_archivo: str) -> str:
        """Crea output.directory y devuelve la ruta del PDF dentro de él."""
        out_dir = Path(self.config.OUTPUT_DIR)
        out_dir.mkdir(parents=True, exist_ok=True)
        return str(out_dir / nombre_archivo)

    def _log_validador(self, distrito: str, con: Optional[sqlite3.Connection] = None) -> None:
        """Loguea el resumen del validador de consistencia tras la ingesta.

        Si recibe la conexión abierta del llamador, la reutiliza sin cerrarla;
        si no, la abre con la fachada DatabaseConnection (dueña única).
        """
        if con is None:
            from apd_scrap.database.connection import DatabaseConnection

            try:
                with DatabaseConnection(self.db_path) as db:
                    self._log_validador(distrito, db.connect())
            except Exception as e:  # noqa: BLE001 - el validador no debe romper la ingesta
                self.logger.warning(f"Validador no pudo ejecutarse: {e}")
            return

        from apd_scrap.validador import auditar_filtrado, registrar_alertas

        try:
            rep = auditar_filtrado(con, distrito)
            self.logger.info(
                "Validador %s: %d verificadas, %d OK, %d errores, %d a revisar, %d no verificables",
                distrito,
                rep["verificadas"],
                rep["ok"],
                len(rep["errores"]),
                len(rep["revisar"]),
                len(rep["no_verificables"]),
            )
            for err in rep["errores"]:
                self.logger.warning(
                    "Validador ERROR  %s  %s: %s", err["ige"], err["estado"], err["detalle"]
                )
            for r in rep["revisar"]:
                self.logger.warning(
                    "Validador REVISAR %s  %s: sin designado", r["ige"], r["estado"]
                )
            # Alertas persistentes en el log unificado, con prefijo buscable
            registrar_alertas(rep, distrito)
        except Exception as e:  # noqa: BLE001 - el validador no debe romper la ingesta
            self.logger.warning(f"Validador no pudo ejecutarse: {e}")


class _NullContext:
    """Context manager nulo para scraper inyectado (no se cierra aqui)."""

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self.value

    def __exit__(self, exc_type, exc_val, exc_tb):
        return None
