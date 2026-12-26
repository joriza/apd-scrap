"""Nucleo compartido del pipeline: dependencias inyectables y helpers de corrida.."""

import logging
import sqlite3
from collections.abc import Iterable, Mapping
from typing import Any, Optional

from apd_scrap.notificador import Notificador
from apd_scrap.scrapers.apd_scraper import APDScraper
from apd_scrap.utils.guardia_corrida import GuardiaCorrida


def iges_con_cambio_estado(
    previos: Mapping[int, str], docs: Iterable[Mapping[str, Any]]
) -> list[int]:
    """
    Devuelve los IGE de ofertas que cambiaron de estado en este refresco.

    Solo cuenta ofertas que ya existían en `previos` (snapshot del estado
    vigente tomado antes de guardar); las nuevas no son un cambio. El
    resultado va ordenado por ige y sin duplicados.
    """
    cambiados: set[int] = set()
    for doc in docs:
        ige = doc.get("ige")
        estado = doc.get("estado")
        if not ige or not estado:
            continue
        anterior = previos.get(int(ige))
        if anterior is not None and anterior != estado:
            cambiados.add(int(ige))
    return sorted(cambiados)

class CoreMixin:
    """Nucleo compartido (attrs y helpers) para los mixins de modo."""
    def __init__(
        self,
        config: Optional[object] = None,
        logger: Optional[logging.Logger] = None,
        scraper: Optional[APDScraper] = None,
        db_path: str = "apd.db",
    ) -> None:
        """
        Inicializa el pipeline.

        Args:
            config: Configuración (reservado para inyección futura)
            logger: Logger a usar; si None, se usa el logger raíz de APD
            scraper: APDScraper inyectado (tests); si None, se crea uno
            db_path: Ruta de la base de datos
        """
        self.logger = logger or logging.getLogger("apd_scrap")
        self._scraper = scraper
        self.db_path = db_path
        self._notif: Optional[Notificador] = None

    def _notificador(self) -> Notificador:
        """Notificador compartido de esta corrida (credenciales leídas una vez)."""
        if self._notif is None:
            self._notif = Notificador(logger=self.logger)
        return self._notif

    def _guardia_corrida(self) -> GuardiaCorrida:
        """Guardia de tiempo de corrida desde config (S6, Fase 2).

        Default 120 min; 0 = sin límite (no recomendado).
        """
        from apd_scrap.config import Config

        cfg_obj = getattr(self, "config", None)
        if cfg_obj is None:
            cfg_obj = Config()
        cfg = getattr(cfg_obj, "_config", {}) or {}
        max_min = cfg.get("max_duracion_corrida_min", 120)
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
        from apd_scrap.config import Config

        cfg_obj = getattr(self, "config", None) or Config()
        cfg = getattr(cfg_obj, "_config", {}) or {}
        return bool(cfg.get("traslados_activos", False))

    def _esperas_corrida(self) -> list[float]:
        """Esperas entre reintentos de corrida completa (segundos).

        Fuente única: Config (yaml lectura.reintentos_corrida_min + env
        APD_LECTURA_REINTENTOS_MIN); por defecto 5, 15 y 30 minutos
        (límite total ~50 min adicionales, para no solapar la corrida
        siguiente del timer).
        """
        try:
            from apd_scrap.config import Config

            return [m * 60 for m in Config().LECTURA_REINTENTOS_CORRIDA_MIN]
        except Exception:  # noqa: BLE001 - sin config disponible: valores por defecto
            self.logger.warning("Config no disponible: uso esperas de corrida por defecto")
            return [5.0 * 60, 15.0 * 60, 30.0 * 60]

    def _log_validador(self, distrito: str) -> None:
        """Loguea el resumen del validador de consistencia tras la ingesta."""
        from apd_scrap.validador import auditar_filtrado, registrar_alertas

        try:
            con = sqlite3.connect(self.db_path)
            rep = auditar_filtrado(con, distrito)
            con.close()
            self.logger.info(
                "Validador %s: %d verificadas, %d OK, %d errores, %d a revisar, %d no verificables",
                distrito,
                rep["verificadas"],
                rep["ok"],
                len(rep["errores"]),
                len(rep["revisar"]),
                len(rep["no_verificables"]),
            )
            for e in rep["errores"]:
                self.logger.warning(
                    "Validador ERROR  %s  %s: %s", e["ige"], e["estado"], e["detalle"]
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
