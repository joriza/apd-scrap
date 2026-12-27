"""Notificador: logica de notificaciones Telegram centralizada (H3).

Reemplaza las cuatro variantes duplicadas en el pipeline (aviso de API
caida, latido de sin ofertas, reporte vacio y envio de reporte) con una
sola lectura de credenciales y retornos consistentes:

- True:  envio aceptado (o aviso procedido)
- False: credenciales ausentes o envio fallido

El pipeline traduce False en su codigo de retorno segun el caso.
"""

import logging
import os
from datetime import datetime
from typing import Optional

from apd_scrap.utils import telegram
from apd_scrap.utils.telegram import construir_caption

# Las llamadas van por atributo de modulo (telegram.send_mensaje) para que
# los tests puedan parchear apd_scrap.utils.telegram.send_mensaje.


class Notificador:
    """Envios de texto y documentos por Telegram con credenciales unicas.

    Args:
        logger: Logger a usar; si None, logger propio del modulo.
        chat_id: Chat de destino; si None, se toma de TELEGRAM_CHAT_ID.
    """

    def __init__(
        self,
        logger: Optional[logging.Logger] = None,
        chat_id: Optional[int] = None,
    ) -> None:
        self.logger = logger or logging.getLogger(__name__)
        if chat_id is None:
            raw = os.environ.get("TELEGRAM_CHAT_ID")
            if not raw:
                self.chat_id: Optional[int] = None
                return
            try:
                self.chat_id = int(raw)
            except ValueError:
                self.logger.error("TELEGRAM_CHAT_ID invalida (%r): no se envía por Telegram", raw)
                self.chat_id = None
                return
        else:
            self.chat_id = chat_id

    def disponible(self) -> bool:
        """True si hay chat de destino configurado."""
        return self.chat_id is not None

    def enviar_texto(self, texto: str) -> bool:
        """Envía un mensaje de texto al chat configurado (API pública)."""
        return self._enviar_texto(texto)

    def _enviar_texto(self, texto: str) -> bool:
        if self.chat_id is None:
            self.logger.error("TELEGRAM_CHAT_ID ausente: no se envía por Telegram")
            return False
        if not telegram.send_mensaje(texto, self.chat_id):
            self.logger.error("No se pudo enviar el mensaje por Telegram")
            return False
        return True

    def api_caida(self, distrito: str) -> bool:
        """Aviso de API inactiva tras reintentos (diferenciable de un dia sin ofertas)."""
        fecha = datetime.now().strftime("%Y-%m-%d")
        texto = (
            f"Ofertas APD — {fecha} {distrito}: la API no respondió tras reintentos. "
            "Corrida sin datos: revisar el estado del servicio de origen."
        )
        return self._enviar_texto(texto)

    def sin_ofertas_materias(self, distrito: str, publicadas: int = 0) -> bool:
        """Latido diferenciado: hay ofertas pero ninguna de sus materias (S11).

        El copete muestra las Publicadas REALES del distrito (no ceros) para
        que el docente vea que el servicio está funcionando y que el filtro
        de sus materias fue lo que vació el resultado.
        """
        fecha = datetime.now().strftime("%Y-%m-%d")
        texto = construir_caption(fecha, distrito, 0, 0, 0, publicadas)
        texto += " — hay ofertas Publicadas, pero ninguna de tus materias"
        return self._enviar_texto(texto)

    def timeout_corrida(self, minutos: float, contexto: str = "") -> bool:
        """La guardia de corrida cortó el proceso por tiempo máximo (S6)."""
        ctx = f" ({contexto})" if contexto else ""
        texto = (
            f"⏱️ La corrida{ctx} superó su tiempo máximo de {minutos:.0f} min "
            "y fue cortada por la guardia anti-loop. Revisar logs."
        )
        return self._enviar_texto(texto)

    def sin_ofertas(self, distrito: str) -> bool:
        """Latido de actividad: dias sin ofertas activas igual notifican."""
        fecha = datetime.now().strftime("%Y-%m-%d")
        texto = construir_caption(fecha, distrito, 0, 0, 0, 0)
        texto += " — el servicio sigue activo (sin ofertas Publicadas)"
        return self._enviar_texto(texto)

    def vacio_global(self, distrito: str) -> bool:
        """Vacío real corroborado (distrito + área + provincia en cero).

        Es distinto de `api_caida` y de `sin_ofertas`: la API respondió con
        JSON válido y las facetas de contraste también dieron cero, así que
        se informa como dato real pero queda visible para revisión manual.
        """
        fecha = datetime.now().strftime("%Y-%m-%d")
        texto = (
            f"Ofertas APD — {fecha} {distrito}: la API confirmó 0 ofertas "
            "activas y las facetas de distrito, área y provincia dieron cero "
            "consistente. Servicio activo: sin ofertas Publicadas."
        )
        return self._enviar_texto(texto)

    def reporte_vacio(
        self, fecha_label: str, distrito: str, incumbencias: int, publicadas: int
    ) -> bool:
        """Sin elegibles ni caidas: el copete confirma que la API devolvio datos."""
        copete = construir_caption(fecha_label, distrito, incumbencias, 0, 0, publicadas)
        return self._enviar_texto(copete)

    def reporte(
        self,
        fecha_label: str,
        distrito: str,
        autorizadas: int,
        elegibles: int,
        caidas: int,
        publicadas: int,
        ruta_pdf: str,
    ) -> bool:
        """Envia el PDF del reporte con su caption."""
        if self.chat_id is None:
            self.logger.error("TELEGRAM_CHAT_ID ausente: no se envía por Telegram")
            return False
        caption = construir_caption(
            fecha_label, distrito, autorizadas, elegibles, caidas, publicadas
        )
        if not telegram.send_document(ruta_pdf, self.chat_id, caption):
            self.logger.error("No se pudo enviar el reporte por Telegram")
            return False
        return True
