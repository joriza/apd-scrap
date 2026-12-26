"""Listener long polling de Telegram para /config y /help (Bloque 2, T3).

Spec S3 de odd/tasks/bloque2-telegram.md (fuente:
docs/BACKLOG_INFORME_CONFIGURACION.md, variante long polling elegida por
el usuario por CGNAT: solo conexiones salientes). Un ÚNICO consumidor de
getUpdates; whitelist por chat_id de los YAML de docentes; el comando
/config responde SOLO la configuración del docente de ese chat; /help
muestra el menú de comandos
(vía el generador ÚNICO mensaje_configuracion). Texto libre ignorado;
chat desconocido logueado con chat_id y nombre (alta desde el log).
Excepciones por ciclo con backoff creciente (tope 60 s).

Privacidad: nunca se loguea el cuil; el mensaje jamás incluye cuil ni
chat_id.
"""

from __future__ import annotations

import logging
import re
import threading
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING, Any

import requests

from apd_scrap.config_informe import mensaje_configuracion
from apd_scrap.escalafon import cargar_filas_oblea

if TYPE_CHECKING:
    from apd_scrap.docentes import Docente

COMANDO_CONFIG = "/config"
COMANDO_HELP = "/help"

TEXTO_AYUDA = (
    "Comandos disponibles:\n"
    "• /config — muestra tu configuración en el sistema "
    "(distritos, asignaturas autorizadas, exclusiones, horarios ocupados y reglas)\n"
    "• /help — muestra este menú de ayuda"
)

COMANDOS_TELEGRAM = [
    {"command": "config", "description": "Muestra tu configuración en el sistema"},
    {"command": "help", "description": "Muestra el menú de comandos"},
]

LONG_POLLING_SEGUNDOS = 25
HTTP_TIMEOUT_SEGUNDOS = 30  # total, mayor al long polling
BACKOFF_INICIAL = 5.0
BACKOFF_TOPE = 60.0


def slug_docente(nombre: str) -> str:
    """Slug ascii del nombre de un docente para el artefacto de oblea.

    Replica la lógica de ScrapingPipeline._slug_docente (apd_scrap/
    pipeline.py) como función libre, para uso de la CLI --informar-config
    y del listener sin necesidad de instancia del pipeline.
    """
    normalizado = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", normalizado).strip("-").lower() or "docente"


def ruta_oblea_docente(nombre: str, anio: str, base: str | Path = "docentes/obleas") -> Path:
    """Ruta del artefacto de oblea del docente: {base}/{slug}-{anio}.json."""
    return Path(base) / f"{slug_docente(nombre)}-{anio}.json"


class TelegramListener:
    """Bot de Telegram en modo long polling con whitelist por chat_id.

    Args:
        bot_token: Token del bot (TELEGRAM_BOT_TOKEN).
        docentes: Docentes cargados de docentes/*.yaml; solo los que
            tienen chat_id válido participan de la whitelist.
        oblea_anio: Año del artefacto de oblea (config `oblea_anio`).
        traslados_activos: Config `traslados_activos` para el mensaje.
        logger: Logger a usar; si None, logger propio del módulo.
    """

    def __init__(
        self,
        bot_token: str,
        docentes: list[Docente],
        oblea_anio: str = "2026",
        traslados_activos: bool = False,
        logger: logging.Logger | None = None,
    ) -> None:
        self.bot_token = bot_token
        self.oblea_anio = str(oblea_anio)
        self.traslados_activos = bool(traslados_activos)
        self.logger = logger or logging.getLogger(__name__)
        # Whitelist: solo docentes con alta en el bot (chat_id presente y != 0).
        # Ante chat_id duplicado (p. ej. chat_id provisorio compartido) gana
        # el PRIMER docente del orden de carga y se avisa: nunca se entrega
        # la configuración de un docente a otro.
        self._docentes_por_chat: dict[int, Docente] = {}
        for d in docentes:
            if d.chat_id is None or d.chat_id == 0:
                continue
            previo = self._docentes_por_chat.get(d.chat_id)
            if previo is not None:
                self.logger.warning(
                    "chat_id duplicado: %s y %s comparten chat; se atiende solo a %s",
                    previo.nombre,
                    d.nombre,
                    previo.nombre,
                )
                continue
            self._docentes_por_chat[d.chat_id] = d
        self._offset = 0
        self._backoff: float = BACKOFF_INICIAL
        self._stop = threading.Event()

    # ------------------------------------------------------------------
    # API HTTP de Telegram
    # ------------------------------------------------------------------

    def _get_updates(self) -> list[dict[str, Any]]:
        """Un tanda de getUpdates en long polling. Lanza ante fallos de red."""
        url = f"https://api.telegram.org/bot{self.bot_token}/getUpdates"
        respuesta = requests.get(
            url,
            params={"timeout": LONG_POLLING_SEGUNDOS, "offset": self._offset},
            timeout=HTTP_TIMEOUT_SEGUNDOS,
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
        if not datos.get("ok"):
            raise ValueError(f"getUpdates respondió ok=False ({datos.get('description')})")
        return [u for u in datos.get("result", []) if isinstance(u, dict)]

    def _send_message(self, chat_id: int, texto: str) -> bool:
        """sendMessage a un chat; devuelve True si Telegram lo aceptó."""
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        try:
            respuesta = requests.post(
                url,
                json={"chat_id": chat_id, "text": texto},
                timeout=HTTP_TIMEOUT_SEGUNDOS,
            )
            respuesta.raise_for_status()
            datos = respuesta.json()
            return bool(datos.get("ok"))
        except requests.RequestException as e:
            self.logger.error("sendMessage falló: %s", e)
            return False

    # ------------------------------------------------------------------
    # Manejo de updates
    # ------------------------------------------------------------------

    def _configuracion_para(self, docente: Docente) -> str:
        """Mensaje de configuración del docente (generador ÚNICO, S1)."""
        filas_oblea = cargar_filas_oblea(ruta_oblea_docente(docente.nombre, self.oblea_anio))
        return mensaje_configuracion(
            docente,
            filas_oblea,
            anio_oblea=self.oblea_anio,
            traslados_activos=self.traslados_activos,
        )

    def _manejar_update(self, update: dict[str, Any]) -> None:
        """Procesa un update: responde /config o /help, o ignora.

        El offset lo avanza run() para TODOS los updates (incluidos los
        ignorados).
        """
        mensaje = update.get("message")
        if not isinstance(mensaje, dict):
            return
        chat = mensaje.get("chat")
        if not isinstance(chat, dict):
            return
        chat_id = chat.get("id")
        texto = mensaje.get("text")
        if not isinstance(chat_id, int) or not isinstance(texto, str):
            return

        docente = self._docentes_por_chat.get(chat_id)
        if docente is None:
            de: dict[str, Any] = mensaje["from"] if isinstance(mensaje.get("from"), dict) else {}
            self.logger.info(
                "Chat desconocido: chat_id=%s first_name=%r username=%r",
                chat_id,
                de.get("first_name"),
                de.get("username"),
            )
            return

        # Comando con suffix @botusername: mismo comando.
        comando = texto.split("@", 1)[0].strip().lower()
        if comando == COMANDO_CONFIG:
            respuesta = self._configuracion_para(docente)
        elif comando == COMANDO_HELP:
            respuesta = TEXTO_AYUDA
        else:
            return  # texto libre u otro comando: ignorado silenciosamente
        if self._send_message(chat_id, respuesta):
            self.logger.info("Respuesta a %s enviada (%s)", docente.nombre, comando)
        else:
            self.logger.error("No se pudo responder %s a %s", comando, docente.nombre)

    def _ciclo(self) -> None:
        """Un ciclo de long polling: getUpdates + manejo + backoff ante error."""
        try:
            updates = self._get_updates()
        except Exception as e:  # noqa: BLE001 - robustez por ciclo
            self.logger.error("Error en getUpdates: %s", e)
            espera = self._backoff
            self._backoff = min(BACKOFF_TOPE, self._backoff * 2)
            self._stop.wait(espera)
            return
        self._backoff = BACKOFF_INICIAL
        for update in updates:
            update_id = update.get("update_id")
            # El offset avanza TAMBIÉN ante updates ignorados.
            if isinstance(update_id, int) and update_id >= self._offset:
                self._offset = update_id + 1
            try:
                self._manejar_update(update)
            except Exception as e:  # noqa: BLE001 - un update malo no corta el loop
                self.logger.error("Error procesando update: %s", e)
            if self._stop.is_set():
                return

    # ------------------------------------------------------------------
    # Loop principal
    # ------------------------------------------------------------------

    def registrar_comandos(self) -> None:
        """Registra el menú de comandos del bot (setMyCommands, best-effort).

        Se llama una vez al arrancar el listener (main --escuchar): habilita
        el botón de menú de comandos en el cliente de Telegram.
        """
        url = f"https://api.telegram.org/bot{self.bot_token}/setMyCommands"
        try:
            respuesta = requests.post(
                url,
                json={"commands": COMANDOS_TELEGRAM},
                timeout=HTTP_TIMEOUT_SEGUNDOS,
            )
            respuesta.raise_for_status()
            datos = respuesta.json()
            if not datos.get("ok"):
                self.logger.warning(
                    "setMyCommands respondió ok=False (%s)", datos.get("description")
                )
            else:
                self.logger.info("Menú de comandos registrado (/config, /help)")
        except Exception as e:  # noqa: BLE001 - best-effort: no impide escuchar
            self.logger.warning("No se pudo registrar el menú de comandos: %s", e)

    def run(self) -> None:
        """Corre el loop de long polling hasta que stop() lo corte."""
        self.logger.info(
            "Listener iniciado: %d docente(s) con alta en el bot", len(self._docentes_por_chat)
        )
        self._backoff = BACKOFF_INICIAL
        while not self._stop.is_set():
            self._ciclo()
        self.logger.info("Listener detenido")

    def stop(self) -> None:
        """Corta el loop limpiamente: run() sale al flag."""
        self._stop.set()
